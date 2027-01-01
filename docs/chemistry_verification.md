# 化学数据与反应逻辑校验（v7 / v7.1）

本文件记录 v7 元素/同位素库、v7.1 反应逻辑的外部数据来源与联网核对结果。
数值在代码里做了四舍五入，详见 `chemcore/inorganic.py`、`chemcore/elements.py`、`chemcore/reactions.py`。

## 1. 元素与同位素数据

| 数据 | 来源 | 核对结果 |
| --- | --- | --- |
| 元素名称、符号、类别、标准状态、原子量、CPK 颜色 | [Periodic-Table-JSON](https://github.com/Bowserinator/Periodic-Table-JSON) | 81 个条目（80 稳定 + Bi）逐条读入 |
| 稳定核素表（哪些质量数未观测到衰变） | [List of elements by stability of isotopes](https://en.wikipedia.org/wiki/List_of_elements_by_stability_of_isotopes)（2026-12 读取 wikitext 表格解析） | 80 个元素有稳定核素，合计 **251** 个；Bi-209 不在其中 |
| 天然同位素丰度 | [NIST Atomic Weights and Isotopic Compositions](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=&ascii=ascii2&isotype=some) | 81 个条目共 283 条天然同位素记录（含 ⁴⁰K、⁸⁷Rb 等长寿命原始放射性核素） |

说明：`elements.py` 把 `natural_isotopes`（NIST 天然丰度）和 `stable_isotopes`（观测稳定核素）分开存放；
Bi 标为 `stable=False`，备注 Bi-209 的 α 衰变半衰期约 2.01×10¹⁹ 年。Tc、Pm 及 Z>82 的元素不在库中。

## 2. v7 反应逻辑核对

| 本项目规则 | 核对的事实 | 来源 |
| --- | --- | --- |
| 金属 + 酸（Li…Pb 等活泼金属放 H₂；Cu、Ag、Hg、Pt、Au 不放） | 活动性顺序中 Cu/Ag 位于氢之后，不置换酸中的氢 | [LibreTexts 7.4 The Activity Series](https://chem.libretexts.org/Courses/Portland_Community_College/CH105:_Allied_Health_Chemistry_II/07:_Redox_Reactions/7.04:_The_Activity_Series)、[LibreTexts 16.5](https://chem.libretexts.org/Bookshelves/Introductory_Chemistry/Introductory_Chemistry_(LibreTexts)/16:_Oxidation_and_Reduction/16.05:_The_Activity_Series-_Predicting_Spontaneous_Redox_Reactions) |
| 活泼金属 + 水（Li/Na/K/Rb/Cs/Ca/Sr/Ba） | 2Na(s) + 2H₂O(l) → 2Na⁺ + 2OH⁻ + H₂(g) | [OSTI 报告（反应式 3）](https://www.osti.gov/servlets/purl/1431461) |
| 两性 Al：Al + OH⁻ → Al(OH)₄⁻ + 1.5H₂；Al₂O₃/Al(OH)₃/ZnO/Zn(OH)₂/SiO₂/Si 碱溶 | 2Al + 6H₂O + 2NaOH → 2NaAl(OH)₄ + 3H₂ | [铝-水-氢氧化钠制氢研究（ScienceDirect 摘要）](https://www.sciencedirect.com/science/article/abs/pii/S0378775308021538) |
| Cu + 2Fe³⁺ → Cu²⁺ + 2Fe²⁺ | FeCl₃ 蚀刻铜：FeCl₃ + Cu → FeCl₂ + CuCl（Cu(I) 会被过量 Fe(III) 继续氧化，总反应写作 Cu + 2FeCl₃ → CuCl₂ + 2FeCl₂） | [ACS J. Chem. Educ. 铜蚀刻教学实验](https://pubs.acs.org/doi/10.1021/acs.jchemed.8b01061) |
| AgCl/AgBr/AgI/AgSCN 的 Ksp | AgCl 1.77×10⁻¹⁰；AgBr 5.4×10⁻¹³；AgI 8.3×10⁻¹⁷；AgSCN 1.0×10⁻¹² | [Silver chloride](https://en.wikipedia.org/wiki/Silver_chloride)、[Silver bromide](https://en.wikipedia.org/wiki/Silver_bromide)、[Silver iodide](https://en.wikipedia.org/wiki/Silver_iodide)、[Silver thiocyanate](https://en.wikipedia.org/wiki/Silver_thiocyanate) |
| HF 3.17、H₂S 7.0、H₃PO₄ 2.12/7.20/12.35、H₂O₂ 11.62 等 pKa | 25 °C 酸解离常数表（HF pKa 3.17；H₂S pKa1 7.0；H₃PO₄ pKa1 2.12；H₂O₂ 11.68） | [UW–Madison Chem 109 Acid-Base Equilibrium Constants](https://wisc.pb.unizin.org/chem109fall2024/chapter/ionization-constant/) |
| 碳酸盐/亚硫酸盐/硫化物 + 酸 → CO₂/SO₂/H₂S | 标准无机反应通式，如 CaCO₃ + 2H⁺ → Ca²⁺ + H₂CO₃ → CO₂ + H₂O；FeS + 2H⁺ → Fe²⁺ + H₂S | 通用无机化学；本库同时按“只在稀酸可溶的硫化物”限制（FeS/MnS/ZnS 等，CuS/Ag₂S/HgS 不溶） |

补充：金属活动性顺序采用
Li > K > Ba > Sr > Ca > Na > Mg > Be > Al > Mn > Zn > Cr > Fe > Cd > Co > Ni > Sn > Pb > H > Cu > Ag > Hg > Pt > Au，
与 LibreTexts 顺序一致；本项目只在 Cu 之后的金属不生成“金属+酸放氢”规则。

## 3. v7.1 补充反应核对

| 本项目规则 | 核对的事实 | 来源 |
| --- | --- | --- |
| 更多 Ksp 沉淀（BaSO₄、PbI₂、CaC₂O₄、Ag₂CrO₄ 等 41 种） | 难溶盐的 `Q > Ksp` 判据；Ksp 取自常见 25 °C 表 | [LibreTexts Appendix J: Solubility Products](https://chem.libretexts.org/Courses/Los_Angeles_Southwest_College/LASC__Chemistry_60_-_Introduction_to_General_Chemistry/13%3A_Appendices/13.10%3A_Appendix_J-_Solubility_Products)、[DePauw Appendix（BaSO₄ 1.1×10⁻¹⁰ 等）](http://fs6.depauw.edu:50080/~harvey/eText%20Project/pdf%20file/Appendix.pdf) |
| Cu + 稀 HNO₃ → NO | 3Cu + 8HNO₃(稀) → 3Cu(NO₃)₂ + 2NO + 4H₂O | [College Chemistry（HathiTrust）](<https://babel.hathitrust.org/cgi/ssd?id=uc1.b4059134;page=ssd;view=plaintext;seq=370;num=332>)、[ACS J. Chem. Educ. Copper and Nitric Acid](https://pubs.acs.org/doi/10.1021/acs.jchemed.2c00118) |
| Cu + 浓 HNO₃ → NO₂ | Cu + 4HNO₃(浓) → Cu(NO₃)₂ + 2NO₂ + 2H₂O；稀/浓硝酸的产物差异是教学重点 | [ACS Inorg. Chem. 铜与硝酸机理](https://pubs.acs.org/doi/10.1021/acs.inorgchem.0c00607)、[T&F NOx 与金属溶解](https://www.tandfonline.com/doi/full/10.1080/00219592.2024.2438086) |
| Al/Fe/Cr/Ni 在浓 HNO₃ 中钝化 | 浓硝酸使 Al、Cr、Fe 等钝化；稀释后铁会剧烈腐蚀并放出氮氧化物 | [ScienceDirect: Transpassivation](https://www.sciencedirect.com/topics/materials-science/transpassivation) |
| 卤素置换：Cl₂ + 2Br⁻ → 2Cl⁻ + Br₂；Cl₂/Br₂ 与 I⁻ | 氧化性 Cl₂ > Br₂ > I₂；Cl₂ 能置换 Br⁻ 和 I⁻，Br₂ 只能置换 I⁻ | [CCEA Fact File 1.8 Halogens](https://ccea.org.uk/downloads/docs/Support/Fact%20File%3A%20AS/2019/1.8%20Halogens%20Factfile.pdf)、[OCR A Level Chemistry（halogen-halide displacement）](https://archive.org/download/ocr-a-level-chemistry-a/A%20Level%20Chemistry%20for%20OCR%20A_text.pdf) |
| AgCl + 2NH₃ → Ag(NH₃)₂⁺ + Cl⁻ | 氨水使 AgCl 生成二氨合银(I) 配离子而溶解 | [Analytical Chemistry（HathiTrust）](<https://babel.hathitrust.org/cgi/ssd?id=mdp.39015078652271;page=ssd;view=plaintext;seq=147;num=127#seq147>) |
| Cu(OH)₂ + 4NH₃ + 2H₂O → [Cu(NH₃)₄(H₂O)₂]²⁺ + 2OH⁻ | 氨水溶解氢氧化铜生成深蓝色四氨合铜(II)配合物 | [Paan Chemistry 19: Coordination Compounds](https://zenodo.org/records/23009477/files/Paan_Chemistry_19_Coordination_Compounds.pdf?download=1)、[Paan Chemistry 11: Aqueous Equilibria](https://zenodo.org/records/23009477/files/Paan_Chemistry_11_Aqueous_Equilibria.pdf?download=1) |
| Fe³⁺ + SCN⁻ ⇌ FeSCN²⁺ | 生成红色硫氰酸铁(III)配离子，常用于 Fe³⁺ 检验 | [ERIC：Chemical Equilibrium 实验](https://files.eric.ed.gov/fulltext/ED477268.pdf)、[UVM: Fe(SCN)²⁺ 平衡](https://www.uvm.edu/~cclandry/chem36/Laboratory_files/lab%201.pdf) |
| CH₄ + 2O₂ → CO₂ + 2H₂O | 甲烷完全燃烧；作为有机反应/燃烧的代表 | [ACS Chapter 6 Activity Sheet](https://www.acs.org/content/dam/acsorg/msc/downloads/chapter-6/lesson-1/ch6-l1-activity-sheet-answers.pdf) |
| C/S/P₄/Mg/Al/Fe/Cu/Zn/H₂ 的燃烧 | 标准氧化反应；本模型用温度阈值和 O₂ 限量控制 | 通用无机化学；铁、铝等活泼金属燃烧的产物以常见稳定氧化物（Fe₂O₃、Al₂O₃、MgO 等）表示 |

补充：Ksp 数值在不同表格、温度、离子强度和水合形态下会相差数倍（如 CaC₂O₄ 与 CaC₂O₄·H₂O）；
本模型只用于判断**析出/溶解方向**，不是精确溶解度计算。v7.1 的新沉淀在反应层按 Ksp 从小到大逐条处理，
多固体共享离子时是近似值；Ag(I) 1:1 盐与金属氢氧化物仍在 `chemcore.equilibrium` 中联立求解。

## 4. 自动化验证

* `tests/test_elements.py`：81 个元素 / 80 个稳定元素 / 251 个稳定核素 / 283 条天然同位素记录；每个元素都有单质和物种；
  77 个元素有 ≥3 种相关试剂；摩尔质量（NaCl、H₂SO₄、Ca(OH)₂、Fe₂(SO₄)₃ 等）与化学式解析；
* `tests/test_inorganic_reactions.py`：Mg+HCl、Na+H₂O、Al+NaOH、CuO+H₂SO₄、BaCO₃+HCl、FeS+HCl、Mg+FeSO₄、
  Cu+FeCl₃、AgNO₃+KBr、Al(OH)₃ 酸碱两溶；
* `tests/test_extended_reactions.py`：BaSO₄/PbI₂/CaC₂O₄/Ag₂CrO₄ 沉淀、草酸/磷酸钙酸溶、Cu/Ag 的稀/浓 HNO₃、
  Fe 钝化、C 燃烧、Cl₂/Br₂ 置换、FeSCN²⁺/Cu(NH₃)₄²⁺/Ag(NH₃)₂⁺ 络合；
* `tests/test_equilibrium.py` 原有 AgCl/Cu(OH)₂/Fe(OH)₃ 测试仍通过，说明 Ksp 重构未破坏原有行为；
* `tests/test_ui.py`：元素下拉过滤、`Elements` 对话框、686 种试剂的类别按钮、选择溶液自动 stock 浓度、工具栏与对话框渲染。
* 本生灯现在带 `is_heater` 标记；`tests/test_extended_reactions.py` 还通过仿真路径验证了
  “干器皿 + C + O₂ + 本生灯加热 → CO₂”，说明燃烧在 GUI 中可完成；当前共 **131 个测试**。

## 5. 仍然保留的近似与限制

1. 理想溶液：浓度代替活度，无离子对/活度系数；
2. Ksp、Kw 固定 25 °C；Ksp 为文献近似值；
3. 41 种新 Ksp 固体在反应层析出，未放进电荷平衡残差；多固体共享离子时按 Ksp 从小到大贪心处理，结果是近似值；
4. 草酸/磷酸/氟化物可被酸溶解，硫酸盐/铬酸盐/卤化物/亚汞盐的沉淀按“不溶”处理（AgCl/AgBr 可被氨水溶解）；
5. 氧化性酸只建模 Cu/Ag + 稀/浓 HNO₃；Al/Fe/Cr/Ni 的钝化是启发式（NO₃⁻ ≥ 10 M、pH<1）；热浓硫酸、高氯酸、王水未建模；
6. 有机反应只加入甲烷燃烧作为代表；酯化、发酵、聚合等未建模；燃烧仅 C/S/P/Mg/Al/Fe/Cu/Zn/H₂/CH₄ 在 O₂ 中；
7. 卤素置换只建模 Cl₂/Br₂ 与 Br⁻/I⁻，不含 F₂、有机物卤化和 Cl₂ 水解；
8. 络合只建模 Ag(NH₃)₂⁺、Cu(NH₃)₄²⁺、FeSCN²⁺ 及 AgCl/AgBr/Cu(OH)₂ 在氨水中的溶解；没有一般配体平衡（EDTA、硫代硫酸根等）；
9. 气体仅在 CO₂/SO₂ 过饱和时脱气；其他气体不做溶解/再溶解；
10. 686 种试剂是“常见化合物”的整理，不是 exhaustive 的标准物质数据库；溶解/固体分类按标准溶解度规则判断。
11. 加热模型是简化的：只有 Bunsen 被标记为热源；干器皿（有固体/气体内容物）上限 700 °C，液体/密封器皿仍为 100/135 °C；
