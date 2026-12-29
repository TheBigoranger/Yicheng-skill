# Yicheng Skills

一个仓库，三个可独立安装的插件。五个技能共用同一份源码。仓库为私有时，先确保当前终端可以读取 `TheBigoranger/Yicheng-skill`。

| 插件 | 技能 | 用途 |
| --- | --- | --- |
| [lecture-tools](plugins/lecture-tools/skills/lecpdf-to-ada-tex/SKILL.md) | `lecpdf-to-ada-tex` | 将讲义 PDF 重建为可编辑、有结构标签的 LuaLaTeX，保留数学推导和图示 |
| [mechanical-tools](plugins/mechanical-tools/skills/) | [solidworks-design](plugins/mechanical-tools/skills/solidworks-design/SKILL.md)、[orca-print-prep](plugins/mechanical-tools/skills/orca-print-prep/SKILL.md)、[solidworks-to-orca](plugins/mechanical-tools/skills/solidworks-to-orca/SKILL.md) | 机械方案、建模验证、设计验收和切片预览 |
| [shopping-tools](plugins/shopping-tools/skills/price-hunt/SKILL.md) | `price-hunt` | 核对同款、库存、优惠、配送和到手价 |

## 按宿主安装

每组命令都可以只执行需要的插件安装行。同一宿主若已有同名独立技能，先确认调用的是所需版本。升级旧讲义安装时，原目录 `lecpdf-to-ada-tex/` 已移至 `plugins/lecture-tools/skills/lecpdf-to-ada-tex/`，技能名不变。

### Codex

```sh
codex plugin marketplace add TheBigoranger/Yicheng-skill
codex plugin add lecture-tools@yicheng-skill
codex plugin add mechanical-tools@yicheng-skill
codex plugin add shopping-tools@yicheng-skill
```

### Claude Code

```sh
claude plugin marketplace add TheBigoranger/Yicheng-skill
claude plugin install lecture-tools@yicheng-skill
claude plugin install mechanical-tools@yicheng-skill
claude plugin install shopping-tools@yicheng-skill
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
```

**Cursor** 的插件目录由 [Marketplace 清单](.cursor-plugin/marketplace.json) 定义。若客户端没有接入私有 Marketplace，可把所选插件 `skills/` 内的技能文件夹完整复制到目标项目的 `.cursor/skills/`。**Antigravity IDE** 对应路径为 `.agents/skills/`。机械插件的三个技能应保持同级，复制时避免覆盖已有同名目录。更新手动安装的副本时一并更新脚本和资料。

[Codex 插件](https://developers.openai.com/plugins/build/plugins) · [Claude Code Marketplace](https://code.claude.com/docs/en/plugins/create-marketplace) · [Cursor 官方模板](https://github.com/cursor/plugin-template) · [Antigravity 技能](https://antigravity.google/docs/skills/)

## 运行条件

- **讲义**需要 Python 3.10+、PyMuPDF 和支持 tagging、LuaMML、unicode-math、TikZ 的 LuaLaTeX。检查结果仍需人工核对阅读顺序和语义。仓库里的 `.cursor/skills/verify-lecpdf` 仅供维护者回归测试，未随插件安装。
- **机械**的检索、网格及走线检查使用 Python 标准库。设计和打印工作流需要宿主能创建不继承对话的独立任务。原生建模、运动和仿真需要 Windows 上相应的 SolidWorks、Interop、PowerShell 及所需模块，动画检查还用到 FFmpeg 和 FFprobe。OrcaSlicer MCP 及其官方技能需单独配置。离线 `--ad5m` 构建仅适用于匹配的 Adventurer 5M 预设，可用 `ORCASLICER_EXE` 指向程序绝对路径。预览流程不下发打印任务。
- **比价**需要实时商品来源。地区和邮编取自当前用户提供的信息。试券取决于渠道权限和可恢复的隔离购物车。

### 内置机械参考库

在本地打开 [结构图鉴](plugins/mechanical-tools/skills/solidworks-design/library/atlas/index.html)。共 219 张卡片、3,394 个 STEMFIE 规格、348 张规格预览和 65 张尺寸表。检索完全离线。以下命令在仓库根目录执行，只有最后一条需要在缓存未命中时访问官网。

```sh
python plugins/mechanical-tools/skills/solidworks-design/scripts/search.py "凸轮快锁" --limit 3
python plugins/mechanical-tools/skills/solidworks-design/scripts/search.py SPN-NUT-0022 --json
python plugins/mechanical-tools/skills/solidworks-design/scripts/search.py --fetch p34-003.step --json
```

同一料号可能有多个规格，下载时选用结果中的唯一文件名。419 份原件有历史 SHA-256，其余只核基础格式。网页按钮直达原站，脚本可自动解压 stpZ。模型缓存位于用户的 `mechanical-atlas/STEMFIE` 缓存目录，优先使用 `LOCALAPPDATA`，其次使用 `XDG_CACHE_HOME` 或 `~/.cache`。包围盒只反映网格在文件坐标系中的外形范围，STL 按毫米解释。

完整的私人结构库可以通过 `--library DIR` 或 `SOLIDWORKS_LIBRARY` 指定，命令行路径优先。个人项目、试验记录和缓存放在本仓库之外。[资料来源与许可](plugins/mechanical-tools/skills/solidworks-design/library/atlas/sources.md)

## 维护检查

```sh
python -B check.py
python -B -m unittest discover -s plugins/mechanical-tools/skills/solidworks-design/scripts
python -B -m unittest discover -s plugins/mechanical-tools/skills/orca-print-prep/scripts
python -B .cursor/skills/verify-lecpdf/check.py
```

讲义回归使用合成输入，输出写入被 Git 忽略的 `proofs/`。MiKTeX 需要额外的本地包时可配置 `LECTURE_TEXMF`。
