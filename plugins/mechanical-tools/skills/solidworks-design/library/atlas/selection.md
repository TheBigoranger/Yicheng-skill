# 机械结构选型索引

[离线图鉴](index.html)　·　[锁扣 STL 与源文件](#越中心拉扣)　·　[榫卯源文件](#木工榫卯)

**先按功能找机构，再用当前零件的材料和工况复核。** 表中的“先查什么”是设计建议。外部件未经本机受力、切片或实物验证。[离线图鉴](index.html)含预览与上游原件入口，详细范围见[来源与许可](sources.md)。许可按各作者页面标注，具体文件以原发布条款为准。

## 关上、锁住、重复拆卸

| 需要解决的问题 | 来源与可用内容 | 在 SolidWorks 里先查什么 |
| --- | --- | --- |
| 盖板要拉紧，松手后仍压紧 | [Draw Latch](https://github.com/TwinkieXLII/draw-latch-scad) · [三件套](#越中心拉扣) · OpenSCAD、STL · CC BY-SA 4.0 | 越中心锁扣 over-center latch。标出三根轴，检查越过死点后的余量、手柄止挡和解锁空间 |
| 小盖免工具拆装、定位销卡入 | [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/TOC) · [铰链](https://github.com/BelfrySCAD/BOSL2/wiki/hinges.scad) · [连接件](https://github.com/BelfrySCAD/BOSL2/wiki/joiners.scad) · OpenSCAD，库标注 BSD-2-Clause | 搜 snap_lock、snap_pin、knuckle_hinge、dovetail。分开设计承重面和锁止面，校核退让、根部应变和残余咬合 |
| 需要成熟金属扣件作为尺寸参考 | [Elesa+Ganter GN 831](https://www.elesa-ganter.com/en/www/Toggle-power-and-hook-clamps--Toggle-latches--GN831) · [尺寸表](https://www.elesa-ganter.com/siteassets/PDF/EN/GN%20831.pdf) | 核安装面距离、扣座高度和把手扫掠区。成品承载数据不外推到打印复制件 |
| 摇臂、柔性夹爪、单向止退 | [Flexure Fun](https://github.com/amymakesstuff/flexure-fun) · 柔性演示、gripper、ratchet 的 STEP，未核实再分发许可 | 在副本里看弹臂布局与柔顺方向，分别检查反向载荷和持续变形。 |

## 联动、导向、分度、传动

| 需要解决的问题 | 来源与可用内容 | 在 SolidWorks 里先查什么 |
| --- | --- | --- |
| 两侧同步、折叠支架或平行夹爪 | [3D Printy · Linkage Construction Kit](https://3dgo.app/models/printables/559873) · 连杆、销、底座、垫片，含 STEP 和 Fusion 模板。模型页标注 CC BY 4.0 | 先画四杆机构中心线，核对杆长、铰点、传动角、死点和层间错位，再设计实体与装拆路径 |
| 先确定轨迹能不能实现 | [PMKS+](https://pmksplus.com/) · [WPI 源码](https://github.com/PMKS-Web/PMKS) · README 标注 MIT，快照未附独立许可文件。平面机构运动和受力分析工具 | 输入实际轴距、行程与约束。只用作初筛，三维干涉及材料应力仍须在本项目验证 |
| 旋转变直线或往复 | [Mechanical Library · Rotational to Linear](https://mechanical-library.org/rotational-to-linear.html) · 动画、模型和打印例，许可逐项查 | 对照曲柄滑块、苏格兰轭和急回机构。校核导轨侧载、销槽磨损、端点和夹手空间 |
| 每转一次只前进一格 | [Mechanical Library · Geneva](https://mechanical-library.org/geneva-movement.html) · 槽轮与分度演示 | 查拨销进退槽、停歇锁止面、冲击和最薄槽壁。低速原型不能证明高速寿命 |
| 想从现成孔距和连接件搭出样机 | [STEMFIE 零件库](https://get.stemfie.org/) · 梁、支撑、板、齿轮、轴和紧固件。[官方部件许可 CERN-OHL-W-2.0](https://stemfie.org/license/) | 整个子装配统一孔距、孔轴配合和销轴固定方式。不要按比例放大后直接混装 |
| 变速、同步、齿轮齿条 | [BOSL2 · gears](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad) · 参数化齿轮 | 保持配对模数、压力角和中心距一致，按制造误差留侧隙，检查齿根、支承及全转角干涉 |

## 木工接头移植到打印件

| 需要解决的问题 | 来源与可用内容 | 在 SolidWorks 里先查什么 |
| --- | --- | --- |
| 框架、板件、箱体的连接形式 | [Gros / Sulzer · 50 Digital Wood Joints](https://winterdienst.info/50-digital-wood-joints-by-jochen-gros/) · 多格式 CNC 数据与 PDF 指南，CC BY-NC-SA 3.0 | 从受力面和装配顺序选方案。把木工紧配改成可调间隙和独立止退，检查榫肩、槽底和打印层向 |
| T 形防拔、井字交叉、三向角接、长杆拼接 | [Japanese joints](https://github.com/lestrrat-3d/joints) · [四种源模型](#木工榫卯) · OpenSCAD，CC BY 2.0 | 对比双燕尾、交叉短榫、三向拼角、双键止退。优先保证插入和拆解通道，避免薄榫沿层间受拉 |
| 研究榫卯能否互锁、能否加工 | [Tsugite](https://github.com/marialarsson/tsugite) · [研究演示](https://www.ma-la.com/tsugite.html) · 体素设计和三轴 CNC 研究工具，个人和符合条件的非商业研究使用 | 借用离散接触面和装配方向分析。改为 FDM 后单独检查封闭支撑和桥接 |

**我会优先尝试的三个移植方向**

- **可拆导轨**　用燕尾面承受横向分离力，端面作定位，横销或弹舌只承担轴向止退。沿退出方向单独拉拔，确认滑锁止退。
- **超出热床长度的梁**　用长榫定位，肩面传压，独立楔键限位。接头位置按弯矩、剪力图和净截面选择。复查键槽劈裂、偏转和持续受力后的滑移。
- **可拆箱体拐角**　用台阶或短榫定位，夹紧由越中心锁扣或螺钉完成。先做最小角接试件，分别测装入力、拔出力、松旷和重复装拆后的状态。

## 开关、手感与标准件

| 需要解决的问题 | 来源与可用内容 | 在 SolidWorks 里先查什么 |
| --- | --- | --- |
| 按下后保持位置、再次操作复位 | [BYU CMR · Bistable Compliant Mechanism](https://www.printables.com/model/581013-bistable-compliant-mechanism?lang=es) · 单件双稳态柔顺机构，页面标注 CC BY-NC-SA 4.0 和专利信息 | 用作机械拨动和到位手感参考。检查两个稳定平衡点、切换峰值力、行程和循环应变。它本身不提供电触点 |
| 给微动开关做拨杆或限位 | [Omron D2F](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf) · 规格与外形图 | 按具体后缀建外购件包络，复核动作位置、回程、允许超行程和装配公差，单独设置机械止挡 |
| 找原生件、轴销、螺钉、衬套 | [McMaster-Carr CAD](https://www.mcmaster.com/cad-models/) · 按零件查 SLDPRT、STEP 和图纸，遵循供应商条款 | 优先按实际采购件号建引用。标为外购，排除在打印清单之外 |
| 生成参数化标准件和孔位 | [bd_warehouse](https://bd-warehouse.readthedocs.io/en/latest/) · [源码](https://github.com/build123d/bd_warehouse) · 轴承、紧固件和齿轮，Apache-2.0 | 核对标准、紧固件啮合长度、孔边距、螺母插入方向和工具空间。最终接口尺寸回到原生模型管理 |

## 材料与证据

用料未定时，先给适合用途的一句建议，再问 PETG、PLA 或其他材料。对静态室内定位件、外形打样可先比较 [PLA](https://help.prusa3d.com/article/pla_2062)。对需要反复弹性退让的零件可先比较 [PETG](https://help.prusa3d.com/article/petg_2059)。选型还取决于温度、保持时间、冲击、磨损和循环数。以上仅用于初选。

归档记录保留实际牌号、工况、加载方向、打印层向、墙数和试验条件。切片预设和材料大类不能提供设计许用值。接头配合按实机试件确定，区分单边间隙与直径差。记录样件的适用范围，不能把局部通过写成整机通过。

## 越中心拉扣

[原项目及装配说明](https://github.com/TwinkieXLII/draw-latch-scad/tree/111cc4616da49f1ecbb321bbf940cab0add12cd9)　·　[参数化源文件](index.html#draw) · `--fetch draw`

适合需要预紧的可拆盖板。底座固定手柄转轴，挂钩勾住对面的扣座，压下手柄时中间铰点越过两端轴心连线。用止挡控制闭合位，检查外力是否会把手柄推向打开方向。底座与扣座是分开的零件。

| 按需获取 | 角色 | 三角面 | 原文件包围盒，按 mm 读入 |
| --- | --- | ---: | --- |
| [draw-latch.stl](index.html#draw) | 手柄、拉臂与原位打印铰链 | 26,536 | 19.262 × 61.210 × 29.900 |
| [mount.stl](index.html#draw) | 手柄底座 | 1,548 | 15.300 × 15.000 × 38.900 |
| [keeper.stl](index.html#draw) | 挂钩扣座 | 1,824 | 15.700 × 15.000 × 38.900 |

三份网格的顶点坐标有限，逐边计数均为两面共边。未排除自交或检查实际间隙，未试打、未验证载荷。STL 不带单位，尺寸以配套源文件的毫米约定解读。

**移植到 SolidWorks**　先建两个安装面的基准和三轴中心线，用带符号的越中心距离控制闭合。把 `Latch_Screw_Separation`、`Pin_Diameter`、`Hook_Wrap` 和 `Mount_Standoff` 作为独立变量。打开、临界、闭合三个位姿分别核对碰撞、最大拉伸和止挡，扫完整行程。按实物补足铰接销和紧固件。先试装再测开合力及保压后的松弛。

**来源和许可**　Stephen Kent（smkent / bulbasaur0）的 [Rugged Storage Box](https://github.com/smkent/monoscad) 及拉扣几何，经 Brian Forejt（TwinkieXLII）独立整理。原文件取自上方固定提交，未经修改，按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 提供，见[本地许可全文](licenses/draw-latch.txt)。再分发时保留署名及许可，改编时注明变更并遵守相同方式共享要求。

## 木工榫卯

[作者示意和原始说明](https://github.com/lestrrat-3d/joints/tree/28aabac4b98d6a10fc48942f3daa71d5943bc9b0)

| 连接目标 | 按需获取 OpenSCAD 文件 | 改成 FDM 结构时要检查的地方 |
| --- | --- | --- |
| 侧向 T 接，限制直接拔出 | [双燕尾榫 Ari Hozo Sashi](index.html#ari) | 两层燕尾分担载荷。保留滑入通道和独立端部止挡，检查薄槽唇及根部应力 |
| 两杆交叉，加立柱定位 | [井桁仕口 Igeta](index.html#igeta) | 短榫控制错位，复核开槽后的有效截面。打印间隙独立设定，不能沿用按整体长度同比放大的公差 |
| 三根杆件汇聚于同一角 | [三方仕口 Sanpou](index.html#sanpou) | 作者模型在接头处没有预留装配余隙。先核装入顺序，沿每个滑动方向设置试配参数 |
| 长杆端接，拆装时可退键 | [竿车知继 Saoshachi](index.html#saoshachi) | 长榫定位，两把斜键防拔，附加小榫限转。检查键的插拔空间、偏载、反向退出和槽角开裂 |

**状态**　四个源文件均固定上游提交，仅核对源文件与上游描述。本机未执行、渲染、切片或试打。可在 SolidWorks 中按受力需求重新做参数化特征。优先设计接触面和装配方向，最后再确定圆角及试配间隙。

**署名**　[lestrrat-3d / joints](https://github.com/lestrrat-3d/joints) · [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。保留作者署名、来源和许可链接，改编时注明变更。
