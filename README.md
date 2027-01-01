# ChemLab Studio — 按重构计划重写的 Python 桌面版

从原始的 `2d_chemistry_lab_simulator.tsx`（1428 行单文件 React）重新出发，按
`D:\desk-work\重构计划.txt` 的分层架构和五个里程碑逐步实现。**不是把 JSX 翻译成 Python**，
而是把"化学引擎 / 器皿模型 / 工作台编辑器 / 集中实验状态"拆成可以独立测试的模块。

![工作台](shots/01_bench.png)

---

## 1. 快速开始

### Windows 双击启动（不弹终端）

桌面上有一个 **ChemLab Studio** 快捷方式，指向 `pythonw.exe + chemlab_launcher.pyw`：

* 双击直接出主窗口，**不会出现控制台窗口**；关闭窗口即退出进程，也不留终端；
* 图标取自 `assets\icon_source.png`（原图 `化学实验APP图标设计.png`），
  `tools\make_icon.py` 会自动识别圆角方块、**裁掉框外的背景与右下角水印**，
  再生成 16–256 六档 ICO；主窗口与任务栏也用这个图标；
* 快捷方式由 `tools\make_shortcut.ps1` 生成，工程搬家后重跑一次即可；
  加 `-StartMenu` 还会在开始菜单放一份：

```powershell
powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
```

```powershell
:: 换图：替换 assets\icon_source.png 后重建图标并刷新快捷方式
python tools\make_icon.py
powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
```

* 启动失败时会弹出错误框，并把 traceback 写进 `%USERPROFILE%\.chemlab\launcher.log`。

### 命令行

```bat
cd D:\work\chemlab
python main.py                 :: 打开演示台面（有控制台）
python main.py --empty         :: 空白台面
python main.py --load lab.json :: 打开实验
python main.py --script examples\carbonate_demo.json   :: 无界面跑实验脚本
python main.py --script examples\carbonate_demo.yaml   :: YAML 脚本 + 课堂评分
python -m pytest tests -q      :: 75 个测试
```

依赖只有 **PySide6**（本机已装 6.12.1），核心 `chemcore/` 是纯标准库。

画布默认**不显示网格**（10 px 吸附仍然生效），需要时点 `Grid` 或按 Ctrl+G。

无显示器/CI 下渲染截图：

```bat
python main.py --offscreen --screenshot out.png
python tools\shots.py shots
```

---

## 2. 架构：与计划的分层一一对应

| 计划中的层 | 本项目的模块 | 说明 |
| --- | --- | --- |
| Application UI | `ui/main_window.py`、`ui/theme.py` | 三栏布局、工具栏、状态栏、仿真时钟 |
| Workbench | `ui/workbench.py`、`ui/items.py` | QGraphicsView 画布、网格、吸附、对齐、缩放/平移、小地图 |
| Apparatus | `chemcore/apparatus.py`、`chemcore/catalog.py` | 23 种器皿、显式**端口**、连接、几何锚点 |
| Chemistry engine | `chemcore/equilibrium.py`、`reactions.py`、`chemistry.py` | 电荷平衡、Ksp、反应注册表、物料守恒 |
| Simulation engine | `chemcore/simulation.py` | 传热、沸腾蒸发、流动、压力与泄压 |
| Central experiment state | `chemcore/experiment.py` | 单一事实来源、命令、撤销/重做、JSON 存档 |
| Instruments | `chemcore/instruments.py`、`chemcore/spectra.py` | UV-Vis / FT-IR / ¹H-NMR / EI-MS / XRD |
| Scripting | `chemcore/script.py`、`chemcore/yamlite.py`、`examples/*` | JSON/YAML 实验脚本、自检断言与课堂评分 |

依赖方向是单向的：`ui/ → chemcore/`，`chemcore/` 不 import 任何 Qt。所以化学逻辑
可以毫秒级跑几百个测试，也可以将来整体替换 UI 层（见第 9 节）。

