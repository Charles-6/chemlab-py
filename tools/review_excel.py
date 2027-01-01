"""Excel writer for the v7.1 data review workbook.

This module is deliberately separate from ``export_review.py`` so the HTML
report can be generated with the standard library alone.  It needs openpyxl
(the bundled review Python has it).
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Microsoft YaHei"
INK = "172033"
MUTED = "64748B"
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(name=FONT, size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name=FONT, size=19, bold=True, color="1F4E79")
SUBTITLE_FONT = Font(name=FONT, size=10, color=MUTED)
SECTION_FONT = Font(name=FONT, size=12, bold=True, color="1F4E79")
BODY_FONT = Font(name=FONT, size=10, color=INK)
BOLD_FONT = Font(name=FONT, size=10, bold=True, color=INK)
BAND_FILL = PatternFill("solid", fgColor="F8FAFC")
SECTION_FILL = PatternFill("solid", fgColor="EAF2FB")
THIN = Side(style="thin", color="D8E2EE")
BOTTOM = Border(bottom=THIN)

NUMBER_FORMATS = {
    "molar_mass": "0.0000",
    "epsilon": "0.0000",
    "density": "0.000",
    "stock_molarity": "0.000",
    "rate": "0.000",
    "ksp": "0.00E+00",
    "henry": "0.00E+00",
    "h_per_mol": "0.000",
    "base_per_mol": "0.000",
    "gas_per_mol": "0.000",
    "ion_coeff": "0.000",
    "also_coeff": "0.000",
    "partner_coeff": "0.000",
    "product_solid_coeff": "0.000",
    "co_ion_coeff": "0.000",
    "min_ph": "0.000",
    "max_ph": "0.000",
    "min_temp_c": "0.000",
    "partner_min_molarity": "0.000",
    "partner_max_molarity": "0.000",
}


def _rgba(color_hex: str | None) -> PatternFill | None:
    if not color_hex:
        return None
    return PatternFill("solid", fgColor=color_hex.lstrip("#").upper())


def _style_header(ws, widths: list[float], *, freeze: str = "C2", wrap_headers: bool = True) -> None:
    ws.freeze_panes = freeze
    ws.sheet_view.showGridLines = False
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.row_dimensions[1].height = 34
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=wrap_headers)
        cell.border = BOTTOM


def _style_body(ws, *, first_row: int, last_row: int, last_col: int, wrap_cols: set[int] | None = None) -> None:
    wrap_cols = wrap_cols or set()
    for row_idx in range(first_row, last_row + 1):
        for col_idx in range(1, last_col + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = BODY_FONT
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=col_idx in wrap_cols,
            )
            if row_idx % 2 == 0:
                cell.fill = BAND_FILL


def _make_sheet(
    wb: Workbook,
    title: str,
    headers: list[str],
    rows: list[list],
    widths: list[float],
    *,
    wrap_cols: set[int] | None = None,
    number_cols: dict[int, str] | None = None,
    tab_color: str | None = None,
):
    ws = wb.create_sheet(title)
    if tab_color:
        ws.sheet_properties.tabColor = tab_color
    ws.append(headers)
    for row in rows:
        ws.append(row)
    _style_header(ws, widths)
    _style_body(ws, first_row=2, last_row=len(rows) + 1, last_col=len(headers), wrap_cols=wrap_cols)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    for col_idx, number_format in (number_cols or {}).items():
        for row_idx in range(2, len(rows) + 2):
            ws.cell(row=row_idx, column=col_idx).number_format = number_format
    return ws


def _style_metric_table(ws, start_row: int, start_col: int, rows: list[tuple[str, object]], *, header: str) -> None:
    """Small two-column metric table for the overview sheet."""
    ws.merge_cells(start_row=start_row, start_column=start_col, end_row=start_row, end_column=start_col + 1)
    head = ws.cell(row=start_row, column=start_col, value=header)
    head.font = SECTION_FONT
    head.fill = SECTION_FILL
    head.alignment = Alignment(vertical="center")
    ws.cell(row=start_row, column=start_col + 1).fill = SECTION_FILL
    for offset, (label, value) in enumerate(rows, start=1):
        label_cell = ws.cell(row=start_row + offset, column=start_col, value=label)
        value_cell = ws.cell(row=start_row + offset, column=start_col + 1, value=value)
        label_cell.font = BODY_FONT
        value_cell.font = BOLD_FONT
        value_cell.alignment = Alignment(horizontal="right")
        label_cell.border = BOTTOM
        value_cell.border = BOTTOM


def _bar_chart(
    ws_stats, *, title: str, category_col: int, value_col: int, last_row: int,
    width: float = 16.0, height: float = 8.5,
) -> BarChart:
    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = title
    chart.width = width
    chart.height = height
    chart.legend = None
    data = Reference(ws_stats, min_col=value_col, min_row=1, max_row=last_row)
    cats = Reference(ws_stats, min_col=category_col, min_row=2, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showVal = True
    chart.dataLabels.showSerName = False
    chart.dataLabels.showCatName = False
    chart.dataLabels.showLegendKey = False
    chart.dataLabels.dLblPos = "outEnd"
    chart.series[0].graphicalProperties.solidFill = "2563EB"
    chart.y_axis.majorGridlines = None
    return chart


def _pie_chart(ws_stats, *, title: str, category_col: int, value_col: int, last_row: int) -> PieChart:
    chart = PieChart()
    chart.title = title
    chart.width = 15
    chart.height = 8.5
    data = Reference(ws_stats, min_col=value_col, min_row=1, max_row=last_row)
    cats = Reference(ws_stats, min_col=category_col, min_row=2, max_row=last_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.dataLabels = DataLabelList()
    chart.dataLabels.showPercent = True
    chart.dataLabels.showVal = False
    chart.dataLabels.showSerName = False
    chart.dataLabels.showCatName = False
    chart.dataLabels.showLegendKey = False
    chart.legend.position = "r"
    return chart


def _overview_sheet(wb: Workbook, data: dict) -> None:
    ws = wb.active
    ws.title = "概览"
    ws.sheet_properties.tabColor = "2563EB"
    ws.sheet_view.showGridLines = False
    ws.merge_cells("A1:O1")
    title = ws["A1"]
    title.value = "ChemLab v7.1 数据审查"
    title.font = TITLE_FONT
    title.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 32
    ws.merge_cells("A2:O2")
    subtitle = ws["A2"]
    subtitle.value = (
        f"{data['meta']['counts']['species']} 物种 · "
        f"{data['meta']['counts']['reagents']} 试剂 · "
        f"{data['meta']['counts']['rules']} 反应规则 · "
        f"生成 {data['meta']['generated']}"
    )
    subtitle.font = SUBTITLE_FONT
    ws.row_dimensions[2].height = 20

    counts = data["meta"]["counts"]
    core = [
        ("物种", counts["species"]),
        ("试剂", counts["reagents"]),
        ("反应规则", counts["rules"]),
        ("反应家族", counts["families"]),
        ("元素", counts["elements"]),
        ("稳定核素", counts["stable_nuclides"]),
        ("酸碱/水解体系", counts["systems"]),
        ("有 ≥3 种相关试剂的元素", f"{counts['elements_ge3']} / {counts['elements']}"),
        ("v7.1 新增规则", counts["new_rules"]),
    ]
    special = [
        ("Ksp 沉淀", counts["precipitate"]),
        ("燃烧", counts["combustion"]),
        ("Cu/Ag + HNO₃", counts["hno3"]),
        ("卤素置换", counts["halogen"]),
        ("络合", counts["complex"]),
        ("草酸/磷酸/氟化物酸解", counts["acid_dissolution"]),
        ("v7.1 新增合计", counts["new_rules"]),
    ]
    _style_metric_table(ws, 4, 1, core, header="核心数字")
    _style_metric_table(ws, 4, 4, special, header="v7.1 反应逻辑专项")
    note = ws.cell(row=14, column=1, value=(
        "使用提示：在“物种 / 试剂 / 反应规则”工作表中点击表头的筛选箭头；"
        "“规则原始字段”保留 ReactionRule 的原始字段，便于与代码对照。"
        "右侧图表的数据取自“统计”工作表。"
    ))
    note.font = Font(name=FONT, size=9, color=MUTED, italic=True)
    ws.merge_cells("A14:O14")
    ws.column_dimensions["A"].width = 27
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 2
    ws.column_dimensions["D"].width = 24
    ws.column_dimensions["E"].width = 12
    ws.column_dimensions["F"].width = 2
    for col in "GHIJKLMNO":
        ws.column_dimensions[col].width = 13

    ws_stats = wb["统计"]
    last_cat = 1 + len(data["charts"]["reagent_categories"])
    last_kind = 1 + len(data["charts"]["reagent_kinds"])
    last_phase = 1 + len(data["charts"]["species_phases"])
    last_rule = 1 + len(data["charts"]["rule_kinds"])
    ws.add_chart(_bar_chart(
        ws_stats, title="试剂类别分布", category_col=1, value_col=2, last_row=last_cat
    ), "A16")
    ws.add_chart(_pie_chart(
        ws_stats, title="试剂状态分布", category_col=4, value_col=5, last_row=last_kind
    ), "J16")
    ws.add_chart(_pie_chart(
        ws_stats, title="物种相态分布", category_col=7, value_col=8, last_row=last_phase
    ), "A36")
    ws.add_chart(_bar_chart(
        ws_stats, title="反应规则类型分布", category_col=10, value_col=11, last_row=last_rule,
        width=18.0, height=13.0,
    ), "J36")


def _stats_sheet(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("统计")
    ws.sheet_properties.tabColor = "94A3B8"
    ws.sheet_view.showGridLines = False
    tables = [
        ("试剂类别", "数量", data["charts"]["reagent_categories"], 1),
        ("试剂状态", "数量", data["charts"]["reagent_kinds"], 4),
        ("物种相态", "数量", data["charts"]["species_phases"], 7),
        ("反应规则类型", "数量", data["charts"]["rule_kinds"], 10),
    ]
    for title, value_header, items, col in tables:
        ws.cell(row=1, column=col, value=title)
        ws.cell(row=1, column=col + 1, value=value_header)
        for row_idx, item in enumerate(items, start=2):
            ws.cell(row=row_idx, column=col, value=item["label"])
            ws.cell(row=row_idx, column=col + 1, value=item["count"])
    _style_header(ws, [18, 10, 2, 18, 10, 2, 16, 10, 2, 24, 10], freeze="A2")
    for row_idx in range(2, 17):
        for col in range(1, 12):
            cell = ws.cell(row=row_idx, column=col)
            cell.font = BODY_FONT
            cell.alignment = Alignment(vertical="center")


def _species_sheet(wb: Workbook, data: dict) -> None:
    headers = [
        "ID", "名称", "化学式", "电荷", "相态", "相态代码", "摩尔质量",
        "ε", "密度", "危害", "酸碱体系", "元素", "颜色 RGB", "色块",
    ]
    rows = []
    for s in data["species"]:
        rows.append([
            s["id"], s["name"], s["formula_fmt"], s["charge_label"], s["phase_label"],
            s["phase"], s["molar_mass"], s["epsilon"], s["density"], s["hazard"],
            s["system_label"], ", ".join(s["elements"]), s["color_hex"], None,
        ])
    ws = _make_sheet(
        wb, "物种", headers, rows,
        [16, 28, 22, 8, 11, 9, 12, 11, 9, 16, 36, 24, 12, 10],
        wrap_cols={11, 12}, number_cols={7: "0.0000", 8: "0.0000", 9: "0.000"},
        tab_color="16A34A",
    )
    ws.auto_filter.ref = f"A1:N{len(rows) + 1}"
    swatch_col = 14
    for row_idx, s in enumerate(data["species"], start=2):
        fill = _rgba(s["color_hex"])
        if fill:
            ws.cell(row=row_idx, column=swatch_col).fill = fill
    # Keep header cells from being covered by the swatch fill loop (loop starts at 2).


def _reagent_sheet(wb: Workbook, data: dict) -> None:
    headers = [
        "ID", "名称", "化学式", "类别", "状态", "Stock (M)", "组成", "溶剂",
        "摩尔质量", "密度", "危害", "不透明度", "颜色 RGB", "色块", "元素",
    ]
    rows = []
    for r in data["reagents"]:
        stock = r["stock_molarity"] if r["kind"] == "solution" else None
        rows.append([
            r["id"], r["name"], r["formula_fmt"], r["category_label"], r["kind_label"],
            stock, r["components_text"], r["solvent_label"], r["molar_mass"],
            r["density"], r["hazard"], r["opacity"], r["color_hex"], None,
            ", ".join(r["elements"]),
        ])
    ws = _make_sheet(
        wb, "试剂", headers, rows,
        [16, 32, 24, 11, 9, 10, 60, 13, 12, 9, 15, 10, 12, 10, 24],
        wrap_cols={7}, number_cols={9: "0.0000", 10: "0.000", 6: "0.000", 12: "0.000"},
        tab_color="F59E0B",
    )
    for row_idx, r in enumerate(data["reagents"], start=2):
        fill = _rgba(r["color_hex"])
        if fill:
            ws.cell(row=row_idx, column=14).fill = fill


def _rules_sheet(wb: Workbook, data: dict) -> None:
    headers = [
        "ID", "名称", "反应家族", "执行路径", "kind 代码", "本征烈度",
        "方程式 / 说明", "条件", "Ksp", "速率", "原始备注",
    ]
    rows = []
    for r in data["rules"]:
        rows.append([
            r["id"], r["name"], r["family_label"], r["kind_label"], r["kind"],
            r["intensity_label"], r["equation"], r["condition_text"], r["ksp"],
            r["rate"], r["note"],
        ])
    _make_sheet(
        wb, "反应规则", headers, rows,
        [36, 30, 18, 18, 16, 12, 64, 34, 12, 9, 58],
        wrap_cols={7, 8, 11}, number_cols={9: "0.00E+00", 10: "0.000"},
        tab_color="DC2626",
    )


def _raw_rules_sheet(wb: Workbook, data: dict) -> None:
    order = data["meta"]["rule_field_order"]
    rows = []
    for r in data["rules"]:
        rows.append([r["fields"].get(key) for key in order])
    ws = _make_sheet(
        wb, "规则原始字段", order, rows,
        [34, 34, 18, 26, 18, 18, 16, 16, 18, 18, 18, 14, 14, 14, 16, 18, 18, 18, 22, 22, 16, 16, 18, 26, 26, 14, 14, 18, 14],
        wrap_cols={}, tab_color="7C3AED",
    )
    ws.row_dimensions[1].height = 40
    # Number formats on the matching raw columns.
    for col_idx, key in enumerate(order, start=1):
        fmt = NUMBER_FORMATS.get(key)
        if fmt:
            for row_idx in range(2, len(rows) + 2):
                ws.cell(row=row_idx, column=col_idx).number_format = fmt


def _systems_sheet(wb: Workbook, data: dict) -> None:
    headers = ["体系 ID", "成员（按 pKa 顺序）", "pKa"]
    rows = [[s["id"], s["members_text"], s["pka_text"]] for s in data["systems"]]
    _make_sheet(
        wb, "酸碱体系", headers, rows, [28, 60, 32], tab_color="C026D3",
    )


def _logic_sheet(wb: Workbook, data: dict) -> None:
    headers = ["状态", "范围", "对象", "规则 ID", "审查结论", "证据 / 适用边界", "代码来源"]
    rows = [[
        {"error": "错误", "review": "人工复核", "pass": "通过"}.get(item["severity"], item["severity"]),
        item["area"], item["subject"], item["rule_id"], item["finding"], item["evidence"], item["source"],
    ] for item in data["logic_checks"]]
    ws = _make_sheet(
        wb, "逻辑审查", headers, rows,
        [13, 18, 34, 34, 62, 72, 44],
        wrap_cols={3, 5, 6, 7}, tab_color="DC2626",
    )
    for row_idx, item in enumerate(data["logic_checks"], start=2):
        color = {"error": "FEE2E2", "review": "FEF3C7", "pass": "DCFCE7"}.get(item["severity"])
        if color:
            ws.cell(row=row_idx, column=1).fill = PatternFill("solid", fgColor=color)


def _notes_sheet(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("说明")
    ws.sheet_properties.tabColor = "64748B"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 110
    rows = [
        ("标题", "ChemLab v7.1 — 物种 / 试剂 / 反应规则审查"),
        ("生成时间", data["meta"]["generated"]),
        ("数据快照", (
            f"{data['meta']['counts']['species']} 物种 · {data['meta']['counts']['reagents']} 试剂 · "
            f"{data['meta']['counts']['rules']} 反应规则"
        )),
        ("数据来源", "chemcore/species.py、chemcore/catalog.py、chemcore/reactions.py、chemcore/elements.py"),
        ("物种工作表", "597 个 SPECIES；相态代码 aq/s/g/l；颜色 RGB 来自 Species.color；ε 为光谱参数；酸碱体系来自 SYSTEM_MEMBERSHIP。"),
        ("试剂工作表", "686 个 REAGENTS；溶液 Stock 为 stock_molarity；组成中：溶液按每 L stock、固/液按每 g、气体按每 mol 列出；空溶液组分主要来自溶剂。"),
        ("反应规则工作表", "338 条 RULES，方程式/说明与条件由规则字段生成；Ksp 与速率保留数值列，便于排序筛选。"),
        ("规则原始字段", "保留 ReactionRule 的全部原始字段，列名即字段名；可用于与 chemcore/reactions.py 逐项对照。"),
        ("逻辑审查", "自动检查显式方程的元素/电荷守恒、家族匹配、规则引用与条件字段；未显式表示酸碱/溶剂物种的规则列为人工复核。自动通过不代表完整化学验证。"),
        ("酸碱体系", "40 组 AcidBaseSystem，成员按 pKa 顺序列出。"),
        ("筛选", "在物种、试剂、反应规则、规则原始字段、酸碱体系工作表中，点击表头右侧筛选箭头；每个表格首行已冻结。"),
        ("HTML 版", "review/chemlab_v7.1_data_review.html 提供搜索、下拉筛选、颜色色块、字段展开与 CSV 导出。"),
        ("重新生成", "在 D:\\work\\chemlab_v7 下运行 python tools\\export_review.py；Excel 需要 openpyxl（也可使用打包的 Python 解释器）。"),
        ("数值说明", "Ksp 数值为文献近似值；v7.1 的新 Ksp 沉淀按 Ksp 顺序在反应层析出，详见 docs/chemistry_verification.md。"),
        ("注意", "本工作簿是当前数据的快照；修改 chemcore 数据后请重新生成。"),
    ]
    for row_idx, (label, value) in enumerate(rows, start=1):
        ws.cell(row=row_idx, column=1, value=label).font = BOLD_FONT
        ws.cell(row=row_idx, column=2, value=value).font = BODY_FONT
        ws.cell(row=row_idx, column=2).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[row_idx].height = 20 if len(str(value)) < 60 else 36


def write_workbook(data: dict, path: Path) -> None:
    wb = Workbook()
    # The overview charts reference the statistics sheet, so create that first.
    _stats_sheet(wb, data)
    _overview_sheet(wb, data)
    _species_sheet(wb, data)
    _reagent_sheet(wb, data)
    _rules_sheet(wb, data)
    _raw_rules_sheet(wb, data)
    _systems_sheet(wb, data)
    _logic_sheet(wb, data)
    _notes_sheet(wb, data)
    wb.move_sheet("统计", 5)
    wb.active = 0
    wb.properties.title = "ChemLab v7.1 数据审查"
    wb.properties.subject = "物种 / 试剂 / 反应规则数据快照"
    wb.properties.creator = "ChemLab export_review"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
