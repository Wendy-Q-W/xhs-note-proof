#!/usr/bin/env python3
"""Replay a recorded host review on synthetic notes. Does not invoke a model."""
import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import read, write
import engine
import repair
import report

def replay(out):
    recorded = ROOT / "examples/recorded-workflow"
    payload = read(recorded / "note.json")
    semantic = read(recorded / "semantic.json")
    audit = engine.audit(payload, semantic=semantic)
    if audit["semantic_review"]["status"] != "complete":
        raise ValueError("记录的原文语义结果未通过校验：" + str(audit["semantic_review"]))
    rewritten = repair.rewrite(audit, model=semantic)
    rewritten["recheck"] = repair.recheck(audit, rewritten["revised"], rewritten["edits"], read(recorded / "recheck-semantic.json"))
    rewritten["notice"] = rewritten["recheck"]["notice"]
    if rewritten["recheck"]["status"] != "passed":
        raise ValueError("记录流程复现失败：" + str(rewritten["recheck"]["violations"]))
    result = {"execution_mode": "recorded_review_replay", "notice": "复用2026-11-29已记录的宿主判断，仅验证协议与流程；本次没有调用模型", "audit": audit, "rewrite": rewritten}
    if report.validate(result):
        raise ValueError("复现输出契约校验失败")
    write(out / "result.json", result)
    write(out / "report.md", report.markdown(result))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "output/recorded-workflow")
    args = parser.parse_args()
    try:
        result = replay(args.out)
        print(result["notice"])
        print(report.brief(result))
        print("输出目录：" + str(args.out.resolve()))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