```
chemlab/
├── main.py
├── chemcore/
│   ├── species.py        31 种物种、6 组酸碱体系、Ksp、亨利常数
│   ├── catalog.py        18 种试剂（配液配方）+ 23 种器皿 + 端口定义
│   ├── apparatus.py      端口锚点/连接/兼容性
│   ├── vessel.py         摩尔 + 体积 + 温度的实例状态
│   ├── equilibrium.py    电荷平衡 + 弱酸弱碱 + 沉淀
│   ├── reactions.py      反应注册表（数据驱动）
│   ├── chemistry.py      状态合成：pH、颜色、压力、气泡、备注
│   ├── simulation.py     热/流动/泄压的时间步进
│   ├── experiment.py     中央状态、命令、撤销、存档
│   ├── spectra.py        物种的光谱参数（UV/IR/NMR/MS/XRD）
│   ├── instruments.py    五台仪器模型 + CSV 导出
│   └── script.py         JSON 脚本运行器
├── ui/                   theme / glass / paint / items / workbench / panels / instruments / script_dialog / main_window
├── examples/             3 个可运行的实验脚本（JSON + YAML）
├── tools/shots.py        9 个确定性场景截图
└── tests/                75 个测试
```

---

## 3. 里程碑状态

| 里程碑 | 状态 | 交付内容 |
| --- | --- | --- |
| **M1 基础** | ✅ | dataclass 化的物种/试剂/器皿；中央状态；命令 + 快照撤销/重做；JSON 存档；三栏桌面 UI |
| **M2 工作台编辑器** | ✅ | 真实玻璃轮廓（透明壁、弧形底、液面、刻度）；显式端口与贝塞尔连线；网格吸附 + 中心对齐辅助线；滚轮缩放、中键平移、小地图；拖动即命令；资源库可折叠 |
| **M3 化学引擎** | ✅ | 电荷平衡 pH（弱酸/弱碱/二元酸/水解）；Ksp 沉淀与复溶；数据驱动反应注册表；摩尔守恒；极限试剂 |
| **M4 物理仿真** | ✅ | 热容 + 加热/散热；沸腾蒸发（质量与体积同时减少）；本生灯；液位差/泵驱动流动；顶空压力与塞子弹开 |
| **M5 高级实验室** | ✅ | 五台仪器的谱图模型、CSV/PNG 导出、JSON 实验脚本 + 自检断言 + 无界面运行 |
| **M5+ 打磨** | ✅ | 实验室环境（通风橱/水槽/试剂架）、倒液动画与液面晃动、3 台新器皿、截图回归 + CI、YAML 脚本与课堂评分 |

---

## 4. 化学引擎：为什么它比原版可信

### 4.1 状态量是摩尔

`Vessel.contents` 是 `{species_id: mol}`，体积独立记录。所有转移按比例搬运摩尔，
所以"质量守恒""体积守恒""倾倒比例"都能写成精确断言。

### 4.2 pH 来自电荷平衡，不是 `ΣH⁺/V`

```
[H⁺] + Σ z_阳·c = [OH⁻] + Σ z_阴·c
```

每个弱酸/碱体系按 Ka 在该 pH 下分配，二分 80 次求根。因此：

| 体系 | 原版 | 现在 |
| --- | --- | --- |
| 0.1 M NH₃ | 13.00 | **11.12** |
| 0.1 M H₂SO₄ | 0.70 | **0.96**（二级电离 Ka₂=0.012） |
| 0.1 M NaHCO₃ | 7.00 | **8.34**（两性） |
| 0.05 M CuSO₄ | 7.00 | **5.00**（Cu²⁺ 水解） |
| CuSO₄ + 少量 NaOH | 7.00 | **5.06** 并生成 Cu(OH)₂↓ |

### 4.3 沉淀是平衡的一部分

* AgCl：解析解 `(A−x)(C−x)=Ksp·V²`，一次求解；
* Cu(OH)₂ / Fe(OH)₃：把 `[M]=Ksp_apparent/[OH]ⁿ` 直接放进电荷平衡的残差里，
  加酸自动复溶、加碱自动析出，不会震荡；
* 表观 Ksp 是**条件常数**（界面"Model notes"标注），用来补偿未建模的水解聚合，
  保证 0.5 M CuSO₄ / FeCl₃ 原液保持澄清，加碱才沉淀。

### 4.4 反应注册表（数据驱动）

```python
ReactionRule("zinc_hcl", solid="zn(s)", ion="zn2+", gas="h2(g)", h_per_mol=2, max_ph=4.5)
ReactionRule("calcite_hcl", solid="caco3(s)", ion="ca2+", also="h2co3", h_per_mol=2, max_ph=5.8)
ReactionRule("zinc_cementation", solid="zn(s)", ion="zn2+", partner_ion="cu2+", product_solid="cu(s)")
ReactionRule("co2_degas", also="h2co3", gas="co2(g)")
```

