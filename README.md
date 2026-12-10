<p align="center"><img src="assets/brand.svg" alt="种草有据 · xhs-note-proof" width="920"></p>

# 种草有据 · xhs-note-proof

**内容电商笔记审校、商品主张与材料核对、局部保真改写和独立复检。**

面向小红书商家、品牌和创作者，帮助发布前回答：哪些表达需要处理、材料支持哪些卖点、怎样保留真实细节修改，以及改完还有什么待确认。

Python 3.9+ · 零第三方运行依赖 · 文件式宿主模型桥接 · MIT · 版本 1.1.0

[English](README.en.md) · [快速开始](docs/getting-started.md) · [命令行](docs/cli.md) · [宿主接入](docs/host-integration.md) · [上传 GitHub](docs/github-upload.md)

## 产品能力

|能力|具体行为|
|---|---|
|表达审校|提示站外交易引导、夸大承诺与专业表达信号，结合语境判断|
|材料匹配|逐项核对商品主体、属性、数值单位、范围、条件和时效|
|保真改写|保护价格、规格、作者体验及合作声明，优先做局部修改|
|可解释结果|输出原文片段、主张材料表、规则来源、修改原因与补证清单|
|独立复检|对改写版重新扫描和审查，绑定新输入及父版本指纹|

三层六类检查：**A1 交易引导、A2 夸大承诺；B1 主张材料、B2 专业表达；C1 叙事、C2 模板表达。** C 类为质量建议，保留作者是否采用的决定权。

## 可以解决什么问题

|输入情形|预期处理|
|---|---|
|甲牌精华的美白卖点引用乙牌报告|标记材料主体不符，不能相互背书|
|原文10毫克，材料10克|识别数值单位冲突|
|“美白且保湿”，材料只支持保湿|分开核对，美白仍缺证|
|“我花了128元买的面霜质地清爽还能美白”|缺少美白材料时局部删除，保留价格与质地|
|“第一步先打开包装”“我最喜欢的杯子”|保留正常序号与个人偏好|
|“不要犹豫，加我微信购买课程”|区分否定的作用对象，仍提示交易引导|

以上是项目回归场景，完整案例与验证范围见 [测试说明](docs/validation.md)。

## 三分钟运行

下载或克隆仓库后，在包含本 README 的根目录运行。Windows 可用 `python` 或 `py -3`；macOS/Linux 可用 `python3`。无需 `pip install`，本项目按目录直接运行。

```bash
# 查看版本
python scripts/note_proof.py --version

# 运行六个合成演示案例
python scripts/note_proof.py demo

# 审校示例笔记
python scripts/note_proof.py audit --input templates/note.json --format brief

# 生成局部改写、JSON结果与会话状态
python scripts/note_proof.py rewrite --input templates/note.json --format json --out output/result.json --state output/session.json

# 查看复检结果
python scripts/note_proof.py recheck --state output/session.json --format markdown --out output/report.md
```

直接执行这些命令完成规则扫描、材料初步匹配和确定性改写。完整语义判断由支持文件读写及命令执行的宿主模型完成；未执行时结果明确显示 `semantic_review.status=pending`。脚本没有内置模型 API、密钥或联网调用。

要复现一条已记录的完整流程：

```bash
python examples/replay_recorded_workflow.py
```

它读取合成笔记及 **2026-11-29 已保存的宿主审查记录**，生成 `output/recorded-workflow/result.json` 和报告。它验证桥接与复检可重复运行，本次不调用模型。可直接查看[样例报告](docs/validation/recorded-report.md)。

## 作为 Agent Skill 使用

将包含 [SKILL.md](SKILL.md) 的本目录作为 Skill 交给支持目录式技能的宿主。若需要较小的分发包，可执行：

```bash
python tools/project.py bundle
```

产物在 `dist/`，包含单一 `xhs-note-proof/` 根目录及对应 SHA-256 清单。导出内容由代码明确列出，避免打包本地笔记和运行输出。具体导入入口取决于宿主产品；本仓库不声称已完成所有宿主的实机验收。

自然语言使用示例：

> 用种草有据检查这篇商单笔记。商品是甲牌精华，请保留价格、质地清爽和品牌合作声明，核对材料能否支持功效；需要修改时解释每一处原因，并重新复检。

接入步骤、JSON协议与独立语义复检见 [宿主集成](docs/host-integration.md) 和 [模型协议](references/model-protocol.md)。

## 工作原理

```mermaid
flowchart LR
  A[笔记与商品材料] --> B[规则扫描与原子主张]
  B --> C[材料匹配]
  C --> D[宿主语义审查]
  D --> E[局部改写与事实保护]
  E --> F[改写版独立复检]
  F --> G[报告与待确认项]
```

扫描、语义、材料和复检分别记录。**规则检查通过时，语义可能仍待执行。** `supported` 只表示所提供材料内容支持记录范围的主张，不证明材料真实、完整或权威。

## 仓库内容

```text
.
├── SKILL.md                  宿主技能入口
├── scripts/                  CLI、审校、材料匹配、改写、报告
├── references/               规则库、来源与业务判断指南
├── templates/                笔记输入模板
├── examples/                 合成案例、记录流程与复现脚本
├── tests/                    行为回归与项目交付检查
├── tools/                    源码检查与通用Skill导出
├── docs/                     使用、架构、开发、验证与上传指南
├── .github/                  CI、Issue及PR模板
├── VALIDATION.json           本次本地验证结果
└── LICENSE                   MIT许可证
```

## 验证与开发

```bash
python tools/project.py check
python -m unittest discover -s tests -p "test_*.py"
python examples/replay_recorded_workflow.py
```

[CI](.github/workflows/ci.yml) 配置了 Linux、Windows、macOS 和多个 Python 版本，实际云端结果须在仓库上传后查看。当前本地结果见 [VALIDATION.json](VALIDATION.json)，历史行为基线和宿主记录保存在 [docs/validation](docs/validation)。没有用本地检查冒充 GitHub Actions 通过。

开发方法见 [开发指南](docs/development.md)，欢迎按 [贡献说明](CONTRIBUTING.md) 提交最小复现、覆盖案例、来源更新和集成改进。

## 规则来源与能力范围

规则库保存官方来源链接、核对日期、版本和适用方向。现有来源最后核对于 **2026-11-29**；来源核对不等于具体笔记已构成违规，A1 平台规则原文仍保持待核实。详情见 [来源说明](references/sources.md)。

本项目审查已读取的文本和用户材料。图片、PDF与视频需宿主先转为有来源的文本；材料真伪、产品备案、作者资质、平台审核和推荐机制未独立验证。不预测限流、封号或审核通过率，不替代法定审查与专业意见。

## 更多文档

- [快速开始](docs/getting-started.md)：本地运行及首份报告。
- [输入输出契约](docs/input-output.md)：字段、枚举、偏移与状态。
- [CLI手册](docs/cli.md)：子命令、参数与退出码。
- [系统架构](docs/architecture.md)：模块职责和数据链路。
- [验证说明](docs/validation.md)：测试、记录复现与已知限制。
- [GitHub上传指南](docs/github-upload.md)：手动上传、隐藏文件和仓库设置。
- [产品介绍](docs/product-description.md)：可用于仓库 About 与作品介绍。
- [后续规划](docs/roadmap.md)：待验证及拟改进方向。

## 许可证

本项目自有代码与文档采用 [MIT许可证](LICENSE)。所引用的第三方规范及资料权利归原权利人，详见 [NOTICE](NOTICE.md)。
