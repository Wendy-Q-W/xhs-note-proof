# 命令行手册

入口：`python scripts/note_proof.py`，支持 `--help`、`--version`。也可从仓库根目录使用 `python -m scripts.note_proof`。

## 子命令

|命令|作用|
|---|---|
|`audit`|原文规则扫描、材料匹配及可选宿主语义合并|
|`rewrite`|审计后执行局部改写与规则复检|
|`recheck`|读取既有改写，重新复检并可合并独立语义结果|
|`demo`|运行六个随包合成案例|
|`validate`|校验结果JSON的结构、引用、片段与输入指纹|

`audit/rewrite/recheck`共同参数：

|参数|含义|
|---|---|
|`--input`|JSON文件。audit/rewrite输入笔记；recheck输入此前包含audit和rewrite的结果|
|`--state`|保存或读取会话状态，自动创建父目录|
|`--model-output`|本阶段宿主语义JSON；原文与复检不能混用|
|`--recheck-model-output`|rewrite可选：已生成的改写版本的独立语义JSON|
|`--review-request`|写出当前阶段语义待办骨架|
|`--format`|`brief`、`markdown`、`json`；默认brief|
|`--out`|结果文件，不指定时输出到标准输出|

文件输入支持UTF-8及UTF-8 BOM。路径按当前工作目录解析；本地规则资源按脚本位置解析。暂不提供stdin输入、HTTP服务或批量API。

## 示例

```bash
python scripts/note_proof.py audit --input templates/note.json --format markdown
python scripts/note_proof.py audit --input templates/note.json --review-request output/request.json --format json --out output/audit.json
python scripts/note_proof.py rewrite --input templates/note.json --state output/session.json --format json --out output/rewritten.json
python scripts/note_proof.py recheck --state output/session.json --review-request output/recheck-request.json --format json --out output/pending.json
python scripts/note_proof.py validate --input output/rewritten.json
```

## 退出码与判断状态

|退出码|含义|
|---|---|
|0|命令完成；结果仍可能有高风险、缺证或语义待执行|
|1|`validate`发现输出契约错误|
|2|输入、文件、JSON或状态格式错误|

语义文件契约被拒绝时，审计保留规则结果，命令仍可能正常完成；需要读取 `semantic_review.status` 和 `rejected`。自动化集成不要只看退出码，应检查目标语义及复检状态。

## 项目工具

```bash
python tools/project.py check
python tools/project.py bundle --out dist
python examples/replay_recorded_workflow.py --out output/recorded-workflow
```

`check`检查代码语法、JSON、Markdown本地链接、版本和规则来源引用。`bundle`输出一个通用Skill ZIP及SHA-256清单，内容采用显式白名单。记录复现脚本不调用模型。
