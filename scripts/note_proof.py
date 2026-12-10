#!/usr/bin/env python3
"""种草有据: audit / rewrite / recheck / demo / validate. No external packages."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, VERSION, digest, read, write
import engine
import repair
import report

def emit(result, args):
    content = json.dumps(result, ensure_ascii=False, indent=2) if args.format == "json" else report.brief(result) if args.format == "brief" else report.markdown(result)
    if args.out:
        write(args.out, content)
    else:
        print(content)

def save_state(path, value):
    if path:
        write(path, {"state_version": "1.0", "integrity": digest(value), "result": value})

def load_state(path):
    state = read(path)
    if state.get("integrity") != digest(state.get("result")):
        raise ValueError("状态完整性检查失败；请用原始输入重新审计")
    return state["result"]

def main():
    parser = argparse.ArgumentParser(description="种草有据｜内容电商笔记审校与保真改写")
    parser.add_argument("--version", action="version", version="xhs-note-proof " + VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("audit", "rewrite", "recheck"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--input", help="输入JSON；audit/rewrite为笔记，recheck为此前结果")
        cmd.add_argument("--state", help="会话状态路径，父目录自动创建")
        cmd.add_argument("--model-output", help="当前阶段宿主语义输出JSON")
        cmd.add_argument("--recheck-model-output", help="rewrite可选：改写文本的独立语义输出JSON")
        cmd.add_argument("--review-request", help="写出当前阶段的语义审查请求骨架")
        cmd.add_argument("--format", choices=("json", "markdown", "brief"), default="brief")
        cmd.add_argument("--out")
    sub.add_parser("demo")
    validate = sub.add_parser("validate")
    validate.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        if args.command == "demo":
            for case in read(ROOT / "examples/cases.json"):
                audit = engine.audit(case["input"])
                print("【" + case["name"] + "】")
                print(report.brief({"audit": audit, "rewrite": repair.rewrite(audit)}))
                print()
            return 0
        if args.command == "validate":
            errors = report.validate(read(args.input))
            print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False))
            return 1 if errors else 0
        model = read(args.model_output) if args.model_output else None
        if args.command in ("audit", "rewrite"):
            if not args.input:
                raise ValueError("请提供 --input note.json")
            audit = engine.audit(read(args.input), semantic=model)
            result = {"audit": audit}
            if args.command == "rewrite":
                result["rewrite"] = repair.rewrite(audit, model, read(args.recheck_model_output) if args.recheck_model_output else None)
            if args.review_request:
                write(args.review_request, engine.review_request(audit))
        else:
            if args.input:
                result = read(args.input)
            elif args.state:
                result = load_state(args.state)
            else:
                raise ValueError("recheck需要 --state 或此前JSON结果 --input")
            if not result.get("rewrite") or not result.get("audit"):
                raise ValueError("复检需要 audit 与 rewrite")
            rw = result["rewrite"]
            rw["recheck"] = repair.recheck(result["audit"], rw["revised"], rw["edits"], semantic=model)
            rw["notice"] = rw["recheck"]["notice"]
            if args.review_request:
                if rw["recheck"]["audit"] is None:
                    raise ValueError("空改写没有可审查正文")
                write(args.review_request, engine.review_request(rw["recheck"]["audit"]))
        errors = report.validate(result)
        if errors:
            raise ValueError("输出校验失败：" + "；".join(errors))
        save_state(args.state, result)
        emit(result, args)
        return 0
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(json.dumps({"error": str(exc), "action": "检查输入、材料与当前阶段语义请求；未宣称检查通过"}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
