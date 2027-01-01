# ChemLab v7 — 全稳定元素、单质与反应库

在 v6（`chem-lab-by-GPT-v6`，74 种器皿，已冻结为 git tag `v6-milestone`）之上继续开发：
新增 **81 种元素（80 种稳定元素 + Bi-209 长寿命核素）、251 个观测稳定核素、686 种试剂、
597 个物种和 338 条反应规则**。仍然按 `D:\desk-work\重构计划.txt` 的分层架构，
**不是把 JSX 翻译成 Python**，而是把"化学引擎 / 元素数据 / 器皿模型 / 工作台编辑器 / 集中实验状态"
拆成可以独立测试的模块。

本目录是 v7 开发线（`D:\work\chemlab_v7`）。v6 已冻结在 `D:\work\chemlab_v6`（git tag
`v6-milestone`），早期版本仍保留在 `D:\work\chemlab`。

![工作台](shots/01_bench.png)

---

## 1. 快速开始

### Windows 双击启动（不弹终端）

桌面上有一个 **ChemLab v7 Studio** 快捷方式，指向 `pythonw.exe + chemlab_launcher.pyw`：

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

* 启动失败时会弹出错误框，并把 traceback 写进 `%USERPROFILE%\.chemlab_v7\launcher.log`。

### 命令行

