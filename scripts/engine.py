"""Auditing and coverage-bound host-model review. Nothing calls a model API."""
import copy
import re
from common import COMMERCIAL, RISK, STATES, VERSION, bounds, digest, document, field_at, normalize, now, rules
import facts

DISCLAIMER = "用于内容电商发布前自查，不代表平台审核或法律结论；材料内容匹配不等于真实性、权威性已验证。"
MAX_CHARS = 20000

def context(text, start, end, category):
    left, right = bounds(text, start, end)
    value = text[left:right]
    before = text[left:start]
    reminder = bool(re.search(r"(?:不要|不能|切勿|禁止|谨防|警惕|并非|不应|不得)[^，,。；;]{0,12}$", before))
    if re.search(r"不要犹豫|不要错过|别犹豫|不容错过", before):
        reminder = False
    if category == "A2" and re.search(r"我最喜欢|个人最爱|我的最爱|对我来说|我不是", value):
        return "personal_preference"
    if reminder:
        return "reminder"
    if re.search(r"据说|听说|商家说|广告称|所谓", before):
        return "quotation"
    if re.search(r"如果|是否|能不能|假如", before):
        return "conditional"
    return "statement"

def category_rule(data, category):
    return next(x for x in data["rules"] if x["category"] == category)

def make_issue(data, text, fields, category, start, end, severity, reason, claim_ids=None, origin="rule"):
    ref = category_rule(data, category)
    if ref["status"] == "retired":
        return None
    return {"id": "I-" + digest([category, start, end, text[start:end]])[:10], "category": category, "span": text[start:end], "start": start, "end": end, "field": field_at(fields, start, end), "severity": "low" if category.startswith("C") else severity, "reason": reason, "claim_ids": claim_ids or [], "rule_id": ref["rule_id"], "source_ids": ref["source_ids"], "source_status": ref["source_status"], "assessment_type": "quality_suggestion" if category.startswith("C") else "risk_signal", "origin": origin, "context": context(text, start, end, category), "suggestion": ref["suggestion"]}

def scan(note, text, fields, claims, data):
    issues = []
    for rule in data["rules"]:
        if rule["status"] == "retired":
            continue
        cat = rule["category"]
        for pattern in rule.get("patterns", []):
            for m in re.finditer(pattern, text[:MAX_CHARS], re.I):
                ctx = context(text, m.start(), m.end(), cat)
                if ctx in ("reminder", "personal_preference"):
                    continue
                severity = rule["severity"]
                left, right = bounds(text, m.start(), m.end())
                clause = text[left:right]
                if cat == "A1":
                    if re.search(r"https?://|www\.", m[0], re.I) and not re.search(r"购买|下单|付款|转账|优惠|领券", clause):
                        severity = "low"
                    elif re.search(r"购买|下单|付款|转账|定金|收费|课程", clause):
                        severity = "high"
                if ctx in ("quotation", "conditional"):
                    severity = "medium" if severity == "high" else "low"
                if cat == "A2" and note["commercial_relation"] not in COMMERCIAL:
                    severity = "medium" if severity == "high" else severity
                issue = make_issue(data, text, fields, cat, m.start(), m.end(), severity, rule["reason"])
                if issue:
                    if cat == "B2" and re.search(r"胜诉|官司|稳赚|保本|收益", issue["span"]):
                        issue.update(source_ids=[], source_status="pending_verification")
                        issue["reason"] += "；该专业场景规则待核实，不直接套用医疗广告条款"
                    if cat == "A2" and note["commercial_relation"] not in COMMERCIAL:
                        issue["assessment_type"] = "experience_signal"
                        issue["reason"] += "；商业适用性未确认，不直接套用广告违规结论"
                    issues.append(issue)
    for claim in claims:
        if claim["status"] in ("supported", "not_applicable"):
            continue
        if claim["kind"] in ("efficacy", "scope", "quantity", "comparison"):
            severity = "high" if claim["status"] == "contradicted" else "medium"
            issue = make_issue(data, text, fields, "B1", claim["start"], claim["end"], severity, claim["reason"], [claim["id"]])
            if issue:
                issue["evidence_status"] = claim["status"]
                issues.append(issue)
    # Normal stylistic words are suggestions only; they never participate in automatic repairs.
    seen, out = set(), []
    for issue in sorted(issues, key=lambda i: (i["start"], i["end"], i["category"])):
        if issue["id"] not in seen:
            seen.add(issue["id"])
            out.append(issue)
    return out

