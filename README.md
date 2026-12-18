# F&B Inventory and Replenishment Optimisation

A small end-to-end operations analytics project for a hypothetical Hong Kong food retailer / distributor. It covers daily SKU sales, product profitability, ABC inventory classification, baseline demand forecasting and reorder recommendations.

## Data disclosure

**Every row in `data/` is synthetic and was generated for this portfolio project.** It is not data from Bain Marie, Corso Italia, or any other employer. The fictional dataset represents 30 products across pasta, sauces, dairy, bakery and beverages, two years of daily demand, and a single warehouse snapshot. Do not describe the results as actual business savings or as a deployment at a real company.

## Why it is relevant

The workflow reflects common supply-chain and analytics questions: which products drive value, what is selling, how much inventory is on hand, which SKUs may need replenishment, and how simple forecast baselines perform on an unseen holdout period.

## Tech stack

Python, pandas, NumPy, SQLite, SQL, matplotlib, Power BI.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m src.pipeline
```

Sample output charts (generated from the disclosed synthetic data):

![Monthly revenue](reports/monthly_revenue.png)

![ABC classification](reports/abc_classification.png)

Outputs in `reports/`:

- `monthly_sales.csv` — monthly units, revenue, COGS, gross profit and gross margin
- `sku_kpis.csv` — SKU sales, ABC class, stock value and days of cover
- `forecast_backtest.csv` — per-SKU MAE, RMSE and WAPE for two simple baselines
- `replenishment_plan.csv` — safety stock, reorder point, inventory position and suggested order quantity
- `summary.json` — dataset and run-level summary
- `inventory_analytics.sqlite` — queryable SQLite database
- `monthly_revenue.png`, `abc_classification.png` — generated charts

## Methods

### ABC classification

SKUs are ranked by total cost-of-goods usage value over the full two-year sample period, then assigned A/B/C classes using cumulative value thresholds of 80% and 95%. This is a conventional prioritisation heuristic, not a universal rule.

### Forecast backtest

The last 56 calendar days are held out. Two transparent baselines are compared:

- 28-day average demand
- Average demand by day of week from the training period

Metrics: MAE, RMSE and WAPE. These baselines are deliberately simple and provide a benchmark before trying ETS, ARIMA or machine-learning models. No future observations are used when fitting the baseline forecasts.

### Replenishment policy

The pipeline calculates a simple reorder point:

`reorder point = average daily demand × supplier lead time + safety stock`

Safety stock uses `z × daily demand standard deviation × sqrt(lead time)`, with a default z-score of 1.65. The order-up-to target covers lead time plus 21 days. The suggested quantity subtracts on-hand and open-PO units. This is an illustrative policy and assumes lead time is fixed and daily demand is approximately independent; real deployments need service-level, MOQ, pack-size, expiry, shelf-life and supplier constraints.

## SQL

Run the statements in `sql/analysis_queries.sql` against `reports/inventory_analytics.sqlite`.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Power BI

See [`docs/power_bi_guide.md`](docs/power_bi_guide.md) for page design and starter DAX. The `.pbix` is not included; build the report in Power BI Desktop from the CSV outputs.

## Suggested interview discussion

1. Why use a time-based holdout instead of a random train/test split?
2. Why compare a seasonal weekday baseline against a global moving average?
3. What assumptions are embedded in the safety-stock formula?
4. How would you improve the model for perishable products, promotions, stockouts and supplier uncertainty?
5. What additional tables would you need for multi-warehouse and purchase-order analysis?
