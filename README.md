# 大数据采集与处理 · 实验6 数据处理

使用 Python 与 pandas 对课程提供的“药品销售数据.csv”完成空值清洗、实收金额统计、逐行特征计算和商品销量分组排序。本仓库是实验6的可复现代码、测试与聚合结果。

## 1. 数据与环境

原始数据含购买人编号等逐笔信息，因此**不提交到公开仓库**。请将课程下发的 `药品销售数据.csv` 原样放到下面的位置，不要改名：

```text
duyahui-pandas-lab6/
└── data/
    └── 药品销售数据.csv    # 仅本地保存，已被 .gitignore 忽略
```

- 原文件 SHA-256：`e91d4a3eb8a66e3a1dd3f837aff563ef8b660beb69859b72660ee5da6cff0ba1`
- 原始规模：6536 行 × 7 列；3 行含空值，清洗后为 6533 行 × 7 列。
- 开发与验证环境：Windows 11、Python 3.12.14、pandas 3.0.1、numpy 2.3.5。建议使用 Python 3.12 或更新版本。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. 运行与测试

```powershell
# 读取课程数据，在控制台输出四项要求的结果，并更新 results/ 中的聚合结果
python src/medicine_sales_analysis.py

# 可选：把带“单价”“折扣”的 6533 行明细另存到本地（文件含逐笔信息，默认不提交）
python src/medicine_sales_analysis.py --clean-output outputs/medicine_sales_enriched.csv

# 运行自包含的合成数据测试，共 5 项；不需要原始 CSV
python -m unittest discover -s tests -v
```

可选参数：`--data PATH` 指定输入 CSV，`--output-dir DIR` 指定汇总结果目录，`--top N` 指定控制台预览的排行数量（默认 15，不影响保存的完整 88 项排行）。

## 3. 四项要求与代码位置

核心代码：[src/medicine_sales_analysis.py](src/medicine_sales_analysis.py)；自动化测试：[tests/test_medicine_sales_analysis.py](tests/test_medicine_sales_analysis.py)。

