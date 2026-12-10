"""Atomic claims and conservative material matching; no network requests."""
import re
from datetime import date
from decimal import Decimal
from common import bounds, stripped

EFFECTS = r"美白|祛斑|淡斑|祛痘|去痘|抗皱|紧致|控油|补水|保湿|修护|修复|防晒|防脱|生发|减肥|瘦身|燃脂|抗氧化|抗衰|提亮|降血糖|降血压|治疗|治愈|根治"
EFFECT = re.compile(EFFECTS)
NUMBER = r"(?:\d+(?:\.\d+)?|[零一二两三四五六七八九十百千万]+)"
QUANTITY = re.compile("(" + NUMBER + r")\s*(毫克|mg|公斤|kg|毫升|ml|小时|分钟|个月|毫米|厘米|千瓦时|毫安时|mAh|kWh|Wh|GB|TB|英寸|瓦|w|mm|cm|月|周|天|日|克|g|升|L|斤|元|块|%|％|倍|片|粒|次|件|折)", re.I)
SCOPE = re.compile(r"所有肤质|任何肤质|全肤质|所有人群|任何人群|敏感肌|孕妇|哺乳期|儿童|婴幼儿")
ATTRIBUTE = re.compile(r"(?:含有|含|添加|浓度(?:为|是)?)\s*(?:" + NUMBER + r"\s*(?:%|％|毫克|mg|克|g))?\s*([\u4e00-\u9fffA-Za-z][\u4e00-\u9fffA-Za-z0-9]{0,12})")
SUBJECT = re.compile(r"([甲乙丙丁A-Za-z0-9\u4e00-\u9fff]{1,12}(?:牌精华|牌面霜|牌饮品|精华|面霜|饮品|面膜|洗发水|防晒霜|课程|耳机|咖啡|产品))")
GENERIC = {"这款精华", "这款面霜", "这款饮品", "这款产品", "该产品", "本产品", "产品", "本品", "这款面膜", "这款耳机"}

