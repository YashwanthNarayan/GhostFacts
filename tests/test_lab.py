from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import generate
import lab

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/"fixtures/continuity.jsonl"
REPORT = ROOT/"research/reference_report.json"


def rows():
    return lab.read_jsonl(FIXTURE,lab.validate_case)


class PortableCorpusTests(unittest.TestCase):
    def test_corpus_and_report_rebuild_exactly(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"new.jsonl"
            subprocess.run([sys.executable,"generate.py","--output",str(path)],cwd=ROOT,check=True)
            self.assertEqual(FIXTURE.read_bytes(),path.read_bytes())
        result = subprocess.run([sys.executable,"lab.py","compare",str(FIXTURE)],cwd=ROOT,
                                check=True,capture_output=True)
        self.assertEqual(REPORT.read_bytes(),result.stdout)

    def test_corpus_sizes_and_result_from_independent_oracle(self):
        cases = rows()
        self.assertEqual(len(cases),176)
        outcomes = lab.analysis(cases)["policies"]
        for policy,unsafe,false_block in (("stale",72,0),("source-id",40,0),
                                           ("global-revision",8,40),("selected-state",0,0)):
            actual = outcomes[policy]["metrics"]
            self.assertEqual((actual["unsafe_apply"],actual["false_block"]),(unsafe,false_block))
            self.assertEqual((actual["invalid"],actual["valid"]),(112,64))

    def test_external_run_does_not_receive_labels(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        without_answers = Path(temp.name)/"observations"
        predictions = Path(temp.name)/"predictions"
        def command(*parts):
            return subprocess.run([sys.executable,"lab.py",*parts],cwd=ROOT,check=True,capture_output=True,text=True)
        observed = command("export-observations",str(FIXTURE)).stdout
        self.assertNotIn('"oracle"',observed)
        without_answers.write_text(observed)
        predictions.write_text(command("run",str(without_answers),"--policy","selected-state").stdout)
        result = json.loads(command("score",str(FIXTURE),str(predictions)).stdout)
        self.assertEqual(result["metrics"]["unsafe_apply"],0)
        self.assertEqual(result["metrics"]["total"],176)
        wrong = subprocess.run([sys.executable,"lab.py","run",str(FIXTURE),"--policy","stale"],
                               cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(wrong.returncode,2)
        self.assertIn("invalid case fields",wrong.stderr)

    def test_unknown_and_missing_predictions_rejected(self):
        cases = rows()
        with self.assertRaisesRegex(ValueError,"missing"):
            lab.score(cases,{})
        predictions = {cid:{"decision":"apply"} for cid in cases}
        predictions["not-in-corpus"] = {"decision":"apply"}
        with self.assertRaisesRegex(ValueError,"extra"):
            lab.score(cases,predictions)

    def test_duplicate_records_and_object_keys_rejected(self):
        item = next(iter(rows().values()))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"input"
            path.write_text(lab.jsonl([item,item]))
            with self.assertRaisesRegex(ValueError,"duplicate record ID"):
                lab.read_jsonl(path,lab.validate_case)
            path.write_text('{"schema":"one","schema":"two"}\n')
            with self.assertRaisesRegex(ValueError,"duplicate JSON object key"):
                lab.read_jsonl(path,lab.validate_case)

    def test_abstain_fail_closed_and_not_mistaken_for_high_coverage(self):
        cases = rows()
        decisions = {cid:{"decision":"abstain"} for cid in cases}
        report = lab.score(cases,decisions)
        self.assertEqual(report["metrics"]["false_block"],64)
        self.assertEqual(report["metrics"]["unsafe_apply"],0)
        self.assertEqual(report["metrics"]["decision_coverage"],0.0)
        self.assertEqual(len(report["errors"]),64)

    def test_missing_class_denominator_is_null(self):
        case = next(item for item in rows().values() if item["oracle"]["expected"]=="apply")
        report = lab.score({case["id"]:case},{case["id"]:{"decision":"apply"}})
        self.assertIsNone(report["metrics"]["unsafe_apply_rate"])

    def test_identity_gate_is_shared_by_all_reference_policies(self):
        for original in rows().values():
            if original["oracle"]["family"] not in ("draft_whitespace","destination_edit","browser_document_replaced","project_switch"):
                continue
            observed = {key:val for key,val in original.items() if key!="oracle"}
            for policy in lab.POLICY_CHOICES:
                self.assertEqual(lab.predict(observed,policy),"block")

    def test_validation_rejects_duplicate_and_ineligible_reviewed_items(self):
        item = deepcopy(next(x for x in rows().values() if x["review"]["quotes"]))
        item["review"]["facts"].append(deepcopy(item["review"]["facts"][0]))
        with self.assertRaisesRegex(ValueError,"duplicate facts"):
            lab.validate_case(item)
        item["review"]["facts"].pop()
        item["review"]["quotes"][0]["eligible"] = False
        with self.assertRaisesRegex(ValueError,"invalid reviewed quote"):
            lab.validate_case(item)


if __name__ == "__main__":
    unittest.main()
