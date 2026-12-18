"""F&B inventory analytics and replenishment planning.

All rows in data/ are synthetic. The workflow is intended as a portfolio
demonstration, not as an operational recommendation for a real business.
"""
from __future__ import annotations
import json, math, sqlite3
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports"

def load_inputs():
    products = pd.read_csv(DATA / "product_master.csv")
    sales = pd.read_csv(DATA / "daily_sales.csv", parse_dates=["date"])
    inventory = pd.read_csv(DATA / "inventory_snapshot.csv", parse_dates=["snapshot_date"])
    return products, sales, inventory

def validate_inputs(products, sales, inventory):
    if products["sku"].duplicated().any(): raise ValueError("Product SKU must be unique")
    if sales[["date", "sku"]].isna().any().any(): raise ValueError("Sales date/SKU cannot be null")
    if (sales["units_sold"] < 0).any(): raise ValueError("Units sold cannot be negative")
    if (sales["unit_price_hkd"] < 0).any() or (sales["unit_cost_hkd"] < 0).any(): raise ValueError("Prices and costs cannot be negative")
    if not set(sales.sku).issubset(set(products.sku)): raise ValueError("Sales contain unknown SKUs")
    if not set(inventory.sku).issubset(set(products.sku)): raise ValueError("Inventory contains unknown SKUs")

def monthly_sales(sales):
    x=sales.copy()
    x["month"]=x["date"].dt.to_period("M").dt.to_timestamp()
    x["revenue_hkd"]=x["units_sold"]*x["unit_price_hkd"]
    x["cogs_hkd"]=x["units_sold"]*x["unit_cost_hkd"]
    out=x.groupby("month",as_index=False).agg(units_sold=("units_sold","sum"),revenue_hkd=("revenue_hkd","sum"),cogs_hkd=("cogs_hkd","sum"))
    out["gross_profit_hkd"]=out["revenue_hkd"]-out["cogs_hkd"]
    out["gross_margin_pct"]=np.where(out["revenue_hkd"]>0,100*out["gross_profit_hkd"]/out["revenue_hkd"],0)
    return out

def sku_kpis(products,sales,inventory):
    x=sales.copy()
    x["revenue_hkd"]=x["units_sold"]*x["unit_price_hkd"]
    x["consumption_value_hkd"]=x["units_sold"]*x["unit_cost_hkd"]
    agg=x.groupby("sku",as_index=False).agg(total_units_sold=("units_sold","sum"),revenue_hkd=("revenue_hkd","sum"),usage_value_hkd_period=("consumption_value_hkd","sum"))
    agg=products.merge(agg,on="sku",how="left").merge(inventory[["sku","on_hand_units","open_po_units"]],on="sku",how="left")
    agg[["total_units_sold","revenue_hkd","usage_value_hkd_period","on_hand_units","open_po_units"]]=agg[["total_units_sold","revenue_hkd","usage_value_hkd_period","on_hand_units","open_po_units"]].fillna(0)
    agg["avg_daily_demand"]=agg["total_units_sold"]/max(1,(sales.date.max()-sales.date.min()).days+1)
    agg=agg.sort_values("usage_value_hkd_period",ascending=False).reset_index(drop=True)
    total=agg["usage_value_hkd_period"].sum()
    agg["cumulative_value_share"]=agg["usage_value_hkd_period"].cumsum()/total if total else 0
    agg["abc_class"]=np.select([agg.cumulative_value_share<=.80,agg.cumulative_value_share<=.95],["A","B"],default="C")
    agg["inventory_value_hkd"]=agg["on_hand_units"]*agg["unit_cost_hkd"]
    agg["days_of_cover"]=np.where(agg.avg_daily_demand>0,agg.on_hand_units/agg.avg_daily_demand,np.nan)
    return agg

def backtest_forecasts(products,sales,holdout_days=56):
    rows=[]
    cutoff=sales.date.max()-pd.Timedelta(days=holdout_days-1)
    for sku, group in sales.groupby("sku"):
        daily=group.groupby("date").units_sold.sum().reindex(pd.date_range(sales.date.min(), sales.date.max(), freq="D"), fill_value=0).sort_index()
        train=daily[daily.index<cutoff]
        test=daily[daily.index>=cutoff]
        if len(train)<35 or len(test)==0: continue
        mean_pred=float(train.tail(28).mean())
        dow_means=train.groupby(train.index.day_of_week).mean()
        seasonal_pred=np.array([float(dow_means.get(d.day_of_week,train.mean())) for d in test.index])
        actual=test.to_numpy(dtype=float)
        mean_preds=np.full(len(actual),mean_pred)
        for model,pred in [("28-day mean",mean_preds),("day-of-week seasonal mean",seasonal_pred)]:
            err=actual-pred
            rows.append({'sku':sku,'model':model,'holdout_days':len(actual),'mae':float(np.mean(np.abs(err))),
                         'rmse':float(np.sqrt(np.mean(err**2))),'wape_pct':float(100*np.sum(np.abs(err))/max(1,np.sum(actual)))})
    return pd.DataFrame(rows)

