# Yicheng Skills

一个仓库，四个可独立安装的插件。六个技能共用同一份源码。仓库为私有时，先确保当前终端可以读取 `TheBigoranger/Yicheng-skill`。

| 插件 | 技能 | 用途 |
| --- | --- | --- |
| [lecture-tools](plugins/lecture-tools/skills/lecpdf-to-ada-tex/SKILL.md) | `lecpdf-to-ada-tex` | 将讲义 PDF 重建为可编辑、有结构标签的 LuaLaTeX，保留数学推导和图示 |
| [mechanical-tools](plugins/mechanical-tools/skills/) | [solidworks-design](plugins/mechanical-tools/skills/solidworks-design/SKILL.md)、[orca-print-prep](plugins/mechanical-tools/skills/orca-print-prep/SKILL.md)、[solidworks-to-orca](plugins/mechanical-tools/skills/solidworks-to-orca/SKILL.md) | 机械方案与打印计划的独立复核、建模验证、设计验收和切片预览 |
| [shopping-tools](plugins/shopping-tools/skills/price-hunt/SKILL.md) | `price-hunt` | 核对同款、库存、优惠、配送和到手价 |
| [publishing-tools](plugins/publishing-tools/skills/publish-3d-model/SKILL.md) | `publish-3d-model` | 将 3D 建模项目整理成预览，经确认后发布到 Printables 和个人网站 |

## 按宿主安装

每组命令都可以只执行需要的插件安装行。同一宿主若已有同名独立技能，先确认调用的是所需版本。升级旧讲义安装时，原目录 `lecpdf-to-ada-tex/` 已移至 `plugins/lecture-tools/skills/lecpdf-to-ada-tex/`，技能名不变。

### Codex

```sh
codex plugin marketplace add TheBigoranger/Yicheng-skill
codex plugin add lecture-tools@yicheng-skill
codex plugin add mechanical-tools@yicheng-skill
codex plugin add shopping-tools@yicheng-skill
codex plugin add publishing-tools@yicheng-skill
```

### Claude Code

```sh
claude plugin marketplace add TheBigoranger/Yicheng-skill
claude plugin install lecture-tools@yicheng-skill
claude plugin install mechanical-tools@yicheng-skill
claude plugin install shopping-tools@yicheng-skill
claude plugin install publishing-tools@yicheng-skill
```

### Cursor 和 Antigravity

使用已有仓库副本，或先在终端克隆。私有仓库也可以使用已登录的 GitHub CLI 执行 `gh repo clone TheBigoranger/Yicheng-skill`。

```sh
git clone https://github.com/TheBigoranger/Yicheng-skill.git
cd Yicheng-skill
```

**Antigravity CLI** 从仓库根目录安装所需插件。

```sh
agy plugin install ./plugins/lecture-tools
agy plugin install ./plugins/mechanical-tools
agy plugin install ./plugins/shopping-tools
agy plugin install ./plugins/publishing-tools
```

**Cursor** 的插件目录由 [Marketplace 清单](.cursor-plugin/marketplace.json) 定义。若客户端没有接入私有 Marketplace，可把所选插件 `skills/` 内的技能文件夹完整复制到目标项目的 `.cursor/skills/`。**Antigravity IDE** 对应路径为 `.agents/skills/`。机械插件的三个技能应保持同级，复制时避免覆盖已有同名目录。更新手动安装的副本时一并更新脚本和资料。

