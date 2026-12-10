"""Shared I/O and input contract for 种草有据. Python 3.9+, stdlib only."""
import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.1.0"
NAME = "xhs-note-proof"
RISK = {"low": 1, "medium": 2, "high": 3}
STATES = {"supported", "insufficient", "contradicted", "not_applicable"}
COMMERCIAL = {"ad", "sponsored", "paid_partnership", "brand_own", "gifted", "affiliate", "suspected"}
RELATIONS = COMMERCIAL | {"none", "unknown"}

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def write(path, value):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

def normalize(payload):
    if not isinstance(payload, dict):
        raise ValueError("输入必须是 JSON 对象")
    note = {}
    for field in ("title", "body"):
        value = payload.get(field, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError(field + " 必须是字符串")
        note[field] = value
    if not (note["title"].strip() or note["body"].strip()):
        raise ValueError("标题或正文至少一项非空")
    tags = payload.get("tags") or []
    if not isinstance(tags, list) or any(not isinstance(x, str) for x in tags):
        raise ValueError("tags 必须为字符串数组")
    note["tags"] = tags
    relation = payload.get("commercial_relation", "unknown")
    if relation not in RELATIONS:
        raise ValueError("commercial_relation 不在支持的枚举内")
    note["commercial_relation"] = relation
    for key in ("vertical", "content_type"):
        note[key] = str(payload.get(key) or "unknown")
    product = payload.get("product") or {}
    if not isinstance(product, dict):
        raise ValueError("product 必须为对象")
    for key in ("name", "model", "scope", "category"):
        if key in product and not isinstance(product[key], str):
            raise ValueError("product." + key + " 必须为字符串")
    aliases = product.get("aliases", [])
    if not isinstance(aliases, list) or any(not isinstance(x, str) for x in aliases):
        raise ValueError("product.aliases 必须为字符串数组")
    note["product"] = product
    evidence = payload.get("evidence") or []
    if not isinstance(evidence, list) or len(evidence) > 100:
        raise ValueError("evidence 必须是数组，最多100份")
    note["evidence"] = []
    ids = set()
    for index, item in enumerate(evidence, 1):
        if not isinstance(item, dict) or not isinstance(item.get("content", ""), str):
            raise ValueError("每份 evidence 必须是含文本 content 的对象")
        eid = item.get("id") or "E" + str(index)
        if not isinstance(eid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", eid) or eid in ids:
            raise ValueError("证据 id 非法或重复")
        ids.add(eid)
        entry = {"id": eid, "content": item.get("content", "")}
        for key in ("subject", "source", "url", "publisher", "date", "valid_until", "scope", "conditions", "type"):
            value = item.get(key, "")
            if isinstance(value, list):
                value = "、".join(str(x) for x in value)
            if not isinstance(value, str):
                raise ValueError("evidence." + key + " 必须为字符串或字符串数组")
            entry[key] = value
        note["evidence"].append(entry)
    if sum(len(x["content"]) for x in note["evidence"]) > 500000:
        raise ValueError("证据文本总长度不能超过500000字符")
    as_of = payload.get("as_of") or date.today().isoformat()
    date.fromisoformat(as_of)
    note["as_of"] = as_of
    return note

def document(note):
    parts, fields, cursor = [], {}, 0
    for name in ("title", "body", "tags"):
        value = " ".join(note[name]) if name == "tags" else note[name]
        if not value:
            continue
        if parts:
            parts.append("\n")
            cursor += 1
        fields[name] = {"start": cursor, "end": cursor + len(value), "text": value}
        parts.append(value)
        cursor += len(value)
    return "".join(parts), fields

def field_at(fields, start, end):
    for key, value in fields.items():
        if value["start"] <= start < end <= value["end"]:
            return key
    raise ValueError("片段偏移跨字段或越界")

def bounds(text, start, end, commas=True):
    stops = "。！？!?\n；;" + ("，," if commas else "")
    left, right = start, end
    while left > 0 and text[left - 1] not in stops:
        left -= 1
    while right < len(text) and text[right] not in stops:
        right += 1
    return left, right

def rules():
    data = read(ROOT / "references/rules.json")
    for rule in data["rules"]:
        for pattern in rule.get("patterns", []):
            re.compile(pattern)
    return data

def stripped(text):
    return re.sub(r"[\s，,。；;：:！!？?、（）()\[\]【】\"“”]", "", text).lower()
