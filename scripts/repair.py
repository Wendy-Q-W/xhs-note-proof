"""Local edits, protected-text checks and an independently bound re-audit."""
import difflib
import re
from common import RISK, bounds, digest, document, normalize
import engine
import facts

def interval_union(spans):
    out = []
    for left, right in sorted(spans):
        if out and left <= out[-1][1]:
            out[-1][1] = max(right, out[-1][1])
        else:
            out.append([left, right])
    return out

def target(result, issue):
    """Return an edit envelope. Personal details are never part of an efficacy deletion."""
    text, start, end = result["text"], issue["start"], issue["end"]
    left, right = bounds(text, start, end)
    clause = text[left:right]
    if issue["category"] == "A1":
        invitation = re.search(r"(?:加|添加|联系|扫)[^，,。！？!?]{0,8}(?:微信|vx|wechat|二维码)(?:[^，,。！？!?]{0,6}(?:购买|下单|付款|转账|课程|咨询|领取))?", clause, re.I)
        return (left + invitation.start(), left + invitation.end()) if invitation else (start, end)
    if issue["category"] == "B2":
        if not re.search(r"质地|清爽|肤感|香味|包装|我花|自费|买的|元", clause):
            return left, right
        lead = re.search(r"(?:还(?:能|可)?|能够|可以|能|可|保证|确保)$", text[left:start])
        if lead:
            start = left + lead.start()
        tail = re.match(r"糖尿病|高血压|高血糖|痤疮|湿疹|失眠|疾病", text[end:right])
        if tail:
            end += tail.end()
        return start, end
    if issue["category"] == "A2":
        m = re.search(r"保证|确保|百分百|100%|绝对|永久|根治|全网第一|销量第一|最佳|最有效|最安全|唯一|独家", issue["span"])
        return (start + m.start(), start + m.end()) if m else (start, end)
    if issue["category"] != "B1":
        return start, end
    claim = next((c for c in result["claims"] if c["id"] in issue["claim_ids"]), None)
    # A whole risk-only clause may be removed. A clause with another supported claim or
    # an author's price/texture/detail must keep that information.
    others = [c for c in result["claims"] if c is not claim and left <= c["start"] < c["end"] <= right]
    other_effect = any(c["kind"] in ("efficacy", "experience") for c in others)
    useful_detail = bool(re.search(r"质地|清爽|肤感|香味|包装|颜色|我花|自费|买的|用了|喜欢|我觉得|价格|元|毫升", clause))
    if not others and not useful_detail:
        return left, right
    prefix = text[left:start]
    match = re.search(r"(?:还(?:能|可)?|能够|可以|具有|有助于|能|可|并且|且|同时|保证|确保|坚持使用|连续使用)*(?:\d+|[一二两三四五六七八九十]+)?(?:天|周|个月)?$", prefix)
    if match and match[0]:
        start = left + match.start()
    if claim and claim["kind"] == "quantity":
        match = re.search(r"(?:含有|含|浓度为|浓度|添加)$", text[left:start])
        if match:
            start = left + match.start()
        attr = claim.get("attribute")
        if attr and text[end:right].startswith(attr):
            end += len(attr)
    suffix = re.match(r"(?:的)?(?:功效|效果|作用|能力)(?:也)?", text[end:right])
    if suffix:
        end += suffix.end()
    conjunction = re.match(r"并且|以及|同时|且", text[end:right])
    if conjunction and other_effect:
        end += conjunction.end()
    return start, end

def active(result):
    return [i for i in result["issues"] if i["severity"] in ("medium", "high") and not i["category"].startswith("C")]

def clean(text):
    text = re.sub(r"[，,；;]{2,}", "，", text)
    text = re.sub(r"[，,；;]+([。！？!?])", r"\1", text)
    text = re.sub(r"(^|[。！？!?\n])[，,；;。]+", r"\1", text)
    text = re.sub(r"(?:并且|而且|且)(?=[，,。！？!?]|$)", "", text)
    text = re.sub(r"[。]{2,}", "。", text)
    return text.strip(" ，,；;。\n") + ("。" if text.strip(" ，,；;。\n") and text.rstrip().endswith("。") else "")

