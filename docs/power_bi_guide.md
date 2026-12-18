# Power BI dashboard guide

Load `reports/monthly_sales.csv`, `reports/sku_kpis.csv` and `reports/replenishment_plan.csv`.
Use `sku` as the relationship key between product-level tables. The monthly table has no SKU granularity.

## Pages

1. **Executive overview:** total revenue, gross profit, gross margin, units sold, SKU count, low-stock SKU count.
2. **Product performance:** revenue and units by product/category; ABC class distribution; margin by category.
3. **Inventory control tower:** on-hand units, days of cover, reorder point, recommended order quantity; supplier and category slicers.
4. **Forecast evaluation:** MAE/RMSE/WAPE by baseline forecast method.

## Starter DAX

```DAX
Units Sold = SUM(daily_sales[units_sold])
Gross Profit (HKD) = SUMX(daily_sales, daily_sales[units_sold] * (daily_sales[unit_price_hkd] - daily_sales[unit_cost_hkd]))
Low Stock SKUs = CALCULATE(DISTINCTCOUNT(replenishment_plan[sku]), replenishment_plan[reorder_flag] = TRUE())
Recommended Order Units = SUM(replenishment_plan[recommended_order_qty])
Inventory Value (HKD) = SUM(sku_kpis[inventory_value_hkd])
```

For accurate revenue totals across daily rows, prefer a calculated column or `SUMX`:

```DAX
Revenue (HKD) = SUMX(daily_sales, daily_sales[units_sold] * daily_sales[unit_price_hkd])
```

The `.pbix` file is not included. Build it in Power BI Desktop using the exported CSVs.
