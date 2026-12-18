import sys, unittest
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.pipeline import load_inputs, validate_inputs, monthly_sales, replenishment_plan, backtest_forecasts

class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.products,cls.sales,cls.inventory=load_inputs()
        validate_inputs(cls.products,cls.sales,cls.inventory)

    def test_sales_dataset_is_two_years(self):
        self.assertGreaterEqual((self.sales.date.max()-self.sales.date.min()).days,700)

    def test_monthly_revenue_is_nonnegative(self):
        out=monthly_sales(self.sales)
        self.assertTrue((out.revenue_hkd>=0).all())

    def test_replenishment_is_nonnegative(self):
        out=replenishment_plan(self.products,self.sales,self.inventory)
        self.assertTrue((out.recommended_order_qty>=0).all())
        self.assertEqual(len(out),len(self.products))

    def test_backtest_has_two_baselines(self):
        out=backtest_forecasts(self.products,self.sales)
        self.assertIn('28-day mean',set(out.model))
        self.assertIn('day-of-week seasonal mean',set(out.model))

if __name__=='__main__': unittest.main()
