# 核验入口

将 `$SkillDir` 设为本次加载的 SKILL.md 所在目录，核验命令在项目工作目录运行。

```powershell
$c = Join-Path $SkillDir 'scripts/check.py'
```

## 方案确认

每版每方案独立目录。`request.txt` 原样留需求、补充答复与失效史。`proposal.json` 示例如 `{"option":"B","material":"PETG","names":{"销":"Gate-1","导套":"Cover-1"}}`。按原文和工程依据独立填 `criteria.json`，禁从试跑反填。展示后冻结这三份文件与 `review.md`，确认原话由脚本另存 `approval.json`，不得追加到已展示的需求文件。

```powershell
$a = Join-Path (Split-Path $c) approval.py
$review = python -B -X utf8 $a . | ConvertFrom-Json
```

随图展示 `review.md`，逐条核原文、对象、工况、单位、限值、容差和假设。脚本仅识别部分表达。冲突改后重出表，歧义先澄清。

仅收到用户明确答复后，使用主会话转交的展示时摘要 `$seen`（生成表时的 `$review.sha256`）与答复原话 `$reply` 留证。不得用当前重算值替代展示时摘要。禁代签。旧版缺记录须补确认。仅授权建模。

```powershell
python -B -X utf8 $a . --seen $seen --reply $reply
```

## 可打印性

验收前用原生几何和已知工艺能力。方向影响结论时，在同一材料、喷嘴和可用空间下比较。

先核主拉应力跨层的强度依据、支撑可拆性、困料及构建空间。再比较贴床、重心、悬垂、桥跨、表面和高度，记录方向理由及装配到打印坐标的变换。
标出最薄壁、扣根、孔边、槽隙及拟用线宽、层高、成形偏差的依据。将待查连续墙线、间隙和支撑接触的位置交给打印执行者。实测留机器、材料、方向、工艺、预期、实值与失效位置。

## 捏合卡扣

按载荷、公差和层向先定 loads.required.csv，再出 loads.csv 和完整原表。UTF-8 表头

```text
revision,case,scope,metric,unit,bound,limit,column,reduce,min_cycles
revision,cad_sha256,case,metric,actual,unit,bound,limit,source,source_sha256,column,reduce
```

原始采样保留时钟和幅值。通道按指标或指标_单位。捏合用 `left_ms,right_ms,left_N,right_N,pinch_total_N`。独立抗拔容量用 `capacity_N`。曲线用 `force_N` 或 `pullout_N`，`reduce=peak`，`travel_mm` 自锁止起采，`released` 失锁置 1、复锁置 0。判据例 `"pullout":{"limit":30,"min_cycles":2}`。原表带 revision,cad_sha256,case，装配加 instance,configuration。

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

clip 按 Name2 映射回执路径。判据例 `"clip_targets":{"Gate-1":{"tight":{"stress":30,"deflection":0.4,"travel":2,"pinch":18,"engagement":0.2,"pullout":30}}}`。CAD 指纹取 `(Get-FileHash 文件).Hash.ToLower()`。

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
  "strokes":[[2,"Gate-1","Cover-1",1,2,0.05]]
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

- reverse、side 为步号、施推件、轴（±1…3 平移 N，±4…6 旋转 Nmm）、保持规则 id。按障碍和换向定 pitch，另查连续碰撞。进位 `"index":{"Gate-1":[1,2,0.05]},"cycle_ends":[4,8],"index_basis":{"Gate-1":{"relative_to":"Cover-1","monotone":true}}` 按参考件局部轴、有向目标和容差测。strokes 为步号、活动件、参考件、局部轴、相对初态目标与容差 mm。回位也验中途行程。整转 `"turns":{"Knob-1":[3,360]}` 附 Knob-1_deg 连续累计角和中间点。
- 采样前 `python -B -X utf8 $c stamp design.json use.json Base.SLDPRT Cover.SLDPRT Knob.SLDPRT Gate.SLDPRT`。原表带 revision,cad_sha256,case,step,stage，装配加 setup_sha256。禁旧表补签。各通道原时标统一用 x_ms 或 x_tick 和公共 tick。加密点重复 step，gap 同步给 x_measured_mm。x 换规则 id，注明来源，勿补零。
- gap 用 B 局部轴，点坐标 mm。offset_mm 加 A 相对 B 的有向投影，扣 x_fit_mm 和 x_flex_mm。反向限上界。
- hold、start、return 逐面用 x_mu1、x_normal1_N。后两项加 x_resist_N，return 加 x_drive_N。线性预压见 part --help。min、max 读 x_单位。无关项在 na 按 fit、flex、friction 给理由。
- 仅实物互锁用 exclusive。反推侧推并发时锁中用 `"joint":"joint"`。斜交力、混合力和力矩另核，缺依据停。 同时加载时记录同刻的完整分量，勿合并错峰极值。
- 单件 design.json 例 `{"cad_sha256":"填零件指纹","source":"service.csv","clip":null}`。配合运动不证摩擦或弹性，核原生研究、反力与事件，禁手推冒充自复位。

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

## 新归档

据原件填写，另附依据。未知写 `待核`。

```text
验收=未验
仿真=未做
实测=失败
```

`python -B -X utf8 $c archive note.md` 只查字段。