def automatic_edits(result):
    text = result["text"]
    candidates = [(target(result, i), i) for i in active(result)]
    intervals = interval_union([span for span, _ in candidates])
    edits = []
    for left, right in intervals:
        field = next(k for k, v in result["fields"].items() if v["start"] <= left < right <= v["end"])
        if field == "tags":
            # Tags are a list, not free-form prose. Require explicit tag replacement instead of offsets.
            continue
        info = result["fields"][field]
        ids = [i["id"] for span, i in candidates if min(span[1], right) > max(span[0], left)]
        edits.append({"field": field, "start": left-info["start"], "end": right-info["start"], "before": text[left:right], "after": "", "issue_ids": ids, "reason": "删除需处理的表达，保留范围之外的作者原文"})
    return edits

def apply_edits(original, edits):
    note = normalize(original)
    revised = {k: note[k] for k in ("title", "body", "tags")}
    if not isinstance(edits, list):
        raise ValueError("rewrite.edits 必须为数组")
    for field in ("title", "body"):
        chosen = [e for e in edits if isinstance(e, dict) and e.get("field") == field]
        previous = 0
        value, pieces = note[field], []
        for edit in sorted(chosen, key=lambda e: e.get("start", -1)):
            start, end = edit.get("start"), edit.get("end")
            if type(start) is not int or type(end) is not int or start < previous or end <= start or end > len(value):
                raise ValueError("改写偏移非法、重叠或越界")
            if edit.get("before") != value[start:end] or not isinstance(edit.get("after"), str) or not edit.get("reason"):
                raise ValueError("改写 before、after 或 reason 非法")
            pieces.extend([value[previous:start], edit["after"]])
            previous = end
        pieces.append(value[previous:])
        revised[field] = clean("".join(pieces)) if chosen else value
    if any(not isinstance(e, dict) or e.get("field") not in ("title", "body") for e in edits):
        raise ValueError("模型 edits 仅支持 title/body；标签风险须用户明确调整 tags 后复检")
    return revised

def preservation(original, revised, edits):
    issues = {i["id"]: i for i in original["issues"]}
    errors = []
    allowed = [target(original, i) for i in active(original)]
    for edit in edits:
        field = edit["field"]
        info = original["fields"].get(field)
        if not info:
            errors.append("edited_missing_field")
            continue
        start, end = info["start"] + edit["start"], info["start"] + edit["end"]
        ids = edit.get("issue_ids", [])
        if not ids or any(i not in issues for i in ids):
            errors.append("unknown_or_missing_issue_ids")
        elif any(issues[i]["field"] != field or min(issues[i]["end"], end) <= max(issues[i]["start"], start) for i in ids):
            errors.append("edit_not_overlapping_linked_issue")
        if not any(left <= start < end <= right for left, right in interval_union(allowed)):
            errors.append("edit_outside_minimal_risk_envelope")
        if edit["after"]:
            # New prose needs independently reviewed evidence, never a keyword whitelist.
            if re.search(r"自费|亲测|非广告|纯分享|认证|检测|销量|微信|vx|https?://", edit["after"], re.I) and edit["after"] not in edit["before"]:
                errors.append("unsupported_identity_or_contact_insertion")
    for claim in original["claims"]:
        if claim["status"] == "supported" or not claim["requires_evidence"]:
            # Check the original field, avoiding a different product's same word elsewhere.
            if claim["span"] not in revised.get(claim["field"], ""):
                errors.append("protected_fact_removed:" + claim["id"])
    # Protect unaffected text at character level, in order and within its original field.
    for field, info in original["fields"].items():
        if field == "tags":
            if original["input"]["tags"] != revised.get("tags"):
                errors.append("tags_changed_without_explicit_review")
            continue
        spans = interval_union([(max(a, info["start"])-info["start"], min(b, info["end"])-info["start"]) for a, b in allowed if min(b, info["end"]) > max(a, info["start"])])
        cursor, chunks = 0, []
        for left, right in spans:
            chunks.append(info["text"][cursor:left])
            cursor = right
        chunks.append(info["text"][cursor:])
        pos = 0
        after = revised.get(field, "")
        for chunk in chunks:
            chunk = chunk.strip(" ，,。；;！？!?\n")
            if not chunk:
                continue
            found = after.find(chunk, pos)
            if found < 0:
                errors.append("unaffected_text_changed:" + field)
                break
            pos = found + len(chunk)
    return sorted(set(errors))

