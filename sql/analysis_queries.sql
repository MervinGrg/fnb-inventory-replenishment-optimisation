-- Run against reports/inventory_analytics.sqlite after python -m src.pipeline.

-- 1. Sales trend and gross margin by month
SELECT month, ROUND(revenue_hkd, 2) AS revenue_hkd,
       ROUND(gross_profit_hkd, 2) AS gross_profit_hkd,
       ROUND(gross_margin_pct, 1) AS gross_margin_pct
FROM monthly_sales ORDER BY month;

-- 2. Highest-revenue SKUs
SELECT sku, product_name, category, total_units_sold, ROUND(revenue_hkd,2) AS revenue_hkd
FROM sku_kpis ORDER BY revenue_hkd DESC LIMIT 10;

-- 3. Current reorder recommendations
SELECT sku, product_name, supplier_id, on_hand_units, open_po_units,
       reorder_point_units, recommended_order_qty
FROM replenishment_plan WHERE reorder_flag = 1
ORDER BY recommended_order_qty DESC;

-- 4. Inventory value by ABC class
SELECT abc_class, COUNT(*) AS sku_count,
       ROUND(SUM(inventory_value_hkd),2) AS inventory_value_hkd
FROM sku_kpis GROUP BY abc_class ORDER BY abc_class;

-- 5. Compare baseline forecasts on the holdout period
SELECT model, ROUND(AVG(mae),2) AS avg_mae,
       ROUND(AVG(rmse),2) AS avg_rmse, ROUND(AVG(wape_pct),2) AS avg_wape_pct
FROM forecast_backtest GROUP BY model ORDER BY avg_mae;
