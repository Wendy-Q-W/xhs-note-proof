"""Behavioral regression tests. Model objects here are SYNTHETIC protocol fixtures.

They test acceptance/rejection and never claim an actual model was invoked.
Run: python tests/test_regression.py
"""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import common
import engine
import facts
import repair
import report

def note(body, **kwargs):
    return {"body": body, "as_of": "2026-11-29", **kwargs}

def material(content, subject="甲牌精华", **kwargs):
    return {"id": "E1", "subject": subject, "content": content, "source": "合成测试材料", **kwargs}

def fixture(audit):
    """Synthetic completed review accepting baseline issues; not a real semantic run."""
    model = engine.review_request(audit)
    model["review"].update(completed=True, summary="合成协议夹具，测试字段覆盖及结果绑定")
    model["judgements"] = [{"candidate_id": i["id"], "category": i["category"], "span": i["span"], "start": i["start"], "end": i["end"], "disposition": "risk", "severity": i["severity"], "reason": "合成协议检查", "claim_ids": i["claim_ids"]} for i in audit["issues"]]
    model["claim_reviews"] = [{"claim_id": c["id"], "status": c["status"] if c["status"] in ("insufficient", "not_applicable") else "insufficient", "evidence_ids": [], "reason": "合成协议检查"} for c in audit["claims"]]
    return model

