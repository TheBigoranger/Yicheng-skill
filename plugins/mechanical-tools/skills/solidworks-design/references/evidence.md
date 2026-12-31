# 核验入口

将 `$SkillDir` 设为本次加载的 SKILL.md 所在目录，核验命令在项目工作目录运行。

```powershell
$c = Join-Path $SkillDir 'scripts/check.py'
```

## 方案确认

每版每方案独立目录。`proposal.json` 示例 `{"option":"B","material":"PETG","names":{"销":"Gate-1","导套":"Cover-1"},"drawings":["front.svg","section.png"]}`。列全本次展示的自包含图。人工核对图意、外链与展示内容。

`criteria.json` 按原话和工程依据填写，配置用 `configuration`，工况别名如 `"case_names":{"高温":"hot"}`。不得从试跑反填。按[独立语义复核](semantic.md)交接后出表。

```powershell
$a = Join-Path (Split-Path $c) approval.py
$review = python -B -X utf8 $a . | ConvertFrom-Json
```

展示全部登记图和 `review.md`，主会话留存每版每方案的 `$review.sha256`。LLM 确认用户明确同时同意方案与判据后，转交原摘要、所选方案及答复原话。含糊、附条件或变更不签。

```powershell
python -B -X utf8 $a . --seen $seen --approve-option $option --reply $reply
```

签认后立即交回 `approval_sha256`，主会话独立留存，首次建模及续办按[复核交接](semantic.md)核对。冻结整套文件。旧版缺独立复核时只作历史留存，新版重提取、重审、重签。禁给旧采样补签。

## 结构化检查

额外约束写在 `criteria.json` 的 `checks`。按需求组合，步号从 1 起，单位用 mm、°、ms、N、Nmm、MPa。以下各行独立举例。

| 字段 | 数据和约束 |
|---|---|
| `ms_steps` | `[1,3]` 表示这两步的 `sample_ticks` 为毫秒，另取同步传感器时钟。 |
| `step_moves`、`step_turns` | 每行为 `[步号,动件,参考件,局部轴,有向增量,容差]` 的数组。平移轴 1…3，转动轴 4…6。用 `strokes` 列同一基准和轴的相邻端点，初态和已批准回位按零。 |
| `cycle_moves` | 用 strokes 的六列格式列出每圈工作峰值，适用于逐圈起点、方向和超调。仅核端点用 strokes。 |
| `zero_moves`、`zero_angles` | 同上六列，目标为零。仅限指定的回位步、固定参考件和已有工作轴，单独校验回零容差。 |
| `returns_at`、`away_at` | 如 `{"Lever":[4,8]}`。前者要求在所列 `cycle_ends` 回位，后者要求指定步末保持在回零容差外。 |
| `cycle_returns`、`final_returns` | `["Lever"]`，分别指每圈末回位、最后一次驱动回位并保持至试推结束。 |
| `return_windows` | 如 `[["Lever",2,6]]`，第 2 至 5 步至少有一个共同驱动步末满足回位。 |
| `home_defines_cycle` | 值 true，表示全部输入回零的驱动步就是各圈末。 |
| `turns_per_cycle`、`turns_at` | 如 `{"Knob":360}`、`{"Knob":{"5":[450,0.2]}}`。前者核每圈有向角及总和，后者核指定步累计角与容差。 |
| `index_at`、`index_totals` | `{"Slide":{"3":[2,0.05]}}` 和 `{"Slide":[4,0.10]}`。分别指中间圈末和末圈累计进位及其独立容差。 |
| `travel_limits` | 如 `{"Slide":[["Base",1,false,false,"","maximum",5]]}`，每行为参考件、轴、逐圈布尔值、有符号布尔值、方向、比较关系、限值。false 表示累计或幅值。幅值方向用空串、+、-，有符号用空串。上限 maximum 或 less，非正有符号下限 minimum 或 greater。仅用于全程或逐圈包络。 |

