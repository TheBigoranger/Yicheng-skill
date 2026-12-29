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

已有内嵌走线的单盘工程，另建目录离线核验。

```powershell
python -B -X utf8 $c paths R2 existing.3mf 1 preview
python -B -X utf8 $c verify R2 preview/evidence.json paths --plate 1
```

多盘编辑或 MCP 分离导出用下例。只核整单时，逐盘运行 `paths --all-plates` 和 `verify`，各用新目录。

```powershell
python -B -X utf8 $c copy R2 incoming.3mf 3 isolated
# project_open(isolated/work.3mf) → project_save(planned.3mf)
python -B -X utf8 $c copy R2 planned.3mf 3 approved
$i = (Get-Content -Raw approved/evidence.json | ConvertFrom-Json).mcp_plate
# plate_slice(plates=$i, preview=true) → plate_slice.json
# project_export(format=sliced_3mf, plates=$i) → final.gcode.3mf
# project_save → final.3mf
python -B -X utf8 $c paths R2 final.3mf 3 preview --mcp final.gcode.3mf plate_slice.json --baseline isolated/evidence.json --approved approved/evidence.json --layers 8 12
python -B -X utf8 $c verify R2 preview/evidence.json paths --plate 3
```

`orca.py` 单独读取只核元数据和基础挤出。旧回执用原件重跑核验，无需为此复切。

- `snapshot.extrusion` 只计分层后有 XY 位移的正向挤出中心线。另核局部半线宽、裙边、禁区及真实机型。
- 启动清嘴、空移、回零、宏语义和温度安全另核。缺显式回零时查机型启动流程，勿擅加指令。