* 反应进度受**固体存量、可用酸当量、表面积**三重限制；
* 研磨把表面积系数从 1.0 提到 2.5，反应真的更快；
* Cu + HCl 不放氢；Zn + CuSO₄ 置换出铜；
* CO₂ 只在超过亨利定律饱和时离开液相，所以气泡会越冒越慢，最后停在 ~0.034 M。

### 4.5 界面上的"近似"声明

检查器显示 `Model notes: ideal solution ... Ksp and Kw evaluated at 25 C`，
满足计划里"label approximate calculations"的要求。

---

## 5. 仪器模型、导出与实验脚本

### 5.1 五台仪器（`chemcore/instruments.py`）

| 仪器 | 模型 | 关键实现 |
| --- | --- | --- |
| UV-Vis | Beer-Lambert 加和 | 每个物种的 (λmax, σ, ε) 高斯带；**1 cm 光程**；自动量程 |
| FT-IR | 透射率 `10^(-A)` | 官能团吸收带（O-H、CO₃²⁻、SO₄²⁻、NO₃⁻、C-H…）；浓度饱和加权 |
| ¹H-NMR | 洛伦兹线型 | 化学位移表；峰面积 ∝ 质子数；**水峰抑制**（否则 55 M 水淹没一切） |
| EI-MS | 棒状图 | 标称质量碎片表；饱和权重让痕量溶质可见 |
| XRD | 粉末衍射 | 只有晶体会衍射；AgCl/CaCO₃/Cu(OH)₂/Fe(OH)₃/金属各有 2θ 峰 |

![UV-Vis](shots/07_uvvis.png)
![NMR](shots/08_nmr.png)

界面上每张谱图都带一行 caption 说明假设（光程、水峰抑制、定性而非定量等）。
可直接导出 **CSV（原始数据）** 或 **PNG（图）**。

### 5.2 实验脚本（JSON / YAML + 评分）

```json
{"name": "Carbonate + acid", "steps": [
  {"action": "spawn", "apparatus": "erlenmeyer_250", "x": 420, "y": 320},
  {"action": "add", "reagent": "hcl", "amount": 10, "molarity": 1.0},
  {"action": "add", "reagent": "caco3", "amount": 1.0},
  {"action": "wait", "seconds": 6},
  {"action": "expect", "ph_between": [3, 8], "gas_above": 0.002, "points": 5}
]}
```

同样的脚本可以写成 YAML（`examples/carbonate_demo.yaml`）：

```yaml
name: Carbonate + acid (graded)
steps:
  - action: add
    reagent: hcl
    amount: 10
    molarity: 1.0
  - action: expect
    gas_above: 0.002
    points: 5
```

* 支持 `spawn / select / add / transfer / seal / unseal / set_temp / wait / expect / note`；
  断言覆盖 pH、气体、固体、体积、温度、压力、沉淀物种和离子浓度；
* **课堂评分**：`expect` 步骤可写 `points`，报告输出 `score 25/25 (100%)`，未通过的断言不得分；
* YAML 由内置的 `chemcore/yamlite.py` 解析（映射、序列、标量、行内列表/映射、注释），
  不引入 PyYAML；tab 缩进、多行标量等超集语法会给出明确报错；
* 命令：`python main.py --script examples\carbonate_demo.yaml`（无界面，退出码即结果）；
* 界面：工具栏 `Script`（Ctrl+E），运行后逐条显示 PASS/FAIL 与得分；
* 三个示例：`carbonate_demo.json`、`carbonate_demo.yaml`、`precipitation_demo.json`。

![脚本报告](shots/09_script.png)

---

## 6. 试剂与器皿目录

与原始 TSX 完全对齐：**18 种试剂、19 种器皿**全部在列（名称按原文件还原，包括
`Multi-Neck Flask (1–10)`、`Analytical Balance (0.00g)`、`Glass Thermometer (°C)`），
另外保留重构过程中新增的 4 件器皿。

| 类别 | 内容 |
| --- | --- |
| 试剂 | 2 溶剂（水、乙醇）· 3 酸（HCl、H₂SO₄、HNO₃）· 2 碱（NaOH、NH₃）· 4 盐溶液（CuSO₄、KMnO₄、AgNO₃、FeCl₃）· 1 指示剂（酚酞）· 3 金属（Zn、Cu、Fe）· 3 固体盐（NaHCO₃、CaCO₃、MnO₂） |
| 器皿（原有 19） | 烧杯、锥形瓶、多颈瓶、容量瓶、量筒、滴定管、移液管、试管、保温瓶、冷凝管、本生灯、玻璃塞、橡胶塞、导气管、蠕动泵、天平、温度计、压力表、研钵 |
| 器皿（新增 4） | 分液漏斗、蒸馏头、pH 计、功能性晾板 |