def summary(result):
    issues = result["issues"]
    result["overall_risk"] = max((x["severity"] for x in issues if not x["category"].startswith("C")), key=lambda x: RISK[x], default="low")
    result["evidence_summary"] = {k: sum(c["status"] == k for c in result["claims"]) for k in sorted(STATES)}
    result["engine"] = "hybrid" if result["semantic_review"]["status"] == "complete" else "rule_based"
    result["audit_status"] = "partial" if result["truncated"] or result["semantic_review"]["status"] != "complete" else "needs_material" if any(c["status"] == "insufficient" for c in result["claims"]) else "complete"
    result["next_actions"] = []
    if result["truncated"]:
        result["next_actions"].append("超过20000字符，仅检查前20000字符；请拆分文本")
    if result["semantic_review"]["status"] != "complete":
        result["next_actions"].append("规则扫描已完成，宿主语义审查尚未完成")
    for claim in result["claims"]:
        if claim["status"] in ("insufficient", "contradicted"):
            result["next_actions"].append(("核对材料冲突：" if claim["status"] == "contradicted" else "补充材料或删除主张：") + claim["span"])
    if note_unknown(result) and any(i["category"] == "A2" for i in issues):
        result["next_actions"].append("确认商业合作属性，以判断广告规范适用范围")
    result["rules"] = []
    for cat in sorted({i["category"] for i in issues}):
        ref = copy.deepcopy(category_rule(result["ruleset"], cat))
        if all(i["source_status"] == "pending_verification" for i in issues if i["category"] == cat):
            ref.update(source_status="pending_verification", source_ids=[])
        result["rules"].append(ref)
    return result

def note_unknown(result):
    return result["input"]["commercial_relation"] == "unknown"

def audit(payload, semantic=None, data=None, phase="original", parent=None):
    data = data or rules()
    note = normalize(payload)
    text, fields = document(note)
    limited = text[:MAX_CHARS]
    limited_fields = {k: {**v, "text": v["text"][:max(0, MAX_CHARS-v["start"])]} for k, v in fields.items() if v["start"] < MAX_CHARS}
    claims = facts.check(facts.extract(note, limited, limited_fields), note)
    result = {"schema_version": "2.0", "skill": "xhs-note-proof", "version": VERSION, "generated_at": now(), "input": note, "text": text, "fields": fields, "input_fingerprint": digest(note), "text_fingerprint": digest(text), "audit_id": digest([note, data["version"]])[:24], "ruleset_version": data["version"], "ruleset": data, "truncated": len(text) > MAX_CHARS, "scan_status": "complete" if len(text) <= MAX_CHARS else "partial", "claims": claims, "issues": scan(note, text, fields, claims, data), "semantic_review": {"status": "pending", "accepted": 0, "rejected": [], "notice": "宿主模型未执行；只完成规则扫描与材料初步匹配"}, "disclaimer": DISCLAIMER}
    result["phase"], result["parent_fingerprint"] = phase, parent
    if semantic is not None:
        apply_semantic(result, semantic)
    return summary(result)

def review_request(result):
    return {"input_fingerprint": result["input_fingerprint"], "ruleset_version": result["ruleset_version"], "phase": result["phase"], "parent_fingerprint": result["parent_fingerprint"], "review": {"completed": False, "fields": list(result["fields"]), "candidate_ids": [i["id"] for i in result["issues"]], "claim_ids": [c["id"] for c in result["claims"]], "evidence_ids": [e["id"] for e in result["input"]["evidence"]], "summary": ""}, "judgements": [], "claim_reviews": [], "new_claims": []}