## 可打印性

验收前用原生几何和已知工艺能力。方向影响结论时，在同一材料、喷嘴和可用空间下比较。

先核主拉应力跨层的强度依据、支撑可拆性、困料及构建空间。再比较贴床、重心、悬垂、桥跨、表面和高度，记录方向理由及装配到打印坐标的变换。
标出最薄壁、扣根、孔边、槽隙及拟用线宽、层高、成形偏差的依据。将待查连续墙线、间隙和支撑接触的位置交给打印执行者。实测留机器、材料、方向、工艺、预期、实值与失效位置。

最薄处用 `wall.py` 找，全件一次测完。`thin` 逐处与设计意图对照。窄槽和小特征处用更小的 `--spacing` 再跑一次。

```powershell
uv run --with numpy --with manifold3d --with cadquery-ocp-novtk python (Join-Path $SkillDir 'scripts/wall.py') part.step 1.2
```

判据另有孔边距时，用 `check_design_rules`，`rule_set: "machined"`，`limits` 只填 `hole_edge_mm`，只读这一项。

## 干涉与应力

```powershell
uv run --with numpy --with manifold3d --with cadquery-ocp-novtk python (Join-Path $SkillDir 'scripts/sweep.py') 固定件.step 运动件.step path.csv --control clash.csv
uv run --with ngsolve python (Join-Path $SkillDir 'scripts/stress.py') case.json
```

输入格式见各脚本开头。退出码 0 或 1 是检查结论。2 是输入错误，改输入重跑，不换方法。3 是工具不可用，按输出的 `fallback` 换方法。输出里没有 JSON 而错误信息来自 uv，说明装库失败，脚本没有运行，不论退出码都按 3 处理，备用方法见脚本开头的 `FALLBACK`。