```bat
cd D:\work\chemlab_v7
python main.py                 :: 打开演示台面（有控制台）
python main.py --empty         :: 空白台面
python main.py --load lab.json :: 打开实验
python main.py --script examples\carbonate_demo.json   :: 无界面跑实验脚本
python main.py --script examples\carbonate_demo.yaml   :: YAML 脚本 + 课堂评分
python -m pytest tests -q      :: 131 个测试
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
| Apparatus | `chemcore/apparatus.py`、`chemcore/catalog.py` | 74 种器皿、显式**端口**、连接、几何锚点 |
| Element data | `chemcore/elements.py`、`chemcore/formula.py` | 81 种元素、251 个稳定核素、NIST 天然同位素组成、摩尔质量 |
| Chemistry data | `chemcore/inorganic.py` | 生成的无机离子/分子/固体/气体、酸碱体系、Ksp、686 种试剂 |
| Chemistry engine | `chemcore/equilibrium.py`、`reactions.py`、`chemistry.py` | 电荷平衡、Ksp、反应引擎、物料守恒 |
| Reaction classes | `chemcore/intensity.py`、`reaction_model.py`、`reaction_classes.py` | 19 个反应家族、物质类别、类级配对判定、烈度标签 |
| Phenomenon layer | `chemcore/phenomena.py` | 从平衡结果和反应报告生成可见现象（颜色、气泡、蒸汽、沉淀、扰动） |
| Presentation | `ui/paint.py`、`ui/items.py`、`ui/workbench.py` | 只绘制 `state.phenomena`；不读取反应规则、不自行决定烈度 |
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
│   ├── elements.py       81 种元素、251 个稳定核素、NIST 天然同位素组成
│   ├── formula.py        化学式解析与摩尔质量
│   ├── species.py        597 种物种、40 组酸碱/水解体系、Ksp、亨利常数
│   ├── inorganic.py      生成的无机物种/酸碱体系/Ksp/试剂（勿手改）
│   ├── catalog.py        686 种试剂（配液配方）+ 74 种器皿 + 端口定义
│   ├── apparatus.py      端口锚点/连接/兼容性
│   ├── vessel.py         摩尔 + 体积 + 温度的实例状态
│   ├── equilibrium.py    电荷平衡 + 弱酸弱碱 + AgX/金属氢氧化物 Ksp
│   ├── intensity.py      反应烈度标签（mild / moderate / vigorous / violent）
│   ├── reaction_model.py ReactionRule / ReactionEvent / ReactionReport
│   ├── reaction_classes.py 19 个反应家族 + 物质类别/类级配对判定
│   ├── phenomena.py      现象层：颜色、气泡、蒸汽、沉淀、表面扰动
│   ├── reactions.py      338 条规则的编译缓存与执行引擎
│   ├── chemistry.py      测量状态合成 + 调用现象层
│   ├── simulation.py     热/流动/泄压的时间步进
│   ├── experiment.py     中央状态、命令、撤销、存档
│   ├── spectra.py        物种的光谱参数（UV/IR/NMR/MS/XRD）
│   ├── instruments.py    五台仪器模型 + CSV 导出
│   └── script.py         JSON 脚本运行器
├── ui/                   theme / glass / paint / items / workbench / panels / instruments / elements_dialog / script_dialog / main_window
├── examples/             3 个可运行的实验脚本（JSON + YAML）
├── tools/shots.py        15 个确定性场景截图
└── tests/                131 个测试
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
| **M6 v6 目录** | 🔒 已冻结 | 74 种器皿、13 个器皿类别；v6 源码完整迁移；git tag `v6-milestone` |
| **M7 全元素与反应库** | ✅ | 81 种元素（80 稳定 + Bi）、251 个稳定核素、684 种试剂、592 个物种、262 条反应规则、元素/同位素表对话框 |
| **M7.1 反应逻辑补充** | ✅ | 686 种试剂、597 个物种、338 条反应规则（19 个反应家族、4 档烈度）、131 个测试；41 条 Ksp 沉淀、氧化性酸/钝化、燃烧、卤素置换、络合；反应/现象/前端三层分离 |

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

### 4.3 沉淀与 Ksp

* **Ag(I) 1:1 盐**：AgCl / AgBr / AgI / AgSCN 一起按 Ksp 与 Ag⁺、卤离子物料平衡联立求解
  （多个银盐共存时用活性集迭代），不是单盐公式；
* **金属氢氧化物**：Mg/Ba/Cu/Fe(II)/Fe(III)/Al/Cr/Mn/Co/Ni/Zn/Cd/Sn/Pb 等 14 个体系，
  把 `[M]=Ksp_apparent/[OH]ⁿ` 放进电荷平衡的残差里；每个金属有 `Mⁿ⁺/MOH⁽ⁿ⁻¹⁾⁺` 水解体系，
  加酸自动复溶、加碱自动析出，不会震荡；
* 表观 Ksp 是**条件常数**（界面"Model notes"标注），用来补偿未建模的水解聚合，
  保证常见盐原液保持澄清，加碱才沉淀；
* **其他 Ksp 固体（v7.1）**：BaSO₄、PbI₂、CaC₂O₄、Ag₂CrO₄、碳酸盐、磷酸盐、氟化物、卤化铅/亚汞等
  41 种盐在反应层按 Ksp 自动析出，然后重新求解平衡；草酸盐、磷酸盐、氟化物还带酸溶解规则；
* 新沉淀在反应层里按 Ksp 从小到大逐条处理，多固体共享同一离子时是**近似**解（见第 10 节）。

### 4.4 反应注册表（数据驱动）

```python
ReactionRule("zinc_hcl", solid="zn(s)", ion="zn2+", gas="h2(g)", h_per_mol=2, max_ph=4.5)
ReactionRule("calcite_hcl", solid="caco3(s)", ion="ca2+", also="h2co3", h_per_mol=2, max_ph=5.8)
ReactionRule("zinc_cementation", solid="zn(s)", ion="zn2+", partner_ion="cu2+", product_solid="cu(s)")
ReactionRule("co2_degas", also="h2co3", gas="co2(g)")
```

v7.1 把它扩展到 338 条规则（在 v7 的 263 条基础上新增 75 条）：41 条 Ksp 沉淀、10 条燃烧、
4 条 Cu/Ag 与稀/浓硝酸、3 条卤素置换、6 条络合、11 条草酸/磷酸/氟化物酸解；
另有 Al/Fe/Cr/Ni 在浓硝酸中的钝化判断。反应层支持：金属+酸/水、置换、Fe(III) 氧化、
氧化物/氢氧化物/碳酸盐/硫化物/亚硫酸盐+酸、两性 Al/Zn/Si 碱溶、CO₂/SO₂ 脱气、Ksp 析出、
燃烧、卤素置换和络合。

* 反应进度受**固体存量、可用酸当量、表面积**三重限制；
* 研磨把表面积系数从 1.0 提到 2.5，反应真的更快；
* Cu + HCl 不放氢；Zn + CuSO₄ 置换出铜；
* CO₂ 只在超过亨利定律饱和时离开液相，所以气泡会越冒越慢，最后停在 ~0.034 M。

### 4.5 反应分类、条件与烈度的适用范围

`family` 表示化学转化家族（如酸解、沉淀、络合）；`execution_mode` 表示引擎采用的计算路径。家族匹配只说明模型登记了候选反应，不代表任意浓度、温度或混合条件下都会发生。过氧化氢不参与通用金属-酸家族匹配，因为它与金属的相关反应属于氧化还原。

规则中的本征烈度是该反应的先验值。事件烈度还根据模拟得到的反应进度速率和温度计算，并驱动气泡与液面现象。它是可视化等级，不代表反应焓、爆炸性或实验安全性。每个模拟步内的酸、碱当量由所有反应共享。

燃烧产物、硝酸反应产物、钝化门槛和速率均采用规则中编码的教学简化条件，不能覆盖不同压力、浓度、表面积、杂质或传热条件。当前模型也不推断未登记的竞争反应和中间体。

### 4.6 界面上的"近似"声明

检查器显示 `Model notes: ideal solution ... Ksp and Kw evaluated at 25 C; AgX/hydroxide Ksp is solved; other Ksp solids precipitate via the reaction layer`，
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

## 6. 试剂、元素与器皿目录

### 6.1 元素与试剂（v7/v7.1）

| 项目 | 数据 |
| --- | --- |
| 元素 | **81 种**：80 种有稳定同位素的元素（Z=1–82 除去 Tc、Pm）+ Bi（Bi-209，t½≈2.01×10¹⁹ a，作为原始长寿命核素单列，标为不稳定） |
| 稳定核素 | **251 个**（Wikipedia/NUBASE 观测稳定核素表）；NIST 天然同位素组成 283 条 |
| 试剂 | **686 种**（18 种原始试剂 + 668 种无机扩展；每元素都有单质，77 种元素有 ≥3 种相关试剂） |
| 物种 | 597 个（含 40 组酸碱/水解体系、14 个金属氢氧化物 Ksp、4 个 Ag(I) 1:1 盐 Ksp） |
| 反应规则 | 338 条（金属/酸/水、置换、Fe(III) 氧化、氧化物/氢氧化物/碳酸盐/硫化物/亚硫酸盐+酸、两性碱溶、CO₂/SO₂ 脱气；v7.1 加 Ksp 沉淀、氧化性酸/钝化、燃烧、卤素置换、络合） |

* **单质**：金属（Fe/Cu/Zn 沿用原 id，其他用元素符号）、非金属（H₂/N₂/O₂/F₂/Cl₂/Br₂/I₂/S₈/P₄/C/Si/B/Se/Te/As/Sb…）、
  稀有气体（He/Ne/Ar/Kr/Xe）、液溴与汞；
* **常用化合物**：每个金属按常见氧化态生成氧化物、氯化物、硝酸盐、硫酸盐、碳酸盐、氢氧化物、硫化物，
  再补充溴/碘/氟/磷酸盐/铬酸盐/高锰酸盐/配合物等特殊试剂；非金属补充氧化物、含氧酸、氢化物和卤化物；
* **投料方式**：溶液按 mL（可调浓度），固体/液体元素按 g，气体按 mL（25 °C、1 atm，摩尔体积 24.465 L/mol）；
* **v7.1 特殊试剂**：14 M 浓硝酸（`hno3_conc`）和 0.1 M 溴水（`br2_water`）；选中溶液试剂时，
  浓度输入框会自动切到该试剂的 stock 浓度（仍可手动修改）；
* **浏览**：试剂页有 12 个类别按钮 + 元素下拉过滤 + 搜索；工具栏 `Elements`（Ctrl+Shift+E）打开
  元素与同位素表（80 稳定元素 + Bi、稳定核素质量数、NIST 天然丰度），可一键把该元素相关试剂筛到左侧；
* 数据来源与反应校验见 [docs/chemistry_verification.md](docs/chemistry_verification.md)。

### 6.2 器皿（74 种）

与 v6 源文件对齐：**74 种器皿**，名称、容量、尺寸、类别均按源文件录入。
器皿覆盖 13 个类别：glassware / volumetric / thermal / sealing / transfer / measuring /
prep / filtration / separation / storage / supports / tools / gas_handling。

| 类别 | 代表器皿 |
| --- | --- |
| 玻璃器皿 | 烧杯、锥形瓶、多颈瓶、多颈二口瓶、佛罗伦萨瓶、梨形瓶、试管、沸腾管、培养皿、表面皿、结晶皿、钟罩、安瓿 |
| 容量/计量 | 容量瓶、量筒、滴定管、刻度/容量/巴斯德移液管、称量瓶、比色皿、量气管、内氏比色管、比重瓶、比重计 |
| 热学/蒸馏 | 保温瓶、Liebig/Allihn/Graham 冷凝管、蒸馏头、真空接管、温度计接管、Dean-Stark 分水器、蒸馏瓶、坩埚 |
| 过滤/分离 | 过滤漏斗、布氏漏斗、抽滤瓶、分液漏斗、恒压滴液漏斗、层析柱、索氏提取器、色谱展开缸 |
| 储存/气体 | 试剂瓶、滴瓶、干燥器、洗气瓶、气体鼓泡器、气体注射器、发酵锁、玻璃抽滤瓶、基普发生器 |
| 支架/工具 | 铁架台、三爪夹、铁圈+石棉网、玻璃搅拌棒、数字探头、显微镜载玻片 |

左侧栏把 74 项按类别过滤 + 搜索，双击放置；批量放置（1×/2×/5×/10×）与多颈瓶
颈数滑块（1–10）沿用原版。新增的器皿用形状族（瓶/皿/漏斗/罐/管/冷凝器/注射器/支架）
参数化绘制，既能区分轮廓又不依赖 74 段手写路径。

---

## 7. 与计划建议的逐条对照

| 计划建议 | 实现情况 |
| --- | --- |
| 化学/器皿/UI 分离 | ✅ 三层单向依赖，`chemcore` 零 Qt 依赖 |
| dataclasses | ✅ `Species`、`Reagent`、`ApparatusDef`、`Vessel`、`Command` |
| 反应注册表而非硬编码条件 | ✅ `REACTION_FAMILIES` 类级入口 + `RULES` 编译缓存；`families_for_pair` 按类判定 |
| 事件式更新而非全量重绘 | ✅ `Experiment.subscribe`，Qt 定时器只刷新变化的器皿 |
| JSON 实验文件 | ✅ `Experiment.save/load`，含器皿、连接、设置、命令历史 |
| 质量/体积/化学计量单元测试 | ✅ 131 个测试 |
| 显式源/目标转移 | ✅ `Experiment.transfer(source, target, mL)` |
| 显式端口/连接 | ✅ 74 种器皿、60+ 端口，liquid/gas/thermal 分类，只能同类相连 |
| 元素/同位素数据 | ✅ 81 种元素、251 个稳定核素、NIST 天然同位素组成、元素表对话框 |
| 反应逻辑覆盖 | ✅ 338 条规则：金属/酸/水、置换、Fe(III)、氧化物/氢氧化物/碳酸盐/硫化物/亚硫酸盐、两性、脱气；v7.1 加 Ksp 沉淀、氧化性酸、钝化、燃烧、卤素置换、络合 |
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
| 空器皿也能被加热到 100 °C | 空器皿不加热；有固体/气体的干器皿可被加热到 700 °C 以支持燃烧，液体仍封顶 100/135 °C |
| 泵只是动画 | 泵按 4 mL/s 输液 |
| 密封只涨 28.5 kPa | 理想气体 + 顶空 + 安托万水蒸气压，>180 kPa 塞子弹开 |
| 7 台仪器是正弦曲线装饰 | 5 台真实谱峰模型 + 数据导出 |

---

## 9. 测试

```
131 passed
```

| 文件 | 覆盖 |
| --- | --- |
| `test_elements.py` | 81 种元素/251 个稳定核素、NIST 天然丰度、摩尔质量、686 种试剂覆盖与唯一性 |
| `test_equilibrium.py` | pH 对照教科书值、电荷平衡残差、Ksp（AgX/金属氢氧化物）、沉淀/复溶、离子强度 |
| `test_reactions.py` | 原始金属/碳酸盐/置换/脱气、极限试剂、研磨加速、规则数据完整性 |
| `test_inorganic_reactions.py` | Mg+HCl、Na+H₂O、Al+NaOH、CuO/BaCO₃/FeS+酸、Mg+FeSO₄、Cu+FeCl₃、AgBr、两性 Al(OH)₃ |
| `test_extended_reactions.py` | BaSO₄/PbI₂/CaC₂O₄/Ag₂CrO₄ 沉淀、草酸/磷酸钙酸溶、Cu/Ag 的稀/浓 HNO₃、Fe 钝化、C 燃烧、卤素置换、FeSCN²⁺/Cu(NH₃)₄²⁺/Ag(NH₃)₂⁺ 络合 |
| `test_reaction_architecture.py` | 19 个反应家族/烈度分组、类级配对 `families_for_pair`、烈度驱动气泡与表面扰动、现象层边界 |
| `test_experiment.py` | 质量/体积守恒、转移比例、容量、蒸发、撤销、存档往返、塞子弹开、端口兼容 |
| `test_instruments.py` | 五台仪器的峰位、浓度标定、水峰抑制、CSV 导出 |
| `test_script.py` | JSON/YAML 示例脚本、失败断言报告、未知动作、选择与转移、评分 |
| `test_yamlite.py` | YAML 子集解析：嵌套映射/序列、行内列表与映射、标量类型、tab 报错 |
| `test_ui.py` | 无头 Qt：窗口构建、grab 出 PNG、加试剂刷新、增删同步、化学连线、仿真 tick、仪器/脚本/元素对话框、环境开关、倒液特效、新器皿、类别与元素过滤、选择溶液自动 stock 浓度 |

另有截图回归工具（不属于单元测试）：

```bat
python tools\regression.py --update    :: 生成 shots\baseline\*.png
python tools\regression.py             :: 与基线比较，差异超阈值时退出码 1
```

CI 配置在 `.github/workflows/ci.yml`：装依赖 → 131 个测试 → 无头渲染 → 截图回归 → 三个脚本。

---

## 10. 已知限制

1. 活度系数未建模（理想溶液），1 M NaOH 显示 14.0 而不是 ~13.8；
2. Kw/Ksp 固定 25 °C；Ksp 用文献近似值，不同表格因条件常数/温度/离子强度会相差数倍；
3. 41 种新增 Ksp 固体在**反应层**析出，而不是放进电荷平衡残差；多固体共享同一离子时按 Ksp 从小到大贪心处理，结果只是近似；平衡里精确联立求解的仍是 Ag(I) 1:1 盐与金属氢氧化物；
4. 金属氢氧化物用**条件 Ksp** 补偿水解聚合；草酸盐/磷酸盐/氟化物的酸溶解已建模，硫酸盐/铬酸盐/卤化物/亚汞盐的沉淀按“不溶”处理（AgCl/AgBr 可被氨水溶解）；
5. 氧化性酸只建模 Cu/Ag 与稀（<4 M NO₃⁻，主要放 NO）或浓（≥4 M，主要放 NO₂）硝酸；Al/Fe/Cr/Ni 在浓硝酸（≥10 M NO₃⁻、pH<1）中钝化是启发式判断；热浓硫酸、高氯酸、王水等未建模；
6. 燃烧只建模 C/S/P/Mg/Al/Fe/Cu/Zn/H₂/CH₄ 在 O₂ 中且高于阈值温度的情况；其他燃烧和大多数有机反应（酯化、发酵、聚合等）未建模；
7. 卤素置换只建模 Cl₂/Br₂ 与 Br⁻/I⁻；F₂、卤素与有机物、Cl₂ 水解未建模；
8. 络合只建模 Ag(NH₃)₂⁺、Cu(NH₃)₄²⁺、FeSCN²⁺、AgCl/AgBr 溶于氨水、Cu(OH)₂ 溶于氨水；它们是反应层的不可逆产物，没有一般配体平衡（EDTA、硫代硫酸根等）；
9. 气体只按顶空摩尔数计压；CO₂/SO₂ 在超过亨利饱和时脱气，其他气体不溶解、不再溶解；
10. 686 种试剂中的“常见化合物”是系统规则整理的通用目录，不是标准物质清单；溶液按 stock 浓度配液；
11. 仪器是教学模型：IR 定性、MS 饱和加权、NMR 水峰抑制；
12. 倒液动画是视觉补偿（模型里的转移是瞬时的），液滴不参与物料衡算；
13. `RULES` 仍保留 338 条编译后的物种级实例，用于执行速度与旧脚本/测试兼容；类级入口是 `REACTION_FAMILIES`，类级判定 API 是 `families_for_pair`，属性表（Ksp、燃烧、络合等）是物质数据而不是逐条规则；
14. 烈度是定性的 4 档标签（mild/moderate/vigorous/violent），只缩放现象强度；是否冒泡仍由气体速率、沸腾仍由温度决定，表面扰动是视觉提示而非流体动力学；
15. `families_for_pair` 接受物种 ID；酸以 `h+` 表示，氧化性酸需要 H⁺ + NO₃⁻ 的酸性介质，平衡层的中和反应也不属于动能规则家族。

## 11. 关于 Tkinter 与 PySide6 的偏差（重要）

计划写的是 **"Tkinter 起步，最终迁移到 PySide6 + QGraphicsView"**。我直接从 PySide6 开始：

1. M2 要求"透明玻璃壁、弧形液面、连接件、缩放"——Tk Canvas 没有 alpha 合成和抗锯齿，
   这些要求无法实现，最终一定要迁移；
2. 本机已安装 PySide6 6.12.1，没有额外成本；
3. `chemcore/` 完全不依赖 Qt，若你坚持 Tkinter，只需替换 `ui/`（约 1600 行），
   核心与 131 个测试可以原样保留。

如果你希望我按 Tkinter 重做一版视图层，告诉我即可。

---

## 12. 可选打磨（已完成）

上一版列出的 5 项选做优化都已完成：

| 项目 | 实现 |
| --- | --- |
| 实验室环境可视化 | 参照三张真实实验室照片，用**平涂 2D** 重画：蓝框玻璃门器皿柜、黑色环氧台面 + 白色柜体、鹅颈水龙头、红/黑气阀、两层玻璃试剂架（带 HCl/NaOH/HNO₃/H₂O 标签）、N₂ 钢瓶、带黑框与 sash 的通风橱、吊灯、警示牌，以及**吊柜下方的暖色操作灯带**；工具栏 `Lab`（Ctrl+Shift+L）开关，`Fit` 一键看整个实验室 |
| 倒液动画与液滴 | `ui/effects.py` 的 `StreamEffect`：二次贝塞尔液流 + 沿曲线运动的液滴，转移/加料时由实验事件触发；液面在搅动后按正弦衰减晃动（`Vessel.agitation`） |
| 更多器皿 | v6 目录 19 → **74 种**：过滤/分离/储存/支架/工具/气体处理全部补齐；新增器皿按形状族参数化绘制，探头联动实时 pH/温度，支架类不参与液体计算 |
| 截图回归进 CI | `tools/regression.py`：4 个固定场景、numpy 加速逐字节比较、`--update` 生成基线；`.github/workflows/ci.yml` 串起测试、无头渲染、回归与脚本 |
| YAML 脚本 + 课堂评分 | `chemcore/yamlite.py`（内置 YAML 子集解析，无 PyYAML 依赖）、`points` 评分、`examples/carbonate_demo.yaml`、报告输出 `score 25/25 (100%)` |

![新器皿](shots/10_new_apparatus.png)
![实验室全景](shots/11_lab_overview.png)
![v6 器皿墙](shots/12_catalog_shelf.png)

## 13. v7：全稳定元素与反应库

在冻结的 v6（git tag `v6-milestone`）之上新增：

* **81 种元素**（80 种有稳定同位素的元素 + Bi-209 长寿命核素）、**251 个观测稳定核素**、NIST 天然同位素组成 283 条；
* **686 种试剂**：18 种原始试剂 + 668 种无机扩展；每元素有单质，77 种元素有 ≥3 种相关试剂；
* **597 个物种**、40 组酸碱/水解体系、14 个金属氢氧化物 Ksp、4 个 Ag(I) 1:1 盐 Ksp；
* **338 条反应规则**，覆盖金属+酸、金属+水、置换、Fe(III) 氧化、氧化物/氢氧化物/碳酸盐/亚硫酸盐/硫化物+酸、两性 Al/Zn/Si 碱溶、CO₂/SO₂ 脱气；
* **界面**：元素下拉过滤、`Elements` 对话框（Ctrl+Shift+E）、气体 mL 投料、液体元素称量；
* **权威数据/反应校验**：[docs/chemistry_verification.md](docs/chemistry_verification.md)。

![按元素筛选](shots/13_element_library.png)
![元素与同位素表](shots/14_elements_dialog.png)

### v7.1 反应逻辑补充（本次）

* **41 条 Ksp 沉淀规则**：BaSO₄、PbI₂、CaC₂O₄、Ag₂CrO₄ 以及碳酸盐、磷酸盐、氟化物、卤化铅/亚汞、Cu(I) 卤化物等；草酸/磷酸/氟化物带酸溶解；
* **10 条燃烧**：C、S、P₄、Mg、Al、Fe、Cu、Zn、H₂、CH₄ 在 O₂ 中按温度阈值燃烧；
* **4 条氧化性酸**：Cu/Ag 与稀硝酸（NO）或浓硝酸（NO₂）；Al/Fe/Cr/Ni 在浓硝酸中钝化；
* **3 条卤素置换**：Cl₂/Br₂ 置换 Br⁻/I⁻；
* **6 条络合**：Ag(NH₃)₂⁺、Cu(NH₃)₄²⁺、FeSCN²⁺、AgCl/AgBr 溶于氨水、Cu(OH)₂ 溶于氨水；
* **2 个新试剂**：14 M 浓硝酸、0.1 M 溴水；选中溶液试剂时浓度自动取 stock 值；
* **本生灯修复**：Bunsen 现在确实被标记为 heater；含固体/气体的干器皿可加热到 700 °C（液体仍封顶 100/135 °C），因此燃烧实验可以在 GUI 中完成；
* 现共 **338 条规则、597 个物种、686 种试剂、131 个测试**。

![v7.1 扩展反应](shots/15_extended_chemistry.png)

### 剩下的可选方向

1. 更多仪器细节：FT-IR 的 ATR 模式、MS 同位素包络；
2. 实验脚本的变量与循环（当前是线性步骤）；
3. 器皿的模块化连接件（磨口/夹子）与自动布局；
4. 把基线截图按 DPI 分档，避免高 DPI 机器上的误报；
5. 继续补化学：更多有机反应（酯化、发酵、聚合）、更多配体（EDTA、硫代硫酸根）、热浓硫酸/高氯酸/王水，以及把更多 Ksp 固体纳入精确联立平衡。

## 14. 数据审查报告（v7.1）

为了检查全部 **597 物种 / 686 试剂 / 338 反应规则**，新增两个离线审查文件：

| 文件 | 用途 |
| --- | --- |
| [review/chemlab_v7.1_data_review.html](review/chemlab_v7.1_data_review.html) | 自包含 HTML 仪表盘：物种/试剂/反应规则可搜索和筛选；新增逻辑审查页，含规则引用、条件窗口、家族匹配、显式元素/电荷守恒检查及人工复核项；各明细支持 CSV 导出 |
| [review/chemlab_v7.1_data_review.xlsx](review/chemlab_v7.1_data_review.xlsx) | Excel 工作簿：概览与 4 张原生图表；物种、试剂、反应规则与逻辑审查表带自动筛选；规则原始字段可与代码对照；另含酸碱体系、统计和说明 |

重新生成（从 chemcore 当前数据导出，不需要手工维护数据副本）：

```bat
python tools\export_review.py              :: HTML + Excel
python tools\export_review.py --no-excel   :: 仅 HTML
```

HTML 版只需标准库；Excel 版需要 openpyxl（本机已用随环境附带的 Python 生成）。详细说明见 [review/README.md](review/README.md)。


## 15. 反应 / 现象 / 前端三层与类级规则（v7.1 架构重构）

当前 `chemcore` 把原先混在一起的逻辑拆成三层：

| 层 | 模块 | 负责 | 不负责 |
| --- | --- | --- | --- |
| 反应逻辑 | `intensity.py`、`reaction_model.py`、`reaction_classes.py`、`reactions.py` | 类级反应家族、烈度标签、规则编译、反应进度/物种变化 | 颜色、气泡、蒸汽等可见现象 |
| 现象逻辑 | `phenomena.py` | 从平衡结果 + `ReactionReport` 生成颜色、沉淀、气泡、蒸汽、表面扰动 | 选择/判定反应，画 Qt 图元 |
| 前端显示 | `ui/paint.py`、`ui/items.py`、`ui/workbench.py`、`ui/panels.py` | 绘制和显示；视觉代码读取 `state.phenomena` | 读取规则、自行决定烈度 |

```text
ReactionRule(family, intensity) -> ReactionEvent(family, intensity) -> ReactionReport
                                              |