def claim_key(claim):
    return (claim.get("kind"), claim.get("effect"), claim.get("attribute"), tuple((q["dimension"], str(facts.Decimal(q["value"]))) for q in claim.get("quantities", []) if q["dimension"] != "time"))

def recheck(original, revised, edits=None, semantic=None):
    note = {**original["input"], **revised}
    violations = preservation(original, revised, edits or [])
    empty = not (note.get("title", "").strip() or note.get("body", "").strip())
    if empty:
        return {"status": "needs_confirmation", "rule_check_status": "empty", "semantic_status": "not_applicable", "empty": True, "violations": violations, "issues": [], "new_issues": [], "audit": None, "notice": "风险表达已移除，但没有可发布正文；请作者补充真实内容", "parent_fingerprint": original["input_fingerprint"]}
    new = engine.audit(note, semantic=semantic, data=original["ruleset"], phase="recheck", parent=original["input_fingerprint"])
    old_claims = {claim_key(c) for c in original["claims"]}
    new_claims = [c for c in new["claims"] if c["requires_evidence"] and claim_key(c) not in old_claims]
    if new_claims:
        violations.extend("new_claim_requires_review:" + c["id"] for c in new_claims)
    original_numbers = {(q["dimension"], facts.Decimal(q["value"])) for q in facts.quantities(original["text"])}
    if any((q["dimension"], facts.Decimal(q["value"])) not in original_numbers for q in facts.quantities(new["text"])):
        violations.append("new_numeric_fact")
    old_keys = {(i["category"], i["span"]) for i in original["issues"]}
    added = [i for i in new["issues"] if (i["category"], i["span"]) not in old_keys]
    remaining = active(new)
    rule_status = "failed" if any(i["severity"] == "high" for i in remaining) or violations else "needs_confirmation" if remaining else "passed"
    status = "failed" if violations or any(i["severity"] == "high" for i in remaining) else "needs_confirmation" if remaining or new["semantic_review"]["status"] != "complete" else "passed"
    notice = "规则复检通过；等待本版本独立语义审查" if rule_status == "passed" and status != "passed" else "本次审查范围内的复检已完成，未发现待处理项；不代表平台通过" if status == "passed" else "仍有待处理项，请查看明细"
    return {"status": status, "rule_check_status": rule_status, "semantic_status": new["semantic_review"]["status"], "empty": False, "violations": sorted(set(violations)), "issues": new["issues"], "new_issues": added, "new_claims": new_claims, "audit": new, "notice": notice, "parent_fingerprint": original["input_fingerprint"], "revised_fingerprint": new["input_fingerprint"]}

def rewrite(original, model=None, recheck_semantic=None):
    edits = automatic_edits(original)
    mode, rejection = "deterministic", []
    if model is not None and original["semantic_review"]["status"] == "complete" and isinstance(model.get("rewrite"), dict):
        try:
            proposed = model["rewrite"].get("edits")
            candidate = apply_edits(original["input"], proposed)
            errors = preservation(original, candidate, proposed)
            candidate_check = recheck(original, candidate, proposed)
            errors.extend(candidate_check["violations"])
            if errors:
                raise ValueError(";".join(sorted(set(errors))))
            edits, mode = proposed, "host_model"
        except (ValueError, TypeError, KeyError) as exc:
            rejection = [str(exc)]
            mode = "deterministic_fallback"
    elif model is not None:
        rejection = ["语义审查未通过或未提交 rewrite.edits"]
        mode = "deterministic_fallback"
    revised = apply_edits(original["input"], edits)
    checked = recheck(original, revised, edits, recheck_semantic)
    revised_text = document({**original["input"], **revised})[0]
    return {"mode": mode, "rejected_model_proposal": rejection, "original_fingerprint": original["input_fingerprint"], "revised": revised, "text": revised_text, "edits": edits, "diff": "\n".join(difflib.unified_diff(original["text"].splitlines(), revised_text.splitlines(), fromfile="原文", tofile="改写", lineterm="")), "recheck": checked, "notice": checked["notice"], "changed_characters": sum(e["end"]-e["start"]+len(e["after"]) for e in edits)}