左侧栏也恢复了原版的操作方式：试剂的**分类按钮**（All/Acid/Base/Salt/Metal/Solvent/Indicator）、
器皿的**批量放置**（1×/2×/5×/10×）和**多颈瓶颈数滑块**（1–10）。

---

## 6. 与计划建议的逐条对照

| 计划建议 | 实现情况 |
| --- | --- |
| 化学/器皿/UI 分离 | ✅ 三层单向依赖，`chemcore` 零 Qt 依赖 |
| dataclasses | ✅ `Species`、`Reagent`、`ApparatusDef`、`Vessel`、`Command` |
| 反应注册表而非硬编码条件 | ✅ `reactions.RULES`，新增反应只需加一条数据 |
| 事件式更新而非全量重绘 | ✅ `Experiment.subscribe`，Qt 定时器只刷新变化的器皿 |
| JSON 实验文件 | ✅ `Experiment.save/load`，含器皿、连接、设置、命令历史 |
| 质量/体积/化学计量单元测试 | ✅ 75 个测试 |
| 显式源/目标转移 | ✅ `Experiment.transfer(source, target, mL)` |
| 显式端口/连接 | ✅ 23 种器皿、30+ 端口，liquid/gas/thermal 分类，只能同类相连 |
| 加热/冷却模型 | ✅ 热容、加热功率、散热、Dewar 绝热 |
| 流动仿真 | ✅ 液位差连通器 + 蠕动泵 |
| 实验历史（撤销/重做/回放） | ✅ 快照撤销 80 步 + 命令历史 + 事件日志 |
| 设备库 | ✅ 数据驱动；资源库可折叠（Ctrl+L） |
| 仪器模型 | ✅ UV-Vis / FT-IR / ¹H-NMR / EI-MS / XRD |
| 数据可视化与导出 | ✅ 谱图控件、CSV、PNG |
| 实验脚本 | ✅ JSON/YAML 脚本 + 断言 + 课堂评分 + 无界面运行 |
| 浅色实验室界面 | ✅ 白色面板、浅灰台面、蓝色强调 |
| 玻璃器皿真实轮廓 | ✅ QPainterPath：弧形底、锥形瓶、圆底瓶、液面、刻度 |
| 缩放/平移/吸附/小地图 | ✅ 35%–300%、中键平移、10 px 吸附 + 中心对齐、网格默认隐藏（Grid 开关） |

---

## 8. 与 TSX 原版的关键行为差异

| 原版 | 现在 |
| --- | --- |
| 倒液自动选"水平距离最近"的器皿 | 先选源器皿再显式转移 |
| 倒液不检查目标容量/密封 | 容量、密封、端口都检查 |
| 同种酸二次加入覆盖浓度 | 摩尔相加，浓度由平衡重新分配 |
| 空器皿也能被加热到 100 °C | 无液体不加热 |
| 泵只是动画 | 泵按 4 mL/s 输液 |
| 密封只涨 28.5 kPa | 理想气体 + 顶空 + 安托万水蒸气压，>180 kPa 塞子弹开 |
| 7 台仪器是正弦曲线装饰 | 5 台真实谱峰模型 + 数据导出 |

---

## 9. 测试

```
75 passed
```

| 文件 | 覆盖 |
| --- | --- |
| `test_equilibrium.py` | pH 对照教科书值、电荷平衡残差、Ksp、沉淀/复溶、离子强度 |
| `test_reactions.py` | 金属/碳酸盐/置换/脱气、极限试剂、研磨加速、规则数据完整性 |
| `test_experiment.py` | 质量/体积守恒、转移比例、容量、蒸发、撤销、存档往返、塞子弹开、端口兼容 |
| `test_instruments.py` | 五台仪器的峰位、浓度标定、水峰抑制、CSV 导出 |
| `test_script.py` | JSON/YAML 示例脚本、失败断言报告、未知动作、选择与转移、评分 |
| `test_yamlite.py` | YAML 子集解析：嵌套映射/序列、行内列表与映射、标量类型、tab 报错 |
| `test_ui.py` | 无头 Qt：窗口构建、grab 出 PNG、加试剂刷新、增删同步、连线、仿真 tick、仪器/脚本对话框、环境开关、倒液特效、新器皿 |