- 干涉先用 `sweep.py`，每次查一对刚性件。两件都动时用相对位姿。`contact` 不等于无干涉。卡扣靠变形通过的一段按[捏合卡扣](#捏合卡扣)核，不用它判定。
- 不得均匀加密姿态试错。只有一端干涉、另一端不干涉时才能二分求边界，两端都不干涉不能证明中间安全。
- 定稿时在 SolidWorks 复核 `near` 各段、最紧的工作端点和各装入端点。
- 载荷工况中没有接触的单件，应力用 `stress.py`。上一版用 Simulation 算过、项目里已有 `Fea.exe` 时也一样。要与上一版比较，就用 `stress.py` 把上一版的 STEP 重算一遍。
- 打印件给 `layer` 和 `layer_limit`。没有跨层许用值时两项都不给，报告写“跨层拉应力未核”。屈曲另核。`peaks_over` 不为空时按脚本开头处理。
- 含接触的应力直接用 SolidWorks Simulation，核反力平衡和受力面积。只读最大值和选定点，不导出全场结果。它不可用时停下，报告未核。
- Simulation 第一档网格要求最薄壁厚方向至少两个二阶单元。算完按下表决定是否加密，尖锐内角处看选定点：

| 第一档结果（反力平衡） | 下一步 |
|---|---|
| 上限类都低于限值的 70%，下限类都高于限值的 140% | 不加密。自己启动的更细一档仍在算就停掉。报告写“单档网格，未核网格差异” |
| 未超限，但有一项不满足上一行 | 只对最不利工况加密一档，核两档差异 |
| 超限 | 先改几何，不加密 |

## 捏合卡扣

卡扣按实例和适用工况列限值。单件示例 `"clip_targets":{"part":{"tight":{"stress":30,"deflection":0.4,"travel":2,"pinch":18,"engagement":0.2,"pullout":30}}}`。排除依据示例 `"na":{"clip":{"part":{"loose":"该工况已拆下"}}}`。

按载荷、公差和层向先定 loads.required.csv，再出 loads.csv 和完整原表。UTF-8 表头

```text
revision,case,scope,metric,unit,bound,limit,column,reduce,min_cycles
revision,cad_sha256,case,metric,actual,unit,bound,limit,source,source_sha256,column,reduce
```

原始采样保留时钟和幅值。通道按指标或指标_单位。捏合用 `left_ms,right_ms,left_N,right_N,pinch_total_N`。独立抗拔容量用 `capacity_N`。曲线用 `force_N` 或 `pullout_N`，`reduce=peak`，`travel_mm` 自锁止起采，`released` 失锁置 1、复锁置 0。判据例 `"pullout":{"limit":30,"min_cycles":2}`。原表带 revision,cad_sha256,case,configuration，装配加 instance。

```powershell
python -B -X utf8 $c clip R2 clip.SLDPRT loads.csv limits
python -B -X utf8 $c verify R2 limits/evidence.json clip
```

## 装好后试用

同目录写 design.json。只组合能并发的条件。低摩擦查保持，高静摩擦查起动。核持续运动、带载咬合、松手回弹、触发断开、松弛和寿命。成形偏差考虑缩孔、象脚、偏心、翘曲和支撑残留。

use.json 用完整 Name2。总装轴下相对初态的位移 mm 与绕实例原点的旋转向量 °，离轴转动含原点位移。probe 试推应保持。

```json
{
  "revision":"R2",
  "configuration":"Default",
  "mode":"return",
  "ground":"Base-1",
  "stationary":["Cover-1"],
  "inputs":["Knob-1"],
  "moving":["Knob-1","Gate-1"],
  "mm":0.05,
  "deg":0.2,
  "steps":[{"drive":"Knob-1","at":{"Knob-1":[2,0,0,0,0,0],"Gate-1":[1,0,0,0,0,0]}},
    {"drive":"Knob-1","at":{"Knob-1":[4,0,0,0,0,0],"Gate-1":[2,0,0,0,0,0]}},
    {"probe":"Knob-1","target":[3,0,0,0,0,0]},
    {"probe":"Knob-1","target":[4,1,0,0,0,0]},
    {"probe":"Cover-1","target":[0,1,0,0,0,0]},
    {"drive":"Knob-1","at":{"Knob-1":[2,0,0,0,0,0],"Gate-1":[1,0,0,0,0,0]}},
    {"drive":"Knob-1","at":{"Knob-1":[0,0,0,0,0,0],"Gate-1":[0,0,0,0,0,0]}}]
}
```

clip 按 Name2 映射回执路径。CAD 指纹取 `(Get-FileHash 文件).Hash.ToLower()`。

criteria.json

```json
{
  "revision":"R2",
  "mode":"return",
  "configuration":"Default",
  "ground":"Base-1",
  "inputs":["Knob-1"],
  "moving":["Knob-1","Gate-1"],
  "mm":0.05,
  "deg":0.2,
  "cases":["tight","loose"],
  "stages":["work","lock","reverse","side","cover","release","home"],
  "pitch_mm":2.1,
  "pitch_deg":10,
  "turns":{},
  "locks":[{"at":2,"exclusive":"机械互锁，仅能单轴施力","reverse":[3,"Knob-1",-1,"back"],"side":[4,"Knob-1",2,"side"]}],
  "sample_ticks":{},
  "clip_instances":[],
  "na":{},
  "rules":[{"id":"tooth","kind":"gap","a":"Gate-1","b":"Cover-1","point_a_mm":[0,0,0],"point_b_mm":[0,0,0],"axis_b":[1,0,0],"offset_mm":-1.5,"steps":[2,3,4,5],"limit":0.2},{"id":"push","kind":"start","faces":2,"limit":8,"steps":[1,6]},{"id":"back","kind":"min","unit":"N","limit":5,"steps":[3]},{"id":"side","kind":"min","unit":"N","limit":4,"steps":[4]}],
  "clip_targets":{},
  "strokes":[[2,"Knob-1","Base-1",1,4,0.05],[2,"Gate-1","Cover-1",1,2,0.05]]
}
```

design.json

```json
{
  "cad_sha256":"填装配指纹",
  "instances":{"Base-1":"Base.SLDPRT","Cover-1":"Cover.SLDPRT","Knob-1":"Knob.SLDPRT","Gate-1":"Gate.SLDPRT"},
  "configurations":{"Base-1":"Default","Cover-1":"Default","Knob-1":"Default","Gate-1":"Default"},
  "source":"service.csv",
  "clip":{}
}
```

- reverse、side 为步号、施推件、总装轴（±1…3 平移 N，±4…6 旋转 Nmm）、保持规则 id。联合加载另核施力件、方向、加载向量、实际时刻及其与试推步骤的关联，不能仅靠两个载荷通道的数值达标认定已实际联合施力。总装旋转向量须由旋转矩阵复合求得，不能直接相加。按障碍和换向定 pitch。连续碰撞见[干涉与应力](#干涉与应力)。
- strokes 为步号、活动件、参考件、局部轴、相对初态有向目标、容差。1…3 是 X/Y/Z 平移 mm，4…6 是绕 X/Y/Z 转角 °。逐次列工作端点及别名，独立核查偏轴。
- 采样点间的极值、横摆及其他自由度另核。独立功能行程分别登记。
- 区分必须回位、禁止回位与无需回位。核清动件、触发端点、适用步末及持续条件。步内轨迹、复位力和复位时间单列。基准、观察方向或相对上步的方向不清时先问。
- 多次往返列全各圈工作端点和 cycle_ends。用户另给总量和总容差时，保留与逐圈公差的双重约束。
- 进位示例 `"index":{"Gate-1":[1,2,0.05]},"cycle_ends":[4,8],"index_basis":{"Gate-1":{"relative_to":"Cover-1","monotone":true}}`。角进位按局部轴。
- 单向整转 `"turns":{"Knob-1":[3,720]}` 用总装轴 1…3，附 Knob-1_deg 连续累计角与中间点。仅规定总量时不推定各圈等分。区分摆动、整转和从动件进位。
- 装配采样前 `python -B -X utf8 $c stamp design.json use.json Base.SLDPRT Cover.SLDPRT Knob.SLDPRT Gate.SLDPRT`。重复引用按文件或实例传路径，映射逐实例登记。原表含 revision,cad_sha256,case,step,stage，装配加 setup_sha256，单件加 configuration。严禁补签补零。加密点重复 step，保留公共 tick 与通道时标 x_ms 或 x_tick。毫秒采样用同步 sensor_ms，lag_ms 是时长。查原时钟和换算依据。
- gap 用 B 局部轴，点坐标 mm。offset_mm 加 A 相对 B 的有向投影，扣 x_fit_mm 和 x_flex_mm。反向限上界。单件无轨迹时以表中名义偏置为基准。扣损后的 actual 不能代替原生尺寸或实物测量。
- hold、start、return 均列摩擦面数 faces，逐面用 x_mu1、x_normal1_N。后两项加 x_resist_N，return 加 x_drive_N。单面线性 hold 可给正的名义预压量 preload_mm，配 x_rate_N_per_mm、x_mu1、x_fit_mm、x_flex_mm，免填法向力。min、max 需声明 unit 并读 x_单位。
- min、max 载荷以 N、Nmm 记非负幅值，位移、转角、净隙和净回复力有符号。先核力的方向、保留原始反力和换算依据。独立时长与采样时钟分列。
- 仅实物互锁用 exclusive。反推侧推并发时，用 `"joint":"total","components":{"reverse":"u","side":"v"}` 替换锁中的 exclusive。另设同一步生效的两条 max 规则 u、v 和合力规则 `{"id":"total","kind":"resultant","mode":"simultaneous","components":["v","u"],"angle_deg":90,"unit":"N","limit":8,"steps":[4]}`。按方向把反推下限用于 u、侧推下限用于 v，分量列表次序不限。核对真实轴与采样通道。记录同刻的完整分量，勿合并错峰极值。斜交力、混合力和力矩另核，缺依据停。
- 单件 design.json 例 `{"cad_sha256":"填零件指纹","configuration":"Default","source":"service.csv","clip":null}`。配合运动不证摩擦或弹性，核原生研究、反力与事件，禁手推冒充自复位。

## 送验

Windows PowerShell、SolidWorks Interop、ffmpeg、ffprobe。隔离重开，引用同名时用唯一命名的 Pack and Go。

```powershell
python -B -X utf8 $c part R2 block.SLDPRT part_check --spec design.json
python -B -X utf8 $c verify R2 part_check/evidence.json part
python -B -X utf8 $c frames R2 main.SLDASM demo.mp4 2 6.2 10 obs
python -B -X utf8 $c motion R2 main.SLDASM "Study 1" demo.mp4 2 6.2 10 motion --marks obs/marks.json --plan use.json --spec design.json
python -B -X utf8 $c verify R2 motion/evidence.json motion
```

看 frames.png，在 marks.json 填 base、moving 的 Name2 与三处 native_s。points 每帧以 480×270 左上为零，依次标基准件三个不共线棱角与活动件同一实体点，核对原生与视频。用正交固定近景，遮挡、微动、视差或首尾重合就换机位分段。

motion 前重开已保存总装，激活批准配置。保留 study.json、trial.json、视频、标记、截图及原表。

## 试件核验

`scope.json` 在用户确认前写好，`same` 每行为名称、父版值、试件值、父版出处：

```json
{"revision": "R4-T1", "parent_sha256": "<父版 approval_sha256>", "same": [["格口净宽", 13.0, 13.0, "front.svg"], ["格深", 40.0, 40.0, "section.svg"]], "different": ["只保留两格", "新外壁厚 1.6"]}
```

建模和检查后，写 `service.csv`，与成品同一种表、同一个判定程序，列名和采样按[装好后试用](#装好后试用)。每个工况、每步、每个采样时刻各一行，`step` 是 `stage` 在父版 `stages` 中的序号，从 1 起。min、max 判据的列名为 `id_单位`，由程序计算的判据（如保持力、合力）填它的输入列，不填结果。工况和步骤名照抄父版，`revision`、`configuration` 和 `cad_sha256` 用试件自己的。只填退出码为 0 的脚本结果或实测值，应力取最细一档网格中最不利的选定点，脚本原始输出留在旁边。壁厚等不随载荷变化的尺寸逐行重复填写：

```csv
revision,cad_sha256,configuration,case,step,stage,wall_mm,stress_MPa
R4-T1,<T1.SLDPRT 的 SHA-256>,Default,hot,1,load,1.35,8.4
R4-T1,<T1.SLDPRT 的 SHA-256>,Default,cold,1,load,1.35,10.9
```

`trial.json` 指向这张表。只有试件确实不适用的父版判据才在 `na` 写理由，合力与它的分量一起判或一起排除。父版有卡扣加 `no clip`，父版是装配体加 `no motion`。

```json
{
  "parent": "../R4",
  "cad": "T1.SLDPRT",
  "stl": "T1.stl",
  "material": "PETG",
  "scope": "scope.json",
  "configuration": "Default",
  "source": "service.csv",
  "na": {"size": "试件比父版短"},
  "reply": "可以，先打试件"
}
```

```powershell
python -B -X utf8 $c trial R4-T1 trial.json trial_check --signed $approval_sha256 --seen $scope_sha256
python -B -X utf8 $c verify R4-T1 trial_check/evidence.json trial
```

脚本拒绝时按提示补数据、修几何或改走完整流程，不改父版判据。

## 新归档

据原件填写，另附依据。未知写 `待核`。

```text
验收=未验
仿真=未做
实测=失败
```

`python -B -X utf8 $c archive note.md` 只查字段。