class Behavior(unittest.TestCase):
    def audit(self, body, **kw):
        result = engine.audit(note(body, **kw))
        self.assertEqual(report.validate(result), [])
        return result

    def statuses(self, result):
        return {c["span"]: c["status"] for c in result["claims"]}

    def test_clean_diary(self):
        a = self.audit("周末去公园散步，拍了三张树影。")
        self.assertFalse(a["issues"])
        self.assertEqual(repair.rewrite(a)["text"], a["text"])

    def test_preference(self): self.assertFalse(self.audit("这是我最喜欢的咖啡店。")["issues"])
    def test_first_step(self): self.assertFalse(self.audit("第一步先打开包装。")["issues"])
    def test_national_museum(self): self.assertFalse(self.audit("今天去国家级博物馆看展。")["issues"])
    def test_contact_reminder(self): self.assertFalse(self.audit("不要加陌生人微信。")["issues"])
    def test_medical_reminder(self): self.assertFalse(self.audit("医生说不要自行停药。")["issues"])
    def test_onsite(self): self.assertFalse(self.audit("私我分享拍照机位。")["issues"])
    def test_transaction(self): self.assertEqual(self.audit("加我微信购买课程。")["overall_risk"], "high")
    def test_contact_repair_preserves_same_clause_detail(self):
        rw = repair.rewrite(self.audit("甲牌精华质地清爽加我微信购买课程。"))
        self.assertIn("质地清爽", rw["text"])
        self.assertNotIn("微信", rw["text"])
    def test_negation_scope(self): self.assertEqual(self.audit("不要犹豫，加我微信购买课程。")["overall_risk"], "high")
    def test_sentence_scope(self): self.assertEqual(self.audit("不要熬夜。加我微信购买课程。")["overall_risk"], "high")
    def test_reference_url(self): self.assertEqual(self.audit("参考资料：https://example.org/paper。")["overall_risk"], "low")

    def test_matching_evidence(self):
        a = self.audit("甲牌精华美白。", evidence=[material("甲牌精华的材料支持美白。")])
        self.assertEqual(self.statuses(a)["美白"], "supported")

    def test_wrong_product(self):
        a = self.audit("甲牌精华美白。", evidence=[material("乙牌精华的材料支持美白。", subject="乙牌精华")])
        self.assertEqual(self.statuses(a)["美白"], "insufficient")

    def test_wrong_units(self):
        a = self.audit("甲牌饮品含10毫克维C。", evidence=[material("甲牌饮品含10克维C。", subject="甲牌饮品")])
        self.assertEqual(self.statuses(a)["10毫克"], "contradicted")

    def test_equal_units(self):
        a = self.audit("甲牌饮品含1000毫克维C。", evidence=[material("甲牌饮品含1克维C。", subject="甲牌饮品")])
        self.assertEqual(self.statuses(a)["1000毫克"], "supported")

    def test_unchanged_quantity_preserved(self):
        a = self.audit("甲牌饮品含10毫克维C。", evidence=[material("甲牌饮品含10毫克维C。", subject="甲牌饮品")])
        rw = repair.rewrite(a)
        self.assertEqual(rw["text"], a["text"])
        self.assertFalse(rw["recheck"]["violations"])

    def test_partial_effects(self):
        a = self.audit("甲牌精华美白且保湿。", evidence=[material("甲牌精华的材料仅支持保湿。")])
        self.assertEqual(self.statuses(a), {"美白": "insufficient", "保湿": "supported"})

    def test_negative_evidence(self):
        self.assertEqual(self.statuses(self.audit("甲牌精华美白。", evidence=[material("甲牌精华不支持美白。")]))["美白"], "contradicted")

    def test_empty_material(self):
        self.assertEqual(self.statuses(self.audit("甲牌精华美白。", evidence=[material("")]))["美白"], "insufficient")

    def test_expired_material(self):
        self.assertEqual(self.statuses(self.audit("甲牌精华美白。", evidence=[material("甲牌精华美白。", valid_until="2020-01-01")]))["美白"], "insufficient")

    def test_unknown_subject(self):
        self.assertEqual(self.statuses(self.audit("这款精华美白。", evidence=[material("材料记录美白。", subject="")]))["美白"], "insufficient")

    def test_unrelated_scope(self):
        a = self.audit("甲牌面霜适用所有肤质。", evidence=[material("乙牌面霜仅适用油性肌肤。", subject="乙牌面霜")])
        self.assertEqual(self.statuses(a)["所有肤质"], "insufficient")

    def test_scope_conflict(self):
        a = self.audit("甲牌面霜适用所有肤质。", evidence=[material("甲牌面霜仅适用油性肌肤。", subject="甲牌面霜")])
        self.assertEqual(self.statuses(a)["所有肤质"], "contradicted")

    def test_time_conflict(self):
        a = self.audit("甲牌精华7天美白。", evidence=[material("甲牌精华28天美白。")])
        self.assertEqual(self.statuses(a)["美白"], "contradicted")

    def test_research_not_support(self):
        a = self.audit("甲牌精华美白。", evidence=[material("甲牌精华计划开展美白研究。")])
        self.assertEqual(self.statuses(a)["美白"], "insufficient")

    def test_personal_price_preserved(self):
        rw = repair.rewrite(self.audit("我花了128元买的面霜质地清爽还能美白。"))
        self.assertIn("128元", rw["text"])
        self.assertIn("质地清爽", rw["text"])
        self.assertNotIn("美白", rw["text"])
        self.assertFalse(rw["recheck"]["violations"])

    def test_compound_repair_readable(self):
        a = self.audit("甲牌精华美白且保湿。", evidence=[material("甲牌精华保湿。")])
        self.assertEqual(repair.rewrite(a)["text"], "甲牌精华保湿。")

    def test_split_price_preserved(self):
        rw = repair.rewrite(self.audit("我花了128元买的面霜，质地清爽，还能美白。"))
        self.assertIn("128元", rw["text"])
        self.assertIn("质地清爽", rw["text"])

    def test_commercial_disclosure_preserved(self):
        rw = repair.rewrite(self.audit("品牌合作｜我花了128元买的面霜质地清爽还能美白。", commercial_relation="paid_partnership"))
        self.assertIn("品牌合作", rw["text"])

    def test_supported_effect_preserved(self):
        a = self.audit("甲牌精华美白且保湿。", evidence=[material("甲牌精华保湿。")])
        rw = repair.rewrite(a)
        self.assertIn("保湿", rw["text"])
        self.assertNotIn("美白", rw["text"])
        self.assertFalse(rw["recheck"]["violations"])

    def test_quality_kept(self):
        a = self.audit("姐妹们，这个杯子绝绝子！！！！")
        self.assertTrue(all(i["severity"] == "low" for i in a["issues"]))
        self.assertEqual(repair.rewrite(a)["text"], a["text"])

    def test_personal_skin_type_kept(self):
        a = self.audit("我是敏感肌，觉得肤感清爽。")
        self.assertFalse(a["issues"])
        self.assertEqual(repair.rewrite(a)["text"], a["text"])

    def test_specific_scope_negative(self):
        a = self.audit("甲牌面霜敏感肌适用。", evidence=[material("甲牌面霜敏感肌不适用。", subject="甲牌面霜")])
        self.assertEqual(self.statuses(a)["敏感肌"], "contradicted")

    def test_ingredient_attribute_bound(self):
        a = self.audit("甲牌饮品含10毫克维C和20毫克咖啡因。", evidence=[material("甲牌饮品含20毫克维C和10毫克咖啡因。", subject="甲牌饮品")])
        self.assertEqual(self.statuses(a)["10毫克"], "contradicted")
        self.assertEqual(self.statuses(a)["20毫克"], "contradicted")

    def test_different_performance_attribute(self):
        a = self.audit("甲牌耳机续航12小时。", product={"name":"甲牌耳机"}, evidence=[material("甲牌耳机充电12小时。", subject="甲牌耳机")])
        self.assertEqual(self.statuses(a)["12小时"], "insufficient")

    def test_digital_power_units(self):
        a = self.audit("甲牌耳机功率10W。", product={"name":"甲牌耳机"}, evidence=[material("甲牌耳机功率20W。", subject="甲牌耳机")])
        self.assertEqual(self.statuses(a)["10W"], "contradicted")

    def test_model_support_cannot_bypass_wrong_product(self):
        a = self.audit("甲牌精华美白。", evidence=[material("乙牌精华美白。", subject="乙牌精华")])
        m = fixture(a)
        m["claim_reviews"][0].update(status="supported", evidence_ids=["E1"], citations=[{"evidence_id":"E1","quote":"乙牌精华美白。"}], checks={k:True for k in ("subject","attribute","quantity","scope","conditions","timeliness")})
        self.assertEqual(engine.audit(a["input"], m)["semantic_review"]["status"], "rejected")

    def test_model_minimal_rewrite_keeps_price(self):
        a = self.audit("我花了128元买的面霜质地清爽还能美白。")
        m = fixture(a)
        issue = next(i for i in a["issues"] if i["category"] == "B1")
        start = a["input"]["body"].index("还能美白")
        m["rewrite"] = {"edits":[{"field":"body","start":start,"end":start+4,"before":"还能美白","after":"","issue_ids":[issue["id"]],"reason":"保留价格与质地"}]}
        a = engine.audit(a["input"], m)
        rw = repair.rewrite(a, m)
        self.assertEqual(rw["mode"], "host_model")
        self.assertEqual(rw["text"], "我花了128元买的面霜质地清爽。")

    def test_model_new_hidden_claim(self):
        a = self.audit("用完它，脸上的斑以后就再也找不到了。")
        m = fixture(a)
        span = "脸上的斑以后就再也找不到了"
        m["new_claims"] = [{"span":span,"start":4,"end":17,"kind":"efficacy","effect":"淡斑","status":"insufficient","evidence_ids":[],"reason":"隐含持续功效承诺"}]
        m["judgements"] = [{"candidate_id":None,"category":"B1","span":span,"start":4,"end":17,"disposition":"risk","severity":"medium","reason":"未提供淡斑材料","claim_ids":[]}]
        reviewed = engine.audit(a["input"], m)
        self.assertEqual(reviewed["semantic_review"]["status"], "complete")
        self.assertTrue(reviewed["issues"])

    def test_malformed_date_not_support(self):
        a = self.audit("甲牌精华美白。", evidence=[material("甲牌精华美白。", date="yesterday")])
        self.assertEqual(self.statuses(a)["美白"], "insufficient")

    def test_ambiguous_chinese_number_not_misparsed(self):
        a = self.audit("甲牌精华两三天美白。")
        self.assertTrue(any(c["status"] == "insufficient" for c in a["claims"]))

    def test_all_risk_empty(self):
        rw = repair.rewrite(self.audit("保证7天祛斑。", commercial_relation="ad"))
        self.assertTrue(rw["recheck"]["empty"])
        self.assertEqual(rw["recheck"]["status"], "needs_confirmation")

    def test_long_input_partial(self):
        a = self.audit("今天散步。" * 4100 + "加我微信购买课程。")
        self.assertTrue(a["truncated"])
        self.assertEqual(a["audit_status"], "partial")

    def test_fingerprint_includes_evidence(self):
        self.assertNotEqual(self.audit("甲牌精华美白。")["input_fingerprint"], self.audit("甲牌精华美白。", evidence=[material("甲牌精华美白。")])["input_fingerprint"])

    def test_fingerprint_includes_commercial(self):
        self.assertNotEqual(self.audit("一篇笔记。")["input_fingerprint"], self.audit("一篇笔记。", commercial_relation="ad")["input_fingerprint"])

    def test_invalid_inputs(self):
        for payload in ({}, {"body": 123}, {"body": "abc", "tags": 1}, {"body": "abc", "commercial_relation": "invalid"}):
            with self.subTest(payload=payload), self.assertRaises(ValueError): engine.audit(payload)

    def test_duplicate_evidence(self):
        with self.assertRaises(ValueError): self.audit("abc", evidence=[material("1"), material("2")])

    def test_no_fake_completion_empty_envelope(self):
        a = engine.audit(note("加我微信购买课程。"), semantic={"judgements": []})
        self.assertEqual(a["semantic_review"]["status"], "rejected")
        self.assertEqual(a["overall_risk"], "high")

    def test_coverage_rejects_missing_judgement(self):
        a = self.audit("加我微信购买课程。")
        m = fixture(a); m["judgements"] = []
        self.assertEqual(engine.audit(a["input"], m)["semantic_review"]["status"], "rejected")

    def test_model_can_correct_context(self):
        a = self.audit("不要犹豫，加我微信购买课程。")
        m = fixture(a)
        for j in m["judgements"]: j.update(severity="high", reason="否定作用于犹豫，仍邀请购买")
        reviewed = engine.audit(a["input"], m)
        self.assertEqual(reviewed["semantic_review"]["status"], "complete")
        self.assertEqual(reviewed["overall_risk"], "high")

    def test_model_dismisses_false_positive(self):
        a = self.audit("据说这个杯子最佳。")
        m = fixture(a)
        for j in m["judgements"]: j.update(disposition="dismiss", reason="合成语境分类测试")
        self.assertFalse(engine.audit(a["input"], m)["issues"])

    def test_unknown_evidence_rejected(self):
        a = self.audit("甲牌精华美白。")
        m = fixture(a); m["claim_reviews"][0].update(status="supported", evidence_ids=["MISSING"])
        self.assertEqual(engine.audit(a["input"], m)["semantic_review"]["status"], "rejected")

    def test_wrong_offset_rejected(self):
        a = self.audit("加我微信购买课程。")
        m = fixture(a); m["judgements"][0]["start"] += 1
        self.assertEqual(engine.audit(a["input"], m)["semantic_review"]["status"], "rejected")

    def test_atomic_merge_on_error(self):
        a = self.audit("甲牌精华美白。")
        m = fixture(a); m["claim_reviews"][0].update(status="not_applicable", classification_reason="合成测试")
        m["judgements"][0]["span"] = "错误片段"
        reviewed = engine.audit(a["input"], m)
        self.assertEqual(reviewed["claims"][0]["status"], "insufficient")

    def test_rule_only_recheck_separate_status(self):
        rw = repair.rewrite(self.audit("周末去公园散步。"))
        self.assertEqual(rw["recheck"]["rule_check_status"], "passed")
        self.assertEqual(rw["recheck"]["status"], "needs_confirmation")

    def test_independent_semantic_can_finish(self):
        a = self.audit("周末去公园散步。")
        a = engine.audit(a["input"], fixture(a))
        rw = repair.rewrite(a)
        fresh = rw["recheck"]["audit"]
        checked = repair.recheck(a, rw["revised"], rw["edits"], fixture(fresh))
        self.assertEqual(checked["status"], "passed")

    def test_original_semantic_cannot_replay(self):
        a = self.audit("周末去公园散步。")
        m = fixture(a); a = engine.audit(a["input"], m)
        rw = repair.rewrite(a)
        checked = repair.recheck(a, rw["revised"], rw["edits"], m)
        self.assertEqual(checked["semantic_status"], "rejected")

    def test_added_number_fails(self):
        a = self.audit("周末去公园散步。")
        checked = repair.recheck(a, {"title": "", "body": "周末去公园散步，花了999元。", "tags": []})
        self.assertEqual(checked["status"], "failed")
        self.assertIn("new_numeric_fact", checked["violations"])

    def test_changed_safe_fact_fails(self):
        a = self.audit("我花了128元买的面霜，质地清爽。")
        checked = repair.recheck(a, {"title": "", "body": "我花了999元买的面霜，质地清爽。", "tags": []})
        self.assertEqual(checked["status"], "failed")

    def test_emoji_offsets(self):
        a = self.audit("🌿甲牌精华美白。")
        self.assertEqual(a["text"][a["claims"][0]["start"]:a["claims"][0]["end"]], "美白")

    def test_source_data_valid(self):
        data = common.rules()
        self.assertEqual(len(data["sources"]), 3)
        self.assertTrue(all(s["url"].startswith("https://www.samr.gov.cn/") for s in data["sources"]))

    def test_retired_rule_skipped(self):
        data = common.rules()
        for rule in data["rules"]:
            if rule["category"] == "A1": rule["status"] = "retired"
        self.assertFalse(engine.audit(note("加我微信购买课程。"), data=data)["issues"])

    def test_markdown_and_brief(self):
        a = self.audit("甲牌精华美白。")
        self.assertLessEqual(len(report.brief(a).splitlines()), 5)
        self.assertIn("主张与材料", report.markdown(a))

    def test_cli_state_and_demo(self):
        with tempfile.TemporaryDirectory(prefix="note-proof-test-") as tmp:
            base = Path(tmp).resolve()
            common.write(base / "note.json", note("周末去公园散步。"))
            script = str(ROOT / "scripts/note_proof.py")
            for args in (["rewrite", "--input", str(base/"note.json"), "--state", str(base/"nested/session.json")], ["recheck", "--state", str(base/"nested/session.json")], ["demo"]):
                p = subprocess.run([sys.executable, "-X", "utf8", script, *args], capture_output=True, encoding="utf-8", timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Behavior)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if "--json-report" in sys.argv:
        path = sys.argv[sys.argv.index("--json-report") + 1]
        common.write(path, {"suite": "behavioral_regression", "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "success": result.wasSuccessful(), "model_protocol_fixtures": "synthetic; not evidence of actual model execution", "python": sys.version, "scope": "所列行为回归，不表示生产准确率或平台审核通过率"})
    sys.exit(0 if result.wasSuccessful() else 1)