另有截图回归工具（不属于单元测试）：

```bat
python tools\regression.py --update    :: 生成 shots\baseline\*.png
python tools\regression.py             :: 与基线比较，差异超阈值时退出码 1
```

CI 配置在 `.github/workflows/ci.yml`：装依赖 → 75 个测试 → 无头渲染 → 截图回归 → 三个脚本。

---

## 10. 已知限制

1. 活度系数未建模（理想溶液），1 M NaOH 显示 14.0 而不是 ~13.8；
2. Kw/Ksp 固定 25 °C；
3. Cu(OH)₂ / Fe(OH)₃ 用**条件 Ksp** 补偿水解聚合；
4. 碳酸盐固体的酸解用速率模型而非表面络合机理；
5. 气体只考虑 CO₂/H₂，没有 CO₂ 再溶解；
6. 未建模氧化性酸（Cu + HNO₃ → NOx）、络合（NH₃-Cu）、有机反应；
7. 仪器是教学模型：IR 定性、MS 饱和加权、NMR 水峰抑制；
8. 倒液动画是视觉补偿（模型里的转移是瞬时的），液滴不参与物料衡算。

---

## 11. 关于 Tkinter 与 PySide6 的偏差（重要）

计划写的是 **"Tkinter 起步，最终迁移到 PySide6 + QGraphicsView"**。我直接从 PySide6 开始：

1. M2 要求"透明玻璃壁、弧形液面、连接件、缩放"——Tk Canvas 没有 alpha 合成和抗锯齿，
   这些要求无法实现，最终一定要迁移；
2. 本机已安装 PySide6 6.12.1，没有额外成本；
3. `chemcore/` 完全不依赖 Qt，若你坚持 Tkinter，只需替换 `ui/`（约 1600 行），
   核心与 75 个测试可以原样保留。

如果你希望我按 Tkinter 重做一版视图层，告诉我即可。

---

## 12. 可选打磨（已完成）

上一版列出的 5 项选做优化都已完成：

| 项目 | 实现 |
| --- | --- |
| 实验室环境可视化 | 参照三张真实实验室照片，用**平涂 2D** 重画：蓝框玻璃门器皿柜、黑色环氧台面 + 白色柜体、鹅颈水龙头、红/黑气阀、两层玻璃试剂架（带 HCl/NaOH/HNO₃/H₂O 标签）、N₂ 钢瓶、带黑框与 sash 的通风橱、吊灯、警示牌，以及**吊柜下方的暖色操作灯带**；工具栏 `Lab`（Ctrl+Shift+L）开关，`Fit` 一键看整个实验室 |
| 倒液动画与液滴 | `ui/effects.py` 的 `StreamEffect`：二次贝塞尔液流 + 沿曲线运动的液滴，转移/加料时由实验事件触发；液面在搅动后按正弦衰减晃动（`Vessel.agitation`） |
| 更多器皿 | 分液漏斗（梨形+旋塞+滴嘴）、蒸馏头（带侧臂与温度计接口）、pH 计（探针联动、实时 pH 显示）、**功能性晾板**（4 个位置，器皿拖到上面会自动对齐到空位并立在搁板上），器皿总数 19 → 23 |
| 截图回归进 CI | `tools/regression.py`：4 个固定场景、numpy 加速逐字节比较、`--update` 生成基线；`.github/workflows/ci.yml` 串起测试、无头渲染、回归与脚本 |
| YAML 脚本 + 课堂评分 | `chemcore/yamlite.py`（内置 YAML 子集解析，无 PyYAML 依赖）、`points` 评分、`examples/carbonate_demo.yaml`、报告输出 `score 25/25 (100%)` |

![新器皿](shots/10_new_apparatus.png)
![实验室全景](shots/11_lab_overview.png)
![功能性晾板](shots/12_drying_rack.png)

### 剩下的可选方向

1. 更多仪器细节：FT-IR 的 ATR 模式、MS 同位素包络；
2. 实验脚本的变量与循环（当前是线性步骤）；
3. 器皿的模块化连接件（磨口/夹子）与自动布局；
4. 把基线截图按 DPI 分档，避免高 DPI 机器上的误报。