def valid_span(result, entry):
    start, end = entry.get("start"), entry.get("end")
    if type(start) is not int or type(end) is not int or start < 0 or end <= start or end > len(result["text"]):
        raise ValueError("invalid_offset")
    if entry.get("span") != result["text"][start:end]:
        raise ValueError("span_mismatch")
    return field_at(result["fields"], start, end)

def apply_semantic(result, model):
    """All-or-nothing merge: invalid coverage never leaves partially mutated results."""
    try:
        if not isinstance(model, dict) or model.get("input_fingerprint") != result["input_fingerprint"]:
            raise ValueError("input_fingerprint_mismatch")
        if model.get("ruleset_version") != result["ruleset_version"]:
            raise ValueError("ruleset_version_mismatch")
        if model.get("phase") != result["phase"] or model.get("parent_fingerprint") != result["parent_fingerprint"]:
            raise ValueError("review_phase_or_parent_mismatch")
        review = model.get("review", {})
        if review.get("completed") is not True or not isinstance(review.get("summary"), str) or not review["summary"].strip():
            raise ValueError("review_not_completed")
        expected = review_request(result)["review"]
        for key in ("fields", "candidate_ids", "claim_ids", "evidence_ids"):
            values = review.get(key)
            if not isinstance(values, list) or len(values) != len(set(map(str, values))) or set(values) != set(expected[key]):
                raise ValueError("coverage_mismatch:" + key)
        if result["truncated"]:
            raise ValueError("truncated_input_requires_split")
        judgements, claim_reviews = model.get("judgements"), model.get("claim_reviews")
        if not isinstance(judgements, list) or not isinstance(claim_reviews, list):
            raise ValueError("judgements_and_claim_reviews_required")
        candidate_ids = [j.get("candidate_id") for j in judgements if isinstance(j, dict) and j.get("candidate_id") is not None]
        if sorted(candidate_ids) != sorted(expected["candidate_ids"]):
            raise ValueError("each_candidate_requires_one_judgement")
        claim_ids = [c.get("claim_id") for c in claim_reviews if isinstance(c, dict)]
        if sorted(claim_ids) != sorted(expected["claim_ids"]):
            raise ValueError("each_claim_requires_one_review")
        claims = copy.deepcopy(result["claims"])
        claim_map = {c["id"]: c for c in claims}
        evidence = {e["id"]: e for e in result["input"]["evidence"]}
        for cr in claim_reviews:
            merge_claim_review(claim_map[cr["claim_id"]], cr, evidence, result["input"])
        new_claims = model.get("new_claims", [])
        if not isinstance(new_claims, list):
            raise ValueError("new_claims_not_array")
        for nc in new_claims:
            field = valid_span(result, nc)
            if not nc.get("reason") or nc.get("status") not in STATES:
                raise ValueError("new_claim_incomplete")
            if any(c["start"] == nc["start"] and c["end"] == nc["end"] for c in claims):
                raise ValueError("duplicate_new_claim")
            cid = "MC" + str(len(claims) + 1)
            claim = {"id": cid, "field": field, "span": nc["span"], "start": nc["start"], "end": nc["end"], "context": nc["span"], "kind": nc.get("kind", "semantic"), "effect": nc.get("effect", ""), "attribute": nc.get("attribute", ""), "subject": nc.get("subject") or result["input"]["product"].get("name", ""), "scope": nc.get("scope", []), "conditions": [], "quantities": facts.quantities(nc["span"]), "requires_evidence": nc["status"] != "not_applicable", "status": "insufficient", "evidence_ids": [], "evidence_audit": []}
            facts.check([claim], result["input"])
            merge_claim_review(claim, {**nc, "claim_id": cid}, evidence, result["input"])
            claims.append(claim)
            claim_map[cid] = claim
        original = {x["id"]: x for x in result["issues"]}
        issues, keys = [], set()
        for j in judgements:
            if not isinstance(j, dict) or j.get("category") not in {"A1", "A2", "B1", "B2", "C1", "C2"}:
                raise ValueError("invalid_judgement_category")
            valid_span(result, j)
            if not isinstance(j.get("reason"), str) or not j["reason"].strip():
                raise ValueError("judgement_reason_required")
            candidate = original.get(j.get("candidate_id"))
            if candidate and any(j[k] != candidate[k] for k in ("category", "span", "start", "end")):
                raise ValueError("candidate_binding_mismatch")
            key = (j["category"], j["start"], j["end"])
            if key in keys:
                raise ValueError("duplicate_judgement")
            keys.add(key)
            if j.get("disposition") == "dismiss":
                if candidate is None:
                    raise ValueError("cannot_dismiss_nonexistent_candidate")
                continue
            if j.get("disposition") != "risk" or j.get("severity") not in RISK:
                raise ValueError("invalid_disposition_or_severity")
            linked = j.get("claim_ids", candidate.get("claim_ids", []) if candidate else [])
            if not isinstance(linked, list) or any(x not in claim_map for x in linked):
                raise ValueError("unknown_claim_id")
            severity = j["severity"]
            if j["category"] == "A2" and result["input"]["commercial_relation"] not in COMMERCIAL and severity == "high":
                severity = "medium"
            issue = make_issue(result["ruleset"], result["text"], result["fields"], j["category"], j["start"], j["end"], severity, j["reason"], linked, "host_model")
            if not issue:
                raise ValueError("retired_rule")
            issues.append(issue)
        result["issues"], result["claims"] = issues, claims
        result["semantic_review"] = {"status": "complete", "accepted": len(judgements) + len(claim_reviews) + len(new_claims), "rejected": [], "summary": review["summary"], "notice": "当前宿主提交的语义判断已通过覆盖、输入绑定、片段与材料引用校验；不证明模型结论绝对正确", "dismissed_candidates": [j for j in judgements if j["disposition"] == "dismiss"]}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        result["semantic_review"] = {"status": "rejected", "accepted": 0, "rejected": [str(exc)], "notice": "语义结果未通过校验，保留规则扫描；请重新执行本次语义审查"}