[Codex 插件](https://developers.openai.com/plugins/build/plugins) · [Claude Code Marketplace](https://code.claude.com/docs/en/plugins/create-marketplace) · [Cursor 官方模板](https://github.com/cursor/plugin-template) · [Antigravity 技能](https://antigravity.google/docs/skills/)

## 运行条件

- **讲义**需要 Python 3.10+、PyMuPDF 和支持 tagging、LuaMML、unicode-math、TikZ 的 LuaLaTeX。检查结果仍需人工核对阅读顺序和语义。仓库里的 `.cursor/skills/verify-lecpdf` 仅供维护者回归测试，未随插件安装。
- **机械**的检索、网格及走线检查使用 Python 标准库。设计和打印工作流需要宿主能创建不继承对话的独立任务。原生建模、运动和仿真需要 Windows 上相应的 SolidWorks、Interop、PowerShell 及所需模块，动画检查还用到 FFmpeg 和 FFprobe。OrcaSlicer MCP 及其官方技能需单独配置。离线 `--ad5m` 构建仅适用于匹配的 Adventurer 5M 预设，可用 `ORCASLICER_EXE` 指向程序绝对路径。预览流程不下发打印任务。
- **比价**需要实时商品来源。地区和邮编取自当前用户提供的信息。试券取决于渠道权限和可恢复的隔离购物车。
- **模型发布**需要 Windows、SolidWorks、uv、Node.js、Git、SSH、`humanizer` 技能，以及已登录 Printables 的 Claude in Chrome。网站仓库、树莓派主机和隐私词写在技能的 `config.json`，仅适用于仓库所有者的环境。

### Mechanical Tools 2.0.0

三个机械技能一起升级。由 LLM 将原话整理成参数，另一位全新隔离的审查者对照原始需求逐项核实。主会话核对真实任务和摘要，通过后另派执行者。Python 校验结构、文件和工程数值。宿主无法隔离时，保留只读检查，停止需要独立复核的操作。

- [机械设计](plugins/mechanical-tools/skills/solidworks-design/references/evidence.md)先复核再出卡。签认需同时提交 `--seen`、`--approve-option` 和 `--reply`。签认仅允许建模，打印导出另需本版成品验收和用户授权。
- [打印准备](plugins/mechanical-tools/skills/orca-print-prep/references/print.md)用 `check.py print-plan FOLDER` 预检。生成走线回执和备用 `--ad5m` 构建均需 `--plan FOLDER`。旧版没有独立复核的自制件须回到设计阶段重新核验，已有文件仍可只读检查。
- [交接校验](plugins/mechanical-tools/skills/solidworks-design/references/semantic.md)使用主会话原存的摘要和任务标识。旧接口的脚本仍位于 `solidworks-to-orca/scripts`，同样适用新的必需参数。

### 内置机械参考库

[离线图鉴](plugins/mechanical-tools/skills/solidworks-design/library/atlas/index.html)内置于 solidworks-design。219 张结构卡都有预览，共 500 张图，其中 348 张对应 STEMFIE 规格。3,394 个 STEMFIE 规格可查型号表，另有 65 张标准件尺寸表。部分规格只有数据和原站链接。[选型指南](plugins/mechanical-tools/skills/solidworks-design/library/atlas/selection.md)保留锁扣与榫卯的移植要点。

在仓库根目录运行。检索离线完成，仅 `--fetch` 在缓存未命中时联网。

```sh
cd plugins/mechanical-tools/skills/solidworks-design
python scripts/search.py "凸轮快锁" --limit 3
python scripts/search.py SPN-NUT-0022 --json
python scripts/search.py --fetch p34-003.step --json
python scripts/search.py --fetch draw --json
python scripts/search.py --fetch snap_pin --render --json
```

- STEMFIE 使用结果中的唯一文件名。419 份原件有历史 SHA-256，其余仅校验基础格式。脚本自动解压 stpZ。网格包围盒只反映文件坐标系下的外形范围，STL 按毫米解释。
- 另外 152 张卡中，150 张有上游下载入口，含 4 张仅提供运动 GIF 的机构卡。2 张厂商卡链接规格书。网页直达原站，脚本按卡片编号取回固定版本的上游包，按 SHA-256 校验所选文件和必要的共享源码。缓存位于 `LOCALAPPDATA`、`XDG_CACHE_HOME` 或 `~/.cache` 下的 `mechanical-atlas`，优先级依次降低。
- 24 个 BOSL2 示例使用内置参数和上游源码。`--fetch snap_pin` 准备源码，加 `--render` 才在本机生成 STL。请安装 OpenSCAD 并加入 PATH，或用 `OPENSCAD_EXE` 指向可执行文件绝对路径。输出包含三角面数和原始文件比对结果，面顺序可能影响哈希。

### 私人记录

笔记和试件单独存放在仓库外。目录结构为 `功能/修订/note.md`，同目录放 `preview.png`。指定 `--notes DIR` 或 `SOLIDWORKS_NOTES` 即可与图鉴一起检索，`--no-notes` 可排除私人记录。也可在 `APPDATA`、`XDG_CONFIG_HOME` 或 `~/.config` 下的 `mechanical-atlas/config.json` 设置 `notes` 和可选的 `openscad` 绝对路径。命令行优先于环境变量，环境变量优先于配置。旧版完整图鉴仍可用 `--library DIR` 或 `SOLIDWORKS_LIBRARY` 指定。

**保持仓库私有。** 图鉴含第三方预览，部分来源限非商业使用或未注明再分发授权。公开或另行分享前请核对[来源和许可](plugins/mechanical-tools/skills/solidworks-design/library/atlas/sources.md)。

## 维护检查

```sh
python -B check.py
python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-design/scripts
python -B -m unittest discover -s plugins/mechanical-tools/skills/orca-print-prep/scripts
python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-to-orca/scripts
python -B .cursor/skills/verify-lecpdf/check.py
```

讲义回归使用合成输入，输出写入被 Git 忽略的 `proofs/`。MiKTeX 需要额外的本地包时可配置 `LECTURE_TEXMF`。
