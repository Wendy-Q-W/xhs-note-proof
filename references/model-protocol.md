# 宿主模型桥接协议

脚本不主动调用模型。宿主在本次任务中阅读真实输入、扫描结果、主张及全部材料后生成JSON；不得用演示预制JSON冒充模型执行。

## 1. 先生成请求

`audit --review-request review-request.json` 生成完整指纹、规则版本、阶段和覆盖清单。请求的 `review.completed=false`，只是待办骨架。模型逐项审查后填为true，写具体 `review.summary`。`fields/candidate_ids/claim_ids/evidence_ids` 必须完整、无重复，与扫描一致。审计阶段为 `original`；复检阶段为 `recheck` 且绑定父指纹。

## 2. judgement：每个候选必须恰好一项

```json
{"candidate_id":"从实际扫描复制","category":"A1","span":"加我微信购买","start":5,"end":11,"disposition":"risk","severity":"high","reason":"否定的是犹豫，后半句仍邀请站外交易","claim_ids":[]}
```

`candidate_id/category/span/start/end` 从候选逐字复制。确认为误报时 `disposition=dismiss` 并说明作用范围或适用例外；仍需处理时用 `risk`。模型可以更正规则误判，程序不会用否定词窗口强行压低模型判断。商业未知的A2最高medium，C类始终low。补出的新风险使用 `candidate_id=null`、真实原文片段和偏移。

## 3. claim_review：每个原子主张必须恰好一项

```json
{"claim_id":"C1","status":"insufficient","evidence_ids":[],"reason":"材料属于另一商品，不能覆盖此项功效"}
```

支持或冲突必须有真实 evidence ID 和 `citations:[{"evidence_id":"E1","quote":"材料中确实存在的原文"}]`。`supported` 还需 `checks` 中 `subject/attribute/quantity/scope/conditions/timeliness` 均为true。不同商品、过期材料、空材料、数值冲突、范围缺失等硬检查不能被模型覆盖为支持。检查值说明本次判断，不是材料真伪验证。

把客观主张改为 `not_applicable` 时增加 `classification_reason` 解释为什么是主观体验或非断言。无材料不能标 `supported` 或 `contradicted`。新主张放入 `new_claims`，含真实 `span/start/end`、`kind/subject/effect`、`status/evidence_ids/reason`，有支持或冲突同样提供引用与维度检查。程序生成MC类ID；新风险可以不绑定该ID，由原文片段说明关系。

## 4. 可选 rewrite

```json
{"rewrite":{"edits":[{"field":"body","start":15,"end":19,"before":"还能美白","after":"","issue_ids":["从实际审计复制"],"reason":"删除缺证功效，保留价格与质地"}]}}
```

字段偏移与全文偏移分开；这些示意数值只适用于对应示例，不得照搬。执行前再次读取有效审计的 issue ID。没有修改需求时可使用空 edits，保持原稿；空 edits 不等于语义已经执行。

## 5. 失败与独立复检

合并采用整次校验后提交；任何错误保留原规则结果，列明拒绝原因。格式合法只证明契约通过，不能证明模型结论正确。无风险文本也须输入绑定、完整覆盖和非空审查说明，单独提交 `judgements:[]` 不会标完成。

改写后先运行 `recheck --review-request`，读取返回的改写审计，生成独立的新JSON。原文语义结果因phase或parent不一致会被拒绝。不得为了出现passed而预先填写完成；模型不可用时明确写规则复检结果与待补事项。
