"""不依赖课程数据的单元测试；用小型合成数据验证清洗、计算、排序和导出。"""

from __future__ import annotations

import contextlib
import io
import json
import math
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from medicine_sales_analysis import (  # noqa: E402
    add_price_discount,
    clean_sales,
    main,
    rank_products_by_quantity,
    read_sales,
    summarize_received_amount,
)


HEADER = "购药时间,购买人编号,商品编码,商品名称,销售数量,应收金额,实收金额"
ROWS = [
    "2018-01-01 星期一,1001,101,药品A,2,20,18",
    "2018-01-02 星期二,1002,102,药品B,1,10,8.5",
    "2018-01-03 星期三,,103,药品C,3,30,27",
    "2018-01-04 星期四,1004,104,药品A,4,41,36.9",
    "2018-01-05 星期五,1005,105,药品B,6,62,54",
    "2018-01-06 星期六,1006,106,,2,12,10",
    "2018-01-07 星期日,1007,107,药品C,5,50,50",
    ",,,,,,",
]


class MedicineSalesTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.csv_path = self.temp / "sales.csv"
        self.csv_path.write_text("\n".join([HEADER, *ROWS]) + "\n", encoding="utf-8")
        self.raw = read_sales(self.csv_path)
        self.clean = clean_sales(self.raw)

    def test_read_and_clean_drops_any_missing_row_and_resets_index(self) -> None:
        self.assertEqual(self.raw.shape, (8, 7))
        self.assertEqual(int(self.raw.isna().any(axis=1).sum()), 3)
        self.assertEqual(self.clean.shape, (5, 7))
        self.assertEqual(self.clean.index.tolist(), [0, 1, 2, 3, 4])
        self.assertEqual(self.clean.loc[0, "商品名称"], "药品A")
        self.assertFalse(self.clean.isna().any().any())
        pd.testing.assert_series_equal(self.clean.loc[0], self.clean.iloc[0])

    def test_received_amount_statistics_use_sample_variance(self) -> None:
        result = summarize_received_amount(self.clean)
        values = [18.0, 8.5, 36.9, 54.0, 50.0]
        self.assertEqual(set(result), {"最大值", "最小值", "均值", "和", "方差"})
        self.assertAlmostEqual(result["最大值"], max(values), places=12)
        self.assertAlmostEqual(result["最小值"], min(values), places=12)
        self.assertAlmostEqual(result["均值"], statistics.fmean(values), places=12)
        self.assertAlmostEqual(result["和"], math.fsum(values), places=12)
        self.assertAlmostEqual(result["方差"], statistics.variance(values), places=10)
        self.assertNotAlmostEqual(result["方差"], statistics.pvariance(values), places=3)

    def test_price_and_discount_columns_follow_formulas_without_mutating_input(self) -> None:
        enriched = add_price_discount(self.clean)
        self.assertEqual(list(enriched.columns), list(self.clean.columns) + ["单价", "折扣"])
        self.assertNotIn("单价", self.clean.columns)
        expected_price = [10.0, 10.0, 10.25, 62 / 6, 10.0]
        expected_discount = [0.9, 0.85, 0.9, 54 / 62, 1.0]
        for i, (price, discount) in enumerate(zip(expected_price, expected_discount)):
            self.assertAlmostEqual(enriched.loc[i, "单价"], price, places=15)
            self.assertAlmostEqual(enriched.loc[i, "折扣"], discount, places=15)
        self.assertEqual(int(enriched[["单价", "折扣"]].isna().sum().sum()), 0)

    def test_groupby_total_quantity_is_sorted_descending(self) -> None:
        ranking = rank_products_by_quantity(self.clean)
        self.assertEqual(ranking.index.tolist(), ["药品B", "药品A", "药品C"])
        self.assertEqual(ranking.tolist(), [7.0, 6.0, 5.0])
        self.assertEqual(ranking.sum(), self.clean["销售数量"].sum())
        self.assertTrue(ranking.is_monotonic_decreasing)

    def test_cli_writes_consistent_outputs(self) -> None:
        out = self.temp / "results"
        details = self.temp / "private" / "enriched.csv"
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            status = main([
                "--data", str(self.csv_path), "--output-dir", str(out),
                "--top", "2", "--clean-output", str(details),
            ])
        self.assertEqual(status, 0)
        for heading in ("要求1", "要求2", "要求3", "要求4"):
            self.assertIn(heading, buffer.getvalue())
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["dataset"]["raw_rows"], 8)
        self.assertEqual(summary["dataset"]["clean_rows"], 5)
        self.assertEqual(summary["dataset"]["rows_with_missing_values"], 3)
        self.assertEqual(summary["dataset"]["first_record"]["购买人编号"], 1001.0)
        self.assertEqual(summary["received_amount"]["最大值"], 54.0)
        self.assertEqual(summary["feature_engineering"]["rows"], 5)
        self.assertEqual(summary["feature_engineering"]["column_count"], 9)
        self.assertEqual(summary["feature_engineering"]["discount"]["greater_than_one_rows"], 0)
        self.assertEqual(summary["product_sales"]["product_count"], 3)
        self.assertEqual(summary["product_sales"]["sales_quantity_total"], 18.0)
        self.assertEqual([x["商品名称"] for x in summary["product_sales"]["top15"]],
                         ["药品B", "药品A", "药品C"])
        self.assertEqual([x["总销量"] for x in summary["product_sales"]["top15"]], [7, 6, 5])
        self.assertIn("总销量前 2 名", buffer.getvalue())
        self.assertNotIn("总销量前 3 名", buffer.getvalue())
        products = pd.read_csv(out / "product_sales.csv", encoding="utf-8-sig")
        self.assertEqual(products["商品名称"].tolist(), ["药品B", "药品A", "药品C"])
        self.assertEqual(products["总销量"].tolist(), [7, 6, 5])
        self.assertEqual(products["名次"].tolist(), [1, 2, 3])
        saved = pd.read_csv(details, encoding="utf-8-sig")
        self.assertEqual(saved.shape, (5, 9))
        self.assertAlmostEqual(saved.loc[3, "折扣"], 54 / 62, places=15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