equilibrium + ReactionReport -> build_phenomena() -> Phenomena(colour, bubbles, steam, ...)
                                              |
                         ui/paint.py + ui/items.py + ui/workbench.py
```

### 15.1 烈度标签

`ReactionRule.intensity` 保留规则本征烈度；`ReactionEvent.intrinsic_intensity` 记录该先验，`ReactionEvent.intensity` 是结合实际进度速率和温度计算出的事件烈度。两者使用四档标签：

| 标签 | 数值强度 | 说明 |
| --- | --- | --- |
| `mild` | 0.25 | 沉淀、络合、脱气等较轻的现象 |
| `moderate` | 0.55 | 多数酸碱/置换/溶解反应 |
| `vigorous` | 0.80 | 较快的金属+酸、部分燃烧等 |
| `violent` | 1.00 | Na/K 与水、浓硝酸氧化、强燃烧等 |

现象层用事件 `intensity.strength` 缩放气泡数量、速度和反应引起的表面扰动；它是可视化等级，不是反应热或安全性结论。气体是否析出仍由气体速率判断，沸腾仍由温度判断。前端只读 `Phenomena.bubbles`、`.surface_wobble`、`.steam` 等字段，不读反应规则。`VesselState` 为旧脚本/测试保留 `colour`、`opacity`、`effervescing`、`boiling`、`solid_mass_g` 兼容属性，视觉代码使用 `state.phenomena`。

### 15.2 类级反应家族

`REACTION_FAMILIES` 是 19 个类级反应家族；`RULES` 是为执行层编译的 338 条实例缓存，`RULES_BY_FAMILY` 按类分组。`family` 表示化学转化家族；`kind` 是保留兼容名称的执行路径字段，两者不应互相解释。每个规则的 `intensity` 是本征烈度。当前家族表：

| family | 中文 | 实例数 | 默认烈度 |
| --- | --- | --- | --- |
| `metal_acid` | 金属 + 酸 | 40 | moderate |
| `metal_water` | 活泼金属 + 水 | 8 | vigorous |
| `acid_oxide` | 酸 + 氧化物 | 48 | moderate |
| `acid_hydroxide` | 酸 + 氢氧化物 | 21 | moderate |
| `acid_carbonate` | 酸 + 碳酸盐 | 31 | moderate |
| `acid_sulfite` | 酸 + 亚硫酸盐 | 2 | moderate |
| `acid_sulfide` | 酸 + 硫化物 | 8 | moderate |
| `acid_oxalate` | 酸 + 草酸盐 | 2 | moderate |
| `acid_phosphate` | 酸 + 磷酸盐 | 6 | moderate |
| `acid_fluoride` | 酸 + 氟化物 | 3 | moderate |
| `amphoteric_base` | 两性物质 + 强碱 | 8 | moderate |
| `metal_displacement` | 金属置换金属离子 | 83 | moderate |
| `fe3_oxidation` | 金属还原 Fe(III) | 12 | moderate |
| `oxidising_acid` | 金属 + 氧化性酸 | 4 | moderate |
| `precipitation` | 难溶盐析出 | 41 | mild |
| `halogen_displacement` | 卤素置换卤离子 | 3 | moderate |
| `combustion` | 可燃物 + O2 | 10 | vigorous |
| `complexation` | 配体络合 | 6 | mild |
| `degas` | 不稳定酸脱气 | 2 | mild |

`families_for_pair(a, b)` 的判定顺序是：先按物质类别匹配家族，再检查该家族的属性约束（活动性顺序、已知 Ksp 离子对、允许的卤素/燃料/络合 pair 等）。例如：

```python
families_for_pair("zn(s)", "h+")        # ('metal_acid',)
families_for_pair("cu(s)", "h+")        # ()
families_for_pair("h+", "caco3(s)")     # ('acid_carbonate',)
families_for_pair("cu2+", "oh-")        # ('precipitation',)
families_for_pair("ag+", "nh3")         # ('complexation',)
```

说明：`families_for_pair` 处理的是两个**物种**；酸以 `h+` 表示。氧化性酸需要 H⁺ 与 NO₃⁻ 同时存在，不属于两物种调用能完整判定的情形；平衡层的中和/弱酸分布也不是动能规则家族。当前仍有 6 条历史 id 的基础规则与属性数据表以兼容旧存档和脚本；新增的类级入口不会依赖遍历 338 条规则的顺序。