def replenishment_plan(products,sales,inventory,coverage_days=21,z_score=1.65):
    rows=[]
    start=sales.date.min(); end=sales.date.max()
    total_days=(end-start).days+1
    for p in products.to_dict("records"):
        hist=sales[sales.sku==p['sku']].groupby("date").units_sold.sum().reindex(pd.date_range(sales.date.min(), sales.date.max(), freq="D"), fill_value=0)
        daily_mean=float(hist.mean()) if len(hist) else 0.0
        daily_std=float(hist.std(ddof=1)) if len(hist)>1 else 0.0
        lead=int(p['lead_time_days'])
        safety=z_score*daily_std*math.sqrt(lead)
        reorder_point=daily_mean*lead+safety
        inv=inventory.loc[inventory.sku==p['sku']].iloc[0]
        position=float(inv.on_hand_units+inv.open_po_units)
        target=daily_mean*(lead+coverage_days)+safety
        raw_order=max(0,target-position)
        moq=int(p['min_order_qty'])
        order=math.ceil(raw_order/moq)*moq if raw_order>0 else 0
        rows.append({'sku':p['sku'],'product_name':p['product_name'],'category':p['category'],'supplier_id':p['supplier_id'],
                     'avg_daily_demand':round(daily_mean,3),'demand_std_daily':round(daily_std,3),'lead_time_days':lead,'min_order_qty':moq,
                     'safety_stock_units':math.ceil(safety),'reorder_point_units':math.ceil(reorder_point),
                     'on_hand_units':int(inv.on_hand_units),'open_po_units':int(inv.open_po_units),
                     'inventory_position_units':int(position),'target_stock_units':math.ceil(target),
                     'recommended_order_qty':order,'reorder_flag':bool(position<reorder_point)})
    return pd.DataFrame(rows).sort_values(['reorder_flag','recommended_order_qty'],ascending=[False,False])

def build_database(products,sales,inventory,kpis,monthly,forecast,plan):
    REPORTS.mkdir(exist_ok=True)
    with sqlite3.connect(REPORTS/'inventory_analytics.sqlite') as conn:
        for name,df in [('product_master',products),('daily_sales',sales),('inventory_snapshot',inventory),('sku_kpis',kpis),('monthly_sales',monthly),('forecast_backtest',forecast),('replenishment_plan',plan)]:
            x=df.copy()
            for c in x.columns:
                if pd.api.types.is_datetime64_any_dtype(x[c]): x[c]=x[c].astype(str)
            x.to_sql(name,conn,if_exists='replace',index=False)

def run():
    products,sales,inventory=load_inputs()
    validate_inputs(products,sales,inventory)
    monthly=monthly_sales(sales)
    kpis=sku_kpis(products,sales,inventory)
    forecast=backtest_forecasts(products,sales)
    plan=replenishment_plan(products,sales,inventory)
    REPORTS.mkdir(exist_ok=True)
    for name,df in [('monthly_sales',monthly),('sku_kpis',kpis),('forecast_backtest',forecast),('replenishment_plan',plan)]:
        df.to_csv(REPORTS/f'{name}.csv',index=False)
    build_database(products,sales,inventory,kpis,monthly,forecast,plan)
    plt.figure(figsize=(10,5)); plt.plot(monthly.month,monthly.revenue_hkd/1000); plt.title('Monthly revenue'); plt.xlabel('Month'); plt.ylabel('Revenue (HK$ thousands)'); plt.tight_layout(); plt.savefig(REPORTS/'monthly_revenue.png',dpi=160); plt.close()
    abc=kpis.groupby('abc_class',as_index=False).agg(skus=('sku','count'),inventory_value_hkd=('inventory_value_hkd','sum'))
    plt.figure(figsize=(7,4)); plt.bar(abc.abc_class,abc.skus); plt.title('SKU count by ABC class'); plt.xlabel('ABC class'); plt.ylabel('Number of SKUs'); plt.tight_layout(); plt.savefig(REPORTS/'abc_classification.png',dpi=160); plt.close()
    summary={'sales_rows':int(len(sales)),'product_count':int(len(products)),'date_start':sales.date.min().strftime('%Y-%m-%d'),
             'date_end':sales.date.max().strftime('%Y-%m-%d'),'total_revenue_hkd':round(float(monthly.revenue_hkd.sum()),2),
             'total_units_sold':int(sales.units_sold.sum()),'low_stock_skus':int(plan.reorder_flag.sum()),
             'recommended_total_order_units':int(plan.recommended_order_qty.sum()),
             'data_disclosure':'All product, sales and inventory records are synthetic.'}
    (REPORTS/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
