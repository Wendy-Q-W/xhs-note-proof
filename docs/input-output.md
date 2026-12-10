# 输入输出契约

## 笔记输入

|字段|类型|要求与默认值|
|---|---|---|
|`title`、`body`|字符串|至少一项非空|
|`tags`|字符串数组|默认空数组|
|`product`|对象|建议填写name，可含model、aliases、scope、category|
|`commercial_relation`|字符串枚举|默认unknown|
|`vertical`|字符串|默认unknown，记录商品垂类|
|`content_type`|字符串|默认unknown|
|`evidence`|对象数组|最多100份，文本总长度不超过500000字符|
|`as_of`|YYYY-MM-DD字符串|默认系统日期，用于材料有效期判断|

商业属性枚举：`ad`、`sponsored`、`paid_partnership`、`brand_own`、`gifted`、`affiliate`、`suspected`、`none`、`unknown`。

每份材料含唯一 `id` 和字符串 `content`，建议填写 `subject`、`source`、`date`；还可包含 `url`、`publisher`、`valid_until`、`scope`、`conditions`、`type`。材料主体应明确，不同型号或别名由输入显式说明。完整模板见 [note.json](../templates/note.json)。

正文超过20000字符时仅检查前20000字符，并标记部分完成；应拆分后重跑。别把截断结果用于宣称全文已审查。

## 审计输出

CLI的JSON结果最外层包含 `audit`，改写命令还包含 `rewrite`。

|字段|用途|
|---|---|
|`audit.input`|本次规范化输入与材料快照|
|`input_fingerprint`|绑定文本、商品、材料、商业属性及日期|
|`text_fingerprint`|文本版本标识|
|`ruleset_version`、`ruleset`|当次规则版本与快照|
|`fields`、`text`|全文及各字段区间|
|`issues`|原文片段、偏移、等级、类别、原因与规则引用|
|`claims`|原子主张、材料状态和匹配检查|
|`semantic_review`|当前语义完成、待执行或拒绝原因|
|`next_actions`|补证和需确认事项|

`audit_status`为`partial/needs_material/complete`；它与风险等级分别读取。`overall_risk=low`不等于完整审查通过，尤其要查看`semantic_review.status`。

## 片段偏移

全文按非空字段依次拼接：标题、换行、正文、换行、空格连接的标签。偏移采用Python字符索引，区间`[start,end)`。风险和主张偏移基于全文；模型`rewrite.edits`的偏移基于对应字段。带emoji时不要直接用JavaScript UTF-16索引代替Python字符偏移。

## 材料四态

- `supported`：材料内容支持记录范围内的主张，未独立验证材料真伪。
- `insufficient`：材料缺失、无关、范围不足或身份未确认，不等于主张虚假。
- `contradicted`：同一主体相关材料与主张明确不一致。
- `not_applicable`：主观体验或作者自述细节按无需材料核验处理，仍需保留原文。

## 改写及复检

`rewrite`含`revised`、`text`、`edits`、`diff`、`mode`、`rejected_model_proposal`和`recheck`。

|状态|含义|
|---|---|
|`rule_check_status=passed`|规则与确定性保护检查未发现待处理项|
|`status=needs_confirmation`|语义未执行、残留中风险、材料缺口或空正文等|
|`status=failed`|保护事实变化、新增事实、未解决高风险等|
|`status=passed`|规则和独立语义均完成，本次范围内未发现待处理项|

复检绑定`phase=recheck`和`parent_fingerprint`；原文语义JSON不能作为改写版独立判断。会话状态带一致性摘要，用于发现内容被修改或混用；它不是带密钥的数字签名，也不承担防恶意篡改认证功能。
