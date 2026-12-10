"""User-facing rendering and structural validation."""
from common import RISK, STATES, digest, document

ZH = {"high": "高", "medium": "中", "low": "低", "supported": "材料支持", "insufficient": "证据不足", "contradicted": "材料冲突", "not_applicable": "无需材料核验", "pending": "待执行", "complete": "已完成", "rejected": "未通过校验", "passed": "通过", "failed": "未通过", "needs_confirmation": "待确认", "partial": "部分完成"}

def validate(result):
    errors = []
    audit = result.get("audit", result)
    if not isinstance(audit, dict):
        return ["audit必须为对象"]
    for key in ("input", "input_fingerprint", "ruleset_version", "issues", "claims", "semantic_review", "text", "fields"):
        if key not in audit:
            errors.append("缺少:" + key)
    if errors:
        return errors
    if document(audit["input"])[0] != audit["text"]:
        errors.append("全文与输入不一致")
    if digest(audit["input"]) != audit["input_fingerprint"]:
        errors.append("输入与审计指纹不一致")
    ids = set()
    for item in audit["issues"] + audit["claims"]:
        if item["id"] in ids:
            errors.append("重复id:" + item["id"])
        ids.add(item["id"])
        if audit["text"][item["start"]:item["end"]] != item["span"]:
            errors.append("片段偏移不一致:" + item["id"])
    claim_ids = {c["id"] for c in audit["claims"]}
    for issue in audit["issues"]:
        if issue["severity"] not in RISK or issue["category"] not in ("A1", "A2", "B1", "B2", "C1", "C2"):
            errors.append("非法风险枚举")
        if any(c not in claim_ids for c in issue["claim_ids"]):
            errors.append("主张引用不存在")
        if issue["category"].startswith("C") and issue["severity"] != "low":
            errors.append("质量建议等级错误")
    for claim in audit["claims"]:
        if claim["status"] not in STATES:
            errors.append("非法证据枚举")
    return errors

def brief(result):
    audit = result.get("audit", result)
    counts = {s: sum(i["severity"] == s for i in audit["issues"] if not i["category"].startswith("C")) for s in RISK}
    ev = audit["evidence_summary"]
    top = next((i for i in audit["issues"] if i["severity"] == "high"), None) or next((i for i in audit["issues"] if i["severity"] == "medium"), None)
    lines = ["种草有据｜规则扫描：" + ZH.get(audit["scan_status"], audit["scan_status"]) + "｜语义审查：" + ZH[audit["semantic_review"]["status"]], f"待处理信号：高 {counts['high']} / 中 {counts['medium']}｜质量建议 {sum(i['category'].startswith('C') for i in audit['issues'])}", f"主张材料：支持 {ev['supported']} / 不足 {ev['insufficient']} / 冲突 {ev['contradicted']}", "优先处理：" + (top["span"] + "；" + top["reason"] if top else "本次检查未发现待处理信号")]
    rw = result.get("rewrite")
    if rw:
        lines[1] = "原文" + lines[1]
        lines[3] = "改写重点：" + ("；".join(e["reason"] for e in rw["edits"][:2]) if rw["edits"] else "保持原文，未生成修改")
    lines.append((f"改写 {len(rw['edits'])} 处｜" + rw["notice"]) if rw else (audit["next_actions"][0] if audit["next_actions"] else "仅为本次检查结果，不代表平台审核通过"))
    return "\n".join(lines)

def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")

def markdown(result):
    audit = result.get("audit", result)
    lines = ["# 种草有据｜内容电商笔记审校", "", brief(result), "", "## 逐项审校（原文）", "", "|等级|类别|原文|原因|建议|", "|---|---|---|---|---|"]
    for issue in audit["issues"]:
        lines.append("|" + "|".join(cell(x) for x in [ZH[issue["severity"]], issue["category"], issue["span"], issue["reason"], issue["suggestion"]]) + "|")
    if not audit["issues"]:
        lines.append("|—|—|—|本次范围内未发现候选信号|结合语义审查状态阅读|" )
    lines.extend(["", "## 主张与材料", "", "|主张|主体|证据状态|引用材料|", "|---|---|---|---|"])
    for claim in audit["claims"]:
        lines.append("|" + "|".join(cell(x) for x in [claim["span"], claim["subject"] or "待确认", ZH[claim["status"]], ", ".join(claim["evidence_ids"]) or "—"]) + "|")
    lines.extend(["", "## 规则依据", ""])
    for rule in audit["rules"]:
        lines.append("- " + rule["rule_id"] + "：" + rule["title"] + "；" + ("官方来源已核对，适用范围仍需判断" if rule["source_status"] == "verified" else "经验性提示，平台规则依据待核实" if not rule["category"].startswith("C") else "内容质量建议，不构成违规结论"))
        for source in audit["ruleset"]["sources"]:
            if source["id"] in rule["source_ids"]:
                lines.append("  - [" + source["title"] + "](" + source["url"] + ")；核对日期：" + source["checked_at"])
    rw = result.get("rewrite")
    if rw:
        lines.extend(["", "## 保真改写", "", rw["text"] or "（无可发布正文，请补充真实内容）", "", "### 修改说明", ""])
        lines.extend("- 「" + e["before"] + "」→「" + e["after"] + "」：" + e["reason"] for e in rw["edits"])
        if rw["rejected_model_proposal"]:
            lines.append("- 模型方案未采用：" + "；".join(rw["rejected_model_proposal"]))
        lines.extend(["", "### 独立复检", "", rw["notice"], "", "- 规则复检：" + ZH.get(rw["recheck"]["rule_check_status"], rw["recheck"]["rule_check_status"]), "- 语义复检：" + ZH.get(rw["recheck"]["semantic_status"], rw["recheck"]["semantic_status"])])
        lines.extend("- " + v for v in rw["recheck"]["violations"])
        if rw["recheck"]["issues"]:
            lines.extend(["", "改写后仍有以下信号：", ""] + ["- 「" + i["span"] + "」：" + i["reason"] for i in rw["recheck"]["issues"]])
        current = rw["recheck"].get("audit")
        if current and current["claims"]:
            lines.extend(["", "改写后主张：", ""] + ["- 「" + c["span"] + "」：" + ZH[c["status"]] for c in current["claims"]])
    if audit["next_actions"]:
        lines.extend(["", "## 待确认", ""] + ["- " + x for x in audit["next_actions"]])
    lines.extend(["", audit["disclaimer"]])
    return "\n".join(lines)
