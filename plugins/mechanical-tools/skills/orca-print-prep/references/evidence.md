# 核验入口

将 `$SkillDir` 设为本次加载的 SKILL.md 所在目录，核验命令在项目工作目录运行。

```powershell
$c = Join-Path $SkillDir 'scripts/check.py'
```

## 网格与改版

只用已有或获准导出的 STL。从图纸、导出设置或实物确认 mm 和比例，同基准比较，旧版可省。

```powershell
$m = Join-Path (Split-Path $c) mesh.py
python -B -X utf8 $m current.stl --previous prior.stl
```

- 单壳 ASCII 或二进制 STL。对照 CAD 尺寸与体积。多壳、接缝或疑似自交回源核实。脚本不测自交、最小壁厚、材料或强度。
- `up` 指朝上的原坐标轴。贴床按共面面积，悬垂按偏离竖直向下超过 45° 的非贴床面面积。仅供筛查，不能代替桥接、支撑、附着力和层向复核，勿自动换向。
- `change` 为本版减旧版。`changed_triangle_bounds_mm` 会受重划网格或刚体变换影响。用同基准截面或 CAD 特征复测槽宽、孔距等接口，勿把面片范围当改动量。

## 切片

按[打印参数](print.md#打印参数)和[独立语义复核](semantic.md)准备计划。已有内嵌走线的单盘工程用 `inspect`，另建目录离线核验。

```powershell
python -B -X utf8 $c print-plan review
python -B -X utf8 $c paths R2 existing.3mf 1 preview --plan review
python -B -X utf8 $c verify R2 preview/evidence.json paths --plate 1
```

多盘编辑或 MCP 分离导出用下例。只核整单时，逐盘运行 `paths --all-plates` 和 `verify`，各用新目录。

```powershell
python -B -X utf8 $c print-plan reviewed-edit
python -B -X utf8 $c copy R2 incoming.3mf 3 isolated
# project_open(isolated/work.3mf) → project_save(planned.3mf)
python -B -X utf8 $c copy R2 planned.3mf 3 approved
$i = (Get-Content -Raw approved/evidence.json | ConvertFrom-Json).mcp_plate
# plate_slice(plates=$i, preview=true) → plate_slice.json
# project_export(format=sliced_3mf, plates=$i) → final.gcode.3mf
# project_save → final.3mf
python -B -X utf8 $c paths R2 final.3mf 3 preview --plan reviewed-edit --mcp final.gcode.3mf plate_slice.json --baseline isolated/evidence.json --approved approved/evidence.json --layers 8 12
python -B -X utf8 $c verify R2 preview/evidence.json paths --plate 3
```

`copy` 留基线，`--approved` 留切前布局，不代替用户授权。计划和原件留在原位。旧回执需原始证据及已审计划才能重验，缺证停止。

`orca.py` 单独读取只核元数据和基础挤出。备用本机切片用 `orca.py --ad5m NEW_DIR --plan FOLDER --material PETG --walls 4 Base.stl`。另核有效预设及切后读回值，再跑 paths 和 verify。

- 区分单盘 single、整单 whole 与有原件基线的指定盘 selective。按原话复核范围。preserved 只表示保留，未对该盘重切或逐层复核。
- 另查工程能否完整重开和编辑、对象数量与材料槽、真实姿态和层向。同包络不能证明几何相同。首层足迹、中心线高度与局部密度不能证明支撑、粘附和强度。改空移速度要在有实际空移的盘复核。
- 工程参数和 G-code 尾注一致不能证明实际速度、温度或支撑效果。按件逐层看连续性及局部覆盖。

- 非标准排盘、歧义重叠、偏心、负体、镜像、缩放、未知类别、多材料、raft、尖端超差、超包络支撑或 brim 以及不支持的指令，均回 Orca 专项复核。不能取得脚本回执时只交核查记录和缺口，勿标记自动核验通过。
- 局部覆盖有变更时保留对应的分离切片文件。逐盘核对层设置、暂停和共享附件。核实际喷嘴、耗材与机型。未声明的信息不得代填。

- `snapshot.extrusion` 只计分层后有 XY 位移的正向挤出中心线。另核局部半线宽、裙边、禁区及真实机型。
- 外部构建项、逐件顺序打印、螺旋模式、超界裙边、层高上下限不明或取零时回 Orca 实核。核对孔槽、内部结构、修改体作用区、逐件逐层墙数与填充。
- 启动、停靠、抬 Z、回抽擦拭、E 和 F、温控、缺失尾注及多值设置另核。确认真实层高、遗漏附件、对象重编号与暂停归属。仅信任来源可核的回执，轨迹变化不能证明已经重切。
- 首层前清嘴与模型疑似重叠或标记异常须回 Orca 查验，不改层头掩盖异常。
- 启动清嘴、空移、回零、宏语义和温度安全另核。缺显式回零时查机型启动流程，勿擅加指令。