def merge_claim_review(claim, review, evidence, note):
    status = review.get("status")
    reason = review.get("reason")
    ids = review.get("evidence_ids", [])
    if status not in STATES or not isinstance(reason, str) or not reason.strip():
        raise ValueError("claim_status_and_reason_required")
    if not isinstance(ids, list) or any(eid not in evidence for eid in ids):
        raise ValueError("unknown_evidence_id")
    if status in ("supported", "contradicted"):
        if not ids or any(not evidence[eid]["content"].strip() for eid in ids):
            raise ValueError("nonempty_evidence_required")
        citations = review.get("citations", [])
        if not isinstance(citations, list) or set(c.get("evidence_id") for c in citations if isinstance(c, dict)) != set(ids):
            raise ValueError("each_evidence_requires_quote")
        for citation in citations:
            if not isinstance(citation.get("quote"), str) or not citation["quote"].strip() or citation["quote"] not in evidence[citation["evidence_id"]]["content"]:
                raise ValueError("evidence_quote_mismatch")
        rows = [facts.match_material(claim, evidence[eid], note) for eid in ids]
        prohibited = ("different_subject", "empty_material", "expired_material", "invalid_expiry_date")
        if any(any(b.startswith(prohibited) for b in row["blockers"]) for row in rows):
            raise ValueError("evidence_binding_conflict")
        if status == "supported":
            if any(row["status"] == "contradicted" or any(b.startswith(("quantity_", "scope_", "material_condition_")) for b in row["blockers"]) for row in rows):
                raise ValueError("evidence_dimension_conflict")
            checks = review.get("checks", {})
            if not all(checks.get(k) is True for k in ("subject", "attribute", "quantity", "scope", "conditions", "timeliness")):
                raise ValueError("support_dimension_checks_required")
    if status == "not_applicable" and claim.get("requires_evidence") and not review.get("classification_reason"):
        raise ValueError("objective_claim_reclassification_reason_required")
    claim.update(status=status, evidence_ids=ids, reason=reason, semantic_reviewed=True, semantic_citations=review.get("citations", []))
