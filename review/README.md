# v7.1 数据审查报告

本目录是当前 `chemcore` 数据的只读快照，便于检查：

- **`chemlab_v7.1_data_review.html`**：离线交互仪表盘。可直接双击在浏览器打开。
  - 概览：数量卡片；点击试剂类别、状态、物种相态、反应规则类型的柱条，会跳到对应明细并自动套用筛选。
  - 物种 / 试剂 / 反应规则：搜索框 + 下拉筛选（相态、电荷、元素、体系、类别、状态、规则类型等）；颜色用色块直接显示；反应规则的“字段”可展开全部原始字段。
  - 每个明细页支持“导出当前 CSV”。
  - 反应规则可按 **19 个反应家族**（`family`）和 **4 档烈度**（`mild/moderate/vigorous/violent`）筛选；每个规则带家族与烈度标签。
  - 数据量：597 物种、686 试剂、338 反应规则（19 个反应家族）、40 组酸碱体系。
- **`chemlab_v7.1_data_review.xlsx`**：Excel 工作簿。工作表：`概览`、`物种`、`试剂`、`反应规则`、`规则原始字段`、`酸碱体系`、`统计`、`说明`。
  - 数据表首行冻结、带自动筛选；`色块` 列直接填充颜色。
  - `概览` 含核心数字、v7.1 专项数字和 4 张原生图表。
  - `规则原始字段` 保留 `ReactionRule` 的所有字段名与值，便于和 `chemcore/reactions.py` 对照。
  - `反应规则` 工作表包含反应家族和烈度列。
  - 化学组成、条件、Ksp 和备注均来自当前代码。

重新生成（在 `D:\work\chemlab_v7` 下）：

```bat
python tools\export_review.py              :: HTML + Excel
python tools\export_review.py --no-excel   :: 仅 HTML
```

HTML 生成只依赖 Python 标准库；Excel 生成需要 `openpyxl`。本机可用随环境附带的 Python 运行。报告不会修改 `chemcore` 数据；数据改动后可重新导出。