def number(raw):
    try:
        return Decimal(raw)
    except Exception:
        if len(raw) > 1 and not any(ch in raw for ch in "十百千万"):
            raise ValueError("中文数量表达含糊，交语义判断")
        digits = dict(zip("零一二三四五六七八九", range(10)))
        digits["两"] = 2
        total = current = 0
        for ch in raw:
            if ch in digits:
                current = digits[ch]
            elif ch in "十百千":
                total += (current or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
                current = 0
            elif ch == "万":
                total = (total + current) * 10000
                current = 0
            else:
                raise ValueError("无法解析中文数字")
        return Decimal(total + current)

def quantities(text):
    aliases = {"mg": ("mass", "0.001"), "毫克": ("mass", "0.001"), "克": ("mass", "1"), "g": ("mass", "1"), "kg": ("mass", "1000"), "公斤": ("mass", "1000"), "斤": ("mass", "500"), "ml": ("volume", "1"), "毫升": ("volume", "1"), "l": ("volume", "1000"), "升": ("volume", "1000"), "天": ("time", "1440"), "日": ("time", "1440"), "周": ("time", "10080"), "小时": ("time", "60"), "分钟": ("time", "1"), "%": ("percent", "1"), "％": ("percent", "1"), "元": ("price", "1"), "块": ("price", "1")}
    result = []
    for m in QUANTITY.finditer(text):
        unit = m[2].lower()
        aliases.update({"个月": ("month", "1"), "月": ("month", "1"), "瓦": ("power", "1"), "w": ("power", "1"), "mm": ("length", "1"), "毫米": ("length", "1"), "cm": ("length", "10"), "厘米": ("length", "10"), "mah": ("charge", "1"), "毫安时": ("charge", "1"), "wh": ("energy", "1"), "kwh": ("energy", "1000"), "千瓦时": ("energy", "1000"), "gb": ("storage", "1"), "tb": ("storage", "1000")})
        dimension, factor = aliases.get(unit, (unit, "1"))
        try:
            value = str(number(m[1]) * Decimal(factor))
        except ValueError:
            continue
        result.append({"raw": m[0], "dimension": dimension, "value": value, "unit": unit, "start": m.start(), "end": m.end()})
    return result

def subject_of(text):
    m = SUBJECT.search(text)
    return m[1] if m else ""

def extract(note, text, fields):
    claims, seen = [], set()
    product = note["product"].get("name", "")
    fallback_subject = product or subject_of(text)
    for field, info in fields.items():
        if field == "tags":
            continue
        for clause in re.finditer(r"[^，,。！？!?；;\n]+", info["text"]):
            value = clause[0]
            base = info["start"] + clause.start()
            local_subject = product or subject_of(value) or fallback_subject
            for match in EFFECT.finditer(value):
                before = value[max(0, match.start() - 12):match.start()]
                # An individual's tactile impression is a feeling; measured/time-bound outcomes remain claims.
                subjective = bool(re.search(r"我觉得|我感觉|对我来说|用着|肤感|摸着", before)) and not quantities(value)
                negated = bool(re.search(r"(?:不|未|没有|不能|不支持|并非)(?:能|会|有|具有)?$", before))
                kind = "experience" if subjective or negated else "efficacy"
                add_claim(claims, seen, text, fields, base + match.start(), base + match.end(), kind, match[0], local_subject, note, value, base)
            for match in SCOPE.finditer(value):
                is_scope_assertion = bool(re.search(r"适用|适合|可用|能用|通用|都能|所有|任何|全肤质", value))
                add_claim(claims, seen, text, fields, base + match.start(), base + match.end(), "scope" if is_scope_assertion else "experience", match[0], local_subject, note, value, base)
            for q in quantities(value):
                if q["dimension"] == "time" and EFFECT.search(value):
                    continue
                add_claim(claims, seen, text, fields, base + q["start"], base + q["end"], "quantity", "", local_subject, note, value, base)
            for match in re.finditer(r"(?:销量|销售额|排名|好评率|有效率|复购率)[^，,。！？]{0,12}(?:第一|" + NUMBER + r"\s*[%％万千件倍])", value):
                add_claim(claims, seen, text, fields, base + match.start(), base + match.end(), "comparison", "", local_subject, note, value, base)
    for i, claim in enumerate(claims, 1):
        claim["id"] = "C" + str(i)
    return claims

def add_claim(claims, seen, text, fields, start, end, kind, effect, subject, note, clause, clause_base):
    key = (start, end, kind)
    if key in seen:
        return
    seen.add(key)
    field = next(k for k, v in fields.items() if v["start"] <= start < end <= v["end"])
    required = kind != "experience"
    if kind == "quantity" and re.search(r"我(?:花|买|付)|买的|自费|拍了|吃了|走了", clause) and not re.search(r"售价|到手价|优惠|折扣|原价|现价", clause):
        required = False
    qs = quantities(clause) if kind == "efficacy" else quantities(text[start:end])
    if kind == "efficacy":
        # Conditions belong to this clause; quantities linked to other ingredients do not prove efficacy.
        qs = [q for q in qs if q["dimension"] == "time"]
    attribute = ""
    match = ATTRIBUTE.search(clause)
    if match:
        attribute = match[1].rstrip("的")
    if kind == "quantity":
        local_end = end - clause_base
        suffix = clause[local_end:]
        attr = re.match(r"\s*([\u4e00-\u9fffA-Za-z][\u4e00-\u9fffA-Za-z0-9]{0,15})", suffix)
        if attr:
            attribute = re.split(r"和|且|以及|及|并|同时", attr[1])[0]
        elif qs and qs[0]["dimension"] == "price":
            attribute = "价格"
        labels = list(re.finditer(r"续航|充电|容量|功率|重量|净含量|售价|原价|到手价|价格|尺寸|库存|销量|长度|宽度|高度", clause[:start-clause_base]))
        if labels and start-clause_base-labels[-1].end() <= 5:
            attribute = labels[-1][0]
    scopes = SCOPE.findall(clause)
    conditions = re.findall(r"连续(?:使用)?|每天|每晚|实验室|体外|人体|配合[^，,。]{1,6}", clause)
    claims.append({"id": "", "span": text[start:end], "start": start, "end": end, "field": field, "kind": kind, "effect": effect, "attribute": attribute, "subject": subject, "scope": scopes, "conditions": conditions, "quantities": qs, "context": clause, "context_start": clause_base, "requires_evidence": required, "status": "insufficient" if required else "not_applicable", "evidence_ids": [], "evidence_audit": []})

def equivalent_subject(claim, item, note):
    expected = claim.get("subject") or note["product"].get("name", "")
    actual = item.get("subject") or subject_of(item["content"])
    aliases = {stripped(x) for x in [note["product"].get("name", ""), *note["product"].get("aliases", [])] if x}
    if expected and actual:
        left, right = stripped(expected), stripped(actual)
        if left == right or (left in aliases and right in aliases):
            return "matched"
        if expected not in GENERIC and actual not in GENERIC:
            return "different"
    return "unknown"

def match_material(claim, item, note):
    content = item["content"]
    row = {"evidence_id": item["id"], "subject": equivalent_subject(claim, item, note), "status": "insufficient", "blockers": [], "quotes": []}
    if not content.strip():
        row["blockers"].append("empty_material")
        return row
    if item["valid_until"]:
        try:
            if date.fromisoformat(item["valid_until"]) < date.fromisoformat(note["as_of"]):
                row["blockers"].append("expired_material")
        except ValueError:
            row["blockers"].append("invalid_expiry_date")
    row["timeliness"] = "unknown"
    if item.get("date"):
        try:
            date.fromisoformat(item["date"])
            row["timeliness"] = "dated"
        except ValueError:
            row["timeliness"] = "invalid_date"
            row["blockers"].append("invalid_material_date")
    if row["subject"] == "different":
        row["blockers"].append("different_subject")
        return row
    if row["subject"] == "unknown":
        row["blockers"].append("subject_unconfirmed")
    anchor = "" if claim["kind"] == "scope" else claim.get("effect") or claim.get("attribute")
    if anchor in ("价格", "售价", "到手价", "原价"):
        anchor = ""
    pieces = re.split(r"[。！？!?；;\n]|以及|并且|同时|和|且", content)
    related = [value for value in pieces if value and (not anchor or stripped(anchor) in stripped(value))]
    if not related:
        row["blockers"].append("attribute_not_covered")
        return row
    # Keep numbers local to the relevant fact, rather than collecting every number in the material.
    ev = "；".join(related)
    row["quotes"] = related[:3]
    if anchor and re.search(r"(?:不支持|不具有|不能|无|未见|未证实|不含|未检出|没有)[^，,。；;]{0,6}" + re.escape(anchor), ev):
        row["status"] = "contradicted" if row["subject"] == "matched" else "insufficient"
        row["blockers"].append("explicit_conflict")
        return row
    if anchor and re.search(re.escape(anchor) + r"[^，,。；;]{0,8}(?:未证实|未验证|不成立|无依据)", ev):
        row["status"] = "contradicted" if row["subject"] == "matched" else "insufficient"
        row["blockers"].append("explicit_conflict")
        return row
    if anchor and re.search(r"待(?:评估|验证|检测)|能否|是否|计划|拟开展|尚需", ev):
        row["blockers"].append("outcome_not_established")
    vals = quantities(ev)
    for q in claim["quantities"]:
        same = [x for x in vals if x["dimension"] == q["dimension"]]
        if not same:
            row["blockers"].append("quantity_not_covered:" + q["raw"])
        elif not any(Decimal(x["value"]) == Decimal(q["value"]) for x in same):
            row["blockers"].append("quantity_conflict:" + q["raw"])
            if row["subject"] == "matched":
                row["status"] = "contradicted"
    if claim["kind"] == "scope":
        wanted = claim["span"]
        combined = content + " " + item.get("scope", "")
        generic = wanted in ("所有肤质", "任何肤质", "全肤质", "所有人群", "任何人群")
        negative = re.search(r"(?:不适用|不建议|禁用|慎用)[^，,。；;]{0,4}" + re.escape(wanted), combined) or re.search(re.escape(wanted) + r"[^，,。；;]{0,4}(?:不适用|不建议|禁用|慎用)", combined)
        if negative or (generic and re.search(r"仅限|仅适用|部分|不适用|慎用", combined)):
            row["blockers"].append("scope_conflict")
            if row["subject"] == "matched":
                row["status"] = "contradicted"
        elif wanted not in combined:
            row["blockers"].append("scope_not_covered")
    else:
        for scope in claim.get("scope", []):
            if scope not in content + item.get("scope", ""):
                row["blockers"].append("scope_not_covered:" + scope)
    for condition in re.findall(r"每天|每晚|实验室|体外|人体", ev + item.get("conditions", "")):
        if condition not in claim["context"]:
            row["blockers"].append("material_condition_not_stated:" + condition)
    if claim["kind"] == "comparison":
        if claim["span"] not in stripped(content):
            row["blockers"].append("comparison_scope_unconfirmed")
    if not item.get("source"):
        row["source_note"] = "材料未填写来源；即使内容匹配也不证明来源真实或权威"
    if not row["blockers"]:
        row["status"] = "supported"
    return row

def check(claims, note):
    for claim in claims:
        if not claim["requires_evidence"]:
            claim["status"] = "not_applicable"
            claim["reason"] = "作者自述细节或主观感受，保留原文；未进行外部真实性验证"
            continue
        rows = [match_material(claim, item, note) for item in note["evidence"]]
        claim["evidence_audit"] = rows
        supported = [x["evidence_id"] for x in rows if x["status"] == "supported"]
        conflicts = [x["evidence_id"] for x in rows if x["status"] == "contradicted"]
        claim["status"] = "contradicted" if conflicts else "supported" if supported else "insufficient"
        claim["evidence_ids"] = conflicts or supported
        claim["material_conflict"] = bool(conflicts and supported)
        claim["reason"] = {"supported": "所提供材料在记录的主体、属性、数值及范围内支持此项主张；材料真实性与权威性未独立核验", "insufficient": "材料未完整覆盖主张；不据此认定虚假", "contradicted": "相关材料与主张存在明确不一致，需核对原材料或修正主张"}[claim["status"]]
    return claims