| 实验要求 | 核心函数 | 实现要点 |
| --- | --- | --- |
| 1. 读取 CSV、去除空值记录，打印第一条有效记录 | [read_sales / clean_sales](src/medicine_sales_analysis.py#L27-L34) | `pd.read_csv(..., encoding="utf-8")`；`dropna(how="any")` 删除任意字段为空的整行；`reset_index(drop=True)` 后索引为 0～6532；`clean.loc[0]` 取第一条（此时等价于 `.iloc[0]`） |
| 2. 统计实收金额最大值、最小值、均值、和、方差 | [summarize_received_amount](src/medicine_sales_analysis.py#L37-L46) | 对 `sales["实收金额"]` 使用 `max`、`min`、`mean`、`sum`、`var`；`var()` 默认 `ddof=1`，为样本方差 |
| 3. 计算商品单价和折扣并添加两列 | [add_price_discount](src/medicine_sales_analysis.py#L49-L58) | `apply(lambda row: ..., axis=1)` 逐行计算；`单价 = 应收金额 / 销售数量`，`折扣 = 实收金额 / 应收金额`；在副本上添加“单价”“折扣”，不修改清洗后的原表 |
| 4. 按商品名称分组统计总销量并降序排列 | [rank_products_by_quantity](src/medicine_sales_analysis.py#L61-L64) | `groupby("商品名称")["销售数量"].sum()` 对同名商品的数量求和；`sort_values(ascending=False, kind="stable")` 降序排列 |

入口函数 [`main`](src/medicine_sales_analysis.py#L148-L211) 按上述顺序调用，并将统计量、质量检查信息写入 [`results/summary.json`](results/summary.json)，将完整 88 项排行写入 [`results/product_sales.csv`](results/product_sales.csv)。

## 4. 实际运行结果

以下值来自对课程原始 CSV 的实际运行，并保存在 `results/summary.json`。

### 要求1：清洗与第一条记录

原始数据 6536 条，删除 3 条含空值的记录后为 **6533 条**。各字段缺失单元格数：购药时间 2、购买人编号 2，商品编码、商品名称、销售数量、应收金额、实收金额各 1。删除后索引重排为 0～6532，第一条有效记录为：

| 购药时间 | 购买人编号 | 商品编码 | 商品名称 | 销售数量 | 应收金额 | 实收金额 |
| --- | --- | --- | --- | --- | --- | --- |
| 2018-01-01 星期五 | 1616528.0 | 236701.0 | 强力VC银翘片 | 6.0 | 82.8 | 69.0 |

原列因含空值被 pandas 读为 `float64`，所以编号和数量显示为小数形式；商品名称、购药时间保持字符串。

### 要求2：实收金额统计（6533 条清洗后记录）

| 最大值 | 最小值 | 均值 | 和 | 方差（样本，`ddof=1`） |
| ---: | ---: | ---: | ---: | ---: |
| 2650.00 | 0.03 | 46.757871 | 305469.17 | 6548.292386 |

均值、方差的更多小数位分别为 `46.75787080973519`、`6548.2923858669565`。若用总体方差 `ddof=0` 会得到 `6547.290045076223`，本实验遵循 pandas 的默认样本方差。

### 要求3：新增“单价”和“折扣”

清洗后的 DataFrame 由 7 列扩展为 **9 列、6533 行**，新增列顺序为“单价”“折扣”，两列均无缺失值。前几行的计算示例：

| 商品名称 | 销售数量 | 应收金额 | 实收金额 | 单价（应收/数量） | 折扣（实收/应收） |
| --- | ---: | ---: | ---: | ---: | ---: |
| 强力VC银翘片 | 6 | 82.80 | 69.00 | 13.800000 | 0.833333 |
| 清热解毒口服液 | 1 | 28.00 | 24.64 | 28.000000 | 0.880000 |
| 感康 | 2 | 16.80 | 15.00 | 8.400000 | 0.892857 |
| 三九感冒灵 | 1 | 28.00 | 28.00 | 28.000000 | 1.000000 |
| 三九感冒灵 | 8 | 224.00 | 208.00 | 28.000000 | 0.928571 |

计算列保留双精度浮点原值；上表和控制台仅为展示保留 6 位小数，DataFrame 内不是舍入后的值。实际数据中两个分母均为正数，不存在零除或无穷值。

### 要求4：商品总销量排行

按**原始商品名称**分组得到 **88 种**商品，总销量 **15663**，与清洗后“销售数量”列合计一致。降序前 10 名：

| 名次 | 商品名称 | 总销量 |
| ---: | --- | ---: |
| 1 | 苯磺酸氨氯地平片(安内真) | 1773 |
| 2 | 开博通 | 1456 |
| 3 | 酒石酸美托洛尔片(倍他乐克) | 1122 |
| 4 | 苯磺酸氨氯地平片(络活喜) | 822 |
| 5 | 硝苯地平片(心痛定) | 815 |
| 6 | 复方利血平片(复方降压片) | 514 |
| 7 | G琥珀酸美托洛尔缓释片(倍他乐克) | 509 |
| 8 | 缬沙坦胶囊(代文) | 405 |
| 9 | 非洛地平缓释片(波依定) | 368 |
| 10 | KG替米沙坦片(欧美宁)(6盒/疗程) | 351 |

完整 88 项降序结果见 [`results/product_sales.csv`](results/product_sales.csv)（列：名次、商品名称、总销量）。同销量使用 `rank(method="min")` 共享名次，并配合稳定排序；不会把相同销量误写成不同的真实差距。

## 5. 数据质量观察与口径

- **统计范围**：要求2、3、4均使用要求1中去除 3 条含空值记录后的 6533 条数据，而不是原始 6536 条。
- **索引问题**：`dropna()` 不会自动重排索引，直接打印第一条仍可能是原始索引 0；显式 `reset_index(drop=True)` 后索引连续，`.loc[0]` 与 `.iloc[0]` 才严格等价。链接中的第一步就完成了重置。
- **折扣大于 1**：989 条折扣等于 1，9 条折扣大于 1（最大值约 3.482143，即实收大于应收）。这些是原始记录中的真实值；本实验只按给定公式计算，不修改业务数据、不擅自删除异常值，建议业务核对是否为优惠口径、录入或应收字段异常。
- **商品名称不统一**：88 个名称包含字母前缀、商品别名或近似名称（如“开博通”与“开博通一/开博通二”）。本实验严格按原商品名称分组，不做主观合并；数据清洗规则之外的商品实体归并需要额外业务依据。
- **方差口径**：`Series.var()` 是样本方差（`ddof=1`），不是除以 n 的总体方差。报告和 JSON 已明确标注。
- **输出与隐私**：`results/summary.json` 包含聚合统计、前 15 名汇总和单条首记录核验值；`results/product_sales.csv` 只有商品级汇总。原始 CSV 与 `--clean-output` 的逐笔明细含购买人信息，已被 `.gitignore` 排除，不应推送到公开仓库。

## 6. 测试与目录

`python -m unittest discover -s tests -v` 的 5 项测试全部通过：清洗与索引重置、样本方差、两列公式且不修改输入、分组求和降序、CLI 写出结果的一致性。测试使用自造的小型 CSV，其中包含部分字段缺失和整行为空的记录、重复商品名称及需要循环小数的计算，不读取也不修改课程原始数据。

```text
.
├── data/README.md                 # 原始数据放置方法、校验值与隐私说明
├── requirements.txt
├── results/
│   ├── summary.json               # 实际数据运行得到的指标和质量检查
│   └── product_sales.csv          # 全部 88 种商品总销量降序结果
├── src/
│   └── medicine_sales_analysis.py # 实验代码与 JSON/CSV 导出
└── tests/
    └── test_medicine_sales_analysis.py
```
