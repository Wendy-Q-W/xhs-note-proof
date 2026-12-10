#!/usr/bin/env python3
"""Repository checks and a reproducible, platform-neutral Skill archive."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import NAME, VERSION, read, write

CONTENT_DIRS = (".github", "assets", "docs", "examples", "references", "scripts", "templates", "tests", "tools")

def project_files():
    files = [p for p in ROOT.iterdir() if p.is_file() and p.suffix in (".md", ".json")]
    for directory in CONTENT_DIRS:
        files.extend(p for p in (ROOT / directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return sorted(set(files))

def check():
    errors = []
    metadata = read(ROOT / "project.json")
    if metadata["name"] != NAME or metadata["version"] != VERSION:
        errors.append("项目元数据与运行版本不一致")
    entry = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if not entry.startswith("---\n") or "name: " + NAME not in entry.split("---", 2)[1]:
        errors.append("SKILL.md frontmatter或name不正确")
    for p in project_files():
        relative = p.relative_to(ROOT).as_posix()
        try:
            if p.suffix == ".py":
                ast.parse(p.read_text(encoding="utf-8-sig"), filename=relative)
            elif p.suffix == ".json":
                read(p)
            elif p.suffix == ".md":
                text = p.read_text(encoding="utf-8")
                for link in re.findall(r"\]\(([^)]+)\)", text):
                    link = link.strip("<>")
                    if "://" in link or link.startswith(("#", "mailto:")):
                        continue
                    local = (p.parent / link.split("#")[0]).resolve()
                    if not local.is_relative_to(ROOT) or not local.exists():
                        errors.append(relative + ": 链接无效 " + link)
        except (ValueError, OSError, SyntaxError) as exc:
            errors.append(relative + ": " + str(exc))
    data = read(ROOT / "references/rules.json")
    source_ids = {s["id"] for s in data["sources"]}
    for rule in data["rules"]:
        if not set(rule["source_ids"]).issubset(source_ids):
            errors.append("规则引用了不存在的来源:" + rule["rule_id"])
    return errors

def skill_members():
    members = {"README.md": ROOT / "docs/skill-readme.md"}
    for name in ("SKILL.md", "LICENSE", "NOTICE.md", "VALIDATION.json", "examples/cases.json", "tests/test_regression.py", "docs/validation/baseline-2026-11-29.json", "docs/validation/host-workflow-2026-11-29.json"):
        members[name] = ROOT / name
    for directory in ("scripts", "references", "templates"):
        for p in (ROOT / directory).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                members[p.relative_to(ROOT).as_posix()] = p
    if len(members) > 30 or sum(p.stat().st_size for p in members.values()) > 40000000:
        raise ValueError("Skill导出超过30文件或40MB")
    return members

def bundle(out):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / (NAME + "-" + VERSION + ".zip")
    members = skill_members()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for relative, source in sorted(members.items()):
            # Fixed timestamps and permissions keep repeated exports reproducible.
            entry = zipfile.ZipInfo(NAME + "/" + relative, date_time=(2020, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, source.read_bytes())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP校验失败")
    manifest = {"name": NAME, "version": VERSION, "file_count": len(members), "uncompressed_bytes": sum(p.stat().st_size for p in members.values()), "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), "files": [{"path": r, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for r, p in sorted(members.items())]}
    write(out / (NAME + "-" + VERSION + ".manifest.json"), manifest)
    return archive, manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    build = sub.add_parser("bundle")
    build.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        if args.command == "check":
            errors = check()
            print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False, indent=2))
            return 1 if errors else 0
        archive, manifest = bundle(args.out)
        print(json.dumps({"archive": str(archive), "file_count": manifest["file_count"], "uncompressed_bytes": manifest["uncompressed_bytes"], "sha256": manifest["archive_sha256"]}, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
