# 种草有据｜内容电商笔记审校与保真改写

Skill标识：`xhs-note-proof`。Python 3.9+标准库，按目录运行，无第三方运行依赖。

核对笔记中的商品主张与用户材料，提示表达和证据缺口，保留价格、规格、真实体验与合作信息，按需生成局部改写及独立复检。

```bash
python scripts/note_proof.py --version
python scripts/note_proof.py demo
python scripts/note_proof.py audit --input templates/note.json --format brief
python scripts/note_proof.py rewrite --input templates/note.json --state output/session.json --format json --out output/rewritten.json
python scripts/note_proof.py recheck --state output/session.json --format brief
python tests/test_regression.py
```

以上直接执行为规则与材料初步检查。完整宿主语义及独立复检流程见SKILL.md；模型协议见references/model-protocol.md。没有宿主判断时明确显示语义待执行，不能把规则通过解释为平台通过。

材料内容匹配不验证材料真伪、产品备案或作者资质。图片及文档先由宿主读取，不预测限流或审核通过率。项目自有代码和文档采用MIT许可证，第三方来源权利归各自权利人。
