# 快速开始

## 环境

Python 3.9或更高版本；只使用标准库。项目无需安装依赖、不需要API Key，按仓库目录直接运行。Python 3.9是当前代码兼容下限；如需选择本地环境，可使用CI配置中的较新版本。实际验证范围见 [VALIDATION.json](../VALIDATION.json)。

先确认当前终端所在位置包含 `SKILL.md`、`scripts/` 和本仓库README。Windows可执行 `python --version` 或 `py -3 --version`；macOS/Linux可执行 `python3 --version`。后文统一使用 `python`，可替换成对应命令。

## 运行与输入

```bash
python scripts/note_proof.py --version
python scripts/note_proof.py demo
```

将 [templates/note.json](../templates/note.json) 复制为 `local/my-note.local.json`，修改标题、正文、商品身份和材料。`local/`及`.local.json`已经被Git忽略。默认材料日期按当前系统日期评估；需要可重复结果时显式填写 `as_of`。

```bash
python scripts/note_proof.py audit --input local/my-note.local.json --format json --out output/audit.json --review-request output/review-request.json
```

最小输入可以只有正文：

```json
{"body":"第一步先打开包装。这是我最喜欢的杯子。"}
```

要让商品材料建立明确关联，优先填写 `product.name` 和每份材料的 `subject`。支持完整字段的说明见 [输入输出](input-output.md)。

## 改写与复检

```bash
python scripts/note_proof.py rewrite --input local/my-note.local.json --format json --out output/rewritten.json --state output/session.json
python scripts/note_proof.py recheck --state output/session.json --format markdown --out output/report.md
```

父目录自动创建。`output/report.md`包含原文信号、材料状态、改写和复检结果。仅规则模式下，语义会显示待执行；这不是运行失败，而是尚未完成宿主判断。

完整宿主工作流需要先填写本次 `review-request.json`，按 [接入说明](host-integration.md)执行两阶段语义审查。不要为了得到passed直接将completed改成true。

## 首次体验完整记录

```bash
python examples/replay_recorded_workflow.py --out output/recorded-workflow
```

预期改写正文为：

> 品牌合作｜我花了128元买的甲牌精华，质地清爽，也能保湿。

示例只删除无材料支持的美白主张。它重放历史保存的判断，不连接外部模型，也不代表新的平台审核结果。

## 常见问题

- **找不到文件：** 在仓库根目录运行，路径有空格时加引号。
- **Windows中文输出乱码：** 使用 `python -X utf8`，或在终端设置 `PYTHONUTF8=1`。
- **证据状态总是不足：** 检查主体、属性、数值单位和范围；“报告”一词本身不能证明覆盖。
- **语义结果被拒绝：** 查看 `semantic_review.rejected`，确认指纹、阶段、候选和主张覆盖完全匹配。
- **空改写：** 风险内容被移除后可能没有可发布正文，需作者补充真实信息。
- **退出码0：** 说明命令成功执行，不代表笔记已通过审核。细节见 [CLI手册](cli.md)。
