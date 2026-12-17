"""大数据采集与处理 · 实验6：基于 pandas 的药品销售数据处理。

输入是课程提供的 ``药品销售数据.csv``。程序依次完成：
1. 读取 CSV，删除含空值的记录，并打印第一条有效记录；
2. 统计实收金额的最大值、最小值、均值、和、样本方差；
3. 用 apply + lambda 逐行计算“单价”和“折扣”，并添加为两列；
4. 按商品名称分组统计总销量，降序排列并导出。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data" / "药品销售数据.csv"
DEFAULT_OUTPUT = ROOT / "results"


def read_sales(csv_path: str | Path) -> pd.DataFrame:
    """按 UTF-8 读取原始销售数据，不做隐式清洗。"""
    return pd.read_csv(csv_path, encoding="utf-8")


def clean_sales(raw: pd.DataFrame) -> pd.DataFrame:
    """删除任意字段为空的行，重置索引以便使用 .loc[0] 或 .iloc[0]。"""
    return raw.dropna(how="any").reset_index(drop=True)


def summarize_received_amount(sales: pd.DataFrame) -> dict[str, float]:
    """计算实收金额的五个统计量；方差使用 pandas 默认的样本方差 ddof=1。"""
    received = sales["实收金额"]
    return {
        "最大值": float(received.max()),
        "最小值": float(received.min()),
        "均值": float(received.mean()),
        "和": float(received.sum()),
        "方差": float(received.var()),
    }


def add_price_discount(sales: pd.DataFrame) -> pd.DataFrame:
    """用 apply(axis=1) 和 lambda 计算单价、折扣，返回添加两列后的新表。"""
    enriched = sales.copy()
    enriched["单价"] = enriched.apply(
        lambda row: row["应收金额"] / row["销售数量"], axis=1
    )
    enriched["折扣"] = enriched.apply(
        lambda row: row["实收金额"] / row["应收金额"], axis=1
    )
    return enriched


def rank_products_by_quantity(sales: pd.DataFrame) -> pd.Series:
    """按商品名称汇总销售数量，并降序排序；相同销量按商品名称稳定排列。"""
    totals = sales.groupby("商品名称", sort=True)["销售数量"].sum()
    return totals.sort_values(ascending=False, kind="stable")


def build_summary(
    raw: pd.DataFrame,
    clean: pd.DataFrame,
    enriched: pd.DataFrame,
    stats: dict[str, float],
    ranking: pd.Series,
    source_path: str | Path,
) -> dict[str, Any]:
    """汇总可复核的指标；不把购买人编号等逐笔明细写入公开结果。"""
    source = Path(source_path)
    first_record = {str(k): _native(v) for k, v in clean.loc[0].items()}
    new_columns = ["单价", "折扣"]
    price = enriched["单价"]
    discount = enriched["折扣"]
    return {
        "dataset": {
            "source_file": source.name,
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "raw_rows": int(raw.shape[0]),
            "raw_columns": int(raw.shape[1]),
            "missing_cells_by_column": {
                str(k): int(v) for k, v in raw.isna().sum().items()
            },
            "rows_with_missing_values": int(raw.isna().any(axis=1).sum()),
            "clean_rows": int(clean.shape[0]),
            "clean_columns": int(clean.shape[1]),
            "clean_index_start": int(clean.index[0]),
            "clean_index_end": int(clean.index[-1]),
            "first_record": first_record,
        },
        "received_amount": stats,
        "feature_engineering": {
            "rows": int(enriched.shape[0]),
            "column_count": int(enriched.shape[1]),
            "columns": [str(c) for c in enriched.columns],
            "new_columns": new_columns,
            "missing_values_in_new_columns": int(enriched[new_columns].isna().sum().sum()),
            "unit_price": {
                "min": float(price.min()),
                "max": float(price.max()),
                "mean": float(price.mean()),
                "median": float(price.median()),
            },
            "discount": {
                "min": float(discount.min()),
                "max": float(discount.max()),
                "mean": float(discount.mean()),
                "median": float(discount.median()),
                "equal_one_rows": int((discount == 1).sum()),
                "greater_than_one_rows": int((discount > 1).sum()),
            },
        },
        "product_sales": {
            "product_count": int(ranking.size),
            "sales_quantity_total": float(ranking.sum()),
            "top15": [
                {"商品名称": str(name), "总销量": int(quantity)}
                for name, quantity in ranking.head(15).items()
            ],
        },
        "environment": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
        },
    }


def _native(value: Any) -> Any:
    """把 numpy 标量转成能写入 JSON 的原生 Python 标量。"""
    return value.item() if hasattr(value, "item") else value


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="实验6：药品销售数据处理")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="原始 CSV 路径")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT, help="汇总结果目录")
    parser.add_argument("--top", type=int, default=15, help="控制台显示销量前多少种商品")
    parser.add_argument("--clean-output", type=Path, default=None, help="可选：另存逐笔扩展明细")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.data.is_file():
        raise SystemExit(
            f"未找到数据文件：{args.data}\n"
            f"请把课程提供的《药品销售数据.csv》放到 {DEFAULT_DATA.parent} 后重试。"
        )

    print("=" * 66)
    print("实验6 数据处理：药品销售数据分析")
    print("=" * 66)

    raw = read_sales(args.data)
    clean = clean_sales(raw)
    print("\n【要求1】读取 CSV、去除空值并打印第一条记录")
    print(f"原始数据：{raw.shape[0]} 行，{raw.shape[1]} 列")
    print(f"含空值的记录：{int(raw.isna().any(axis=1).sum())} 条（已删除）")
    print(f"清洗后数据：{clean.shape[0]} 行，{clean.shape[1]} 列；索引已重置为 0 开始")
    print("第一条记录（clean.loc[0]）：")
    print(clean.loc[0].to_string())

    stats = summarize_received_amount(clean)
    print("\n【要求2】“实收金额”的统计量")
    print(f"最大值：{stats['最大值']:.6f}")
    print(f"最小值：{stats['最小值']:.6f}")
    print(f"均值：{stats['均值']:.6f}")
    print(f"和：{stats['和']:.2f}")
    print(f"方差（样本方差，ddof=1）：{stats['方差']:.6f}")

    enriched = add_price_discount(clean)
    view = enriched.loc[:4, ["商品名称", "销售数量", "应收金额", "实收金额", "单价", "折扣"]]
    print("\n【要求3】计算单价和折扣，并添加到 DataFrame")
    print(f"添加列后的形状：{enriched.shape}；列名：{', '.join(enriched.columns)}")
    print("前 5 条记录（仅显示时保留 6 位小数，计算保留原始精度）：")
    with pd.option_context("display.unicode.east_asian_width", True):
        print(view.to_string(index=False, float_format=lambda value: f"{value:.6f}"))
    print(f"新增列缺失值：{int(enriched[['单价', '折扣']].isna().sum().sum())}")
    print(f"折扣等于 1：{int((enriched['折扣'] == 1).sum())} 条；"
          f"折扣大于 1：{int((enriched['折扣'] > 1).sum())} 条（均按原值保留）")

    ranking = rank_products_by_quantity(clean)
    print("\n【要求4】按商品名称分组统计总销量并降序排序")
    print(f"商品种类：{ranking.size} 种；销售数量合计：{ranking.sum():.0f}")
    print(f"总销量前 {args.top} 名（全部 {ranking.size} 项已导出）：")
    for position, (name, quantity) in enumerate(ranking.head(args.top).items(), start=1):
        print(f"{position:>2}. {name}：{quantity:.0f}")

    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary(raw, clean, enriched, stats, ranking, args.data)
    (output_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    products = ranking.rename_axis("商品名称").reset_index(name="总销量")
    # 课程数据的销售数量均为整数；导出为整数便于阅读，控制台与汇总 JSON 不受影响。
    products["总销量"] = products["总销量"].astype("int64")
    ranks = products["总销量"].rank(method="min", ascending=False).astype(int)
    products.insert(0, "名次", ranks)
    products.to_csv(output_dir / "product_sales.csv", index=False, encoding="utf-8-sig")
    if args.clean_output is not None:
        args.clean_output.parent.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(args.clean_output, index=False, encoding="utf-8-sig")
    print(f"\n已保存：{output_dir / 'summary.json'}、{output_dir / 'product_sales.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
