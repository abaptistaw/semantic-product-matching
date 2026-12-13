"""Audit committed evidence without rerunning or fabricating model inference."""
import csv
import hashlib
import json
from pathlib import Path
import unittest

from product_matching.realistic import retrieval_metrics

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "benchmarks"

class ReleaseEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((REPORTS/"v03-real-realistic.json").read_text(encoding="utf-8"))
        with (REPORTS/"v03-real-realistic.csv").open(encoding="utf-8", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_data_hash_and_model_provenance(self):
        self.assertEqual(self.report["embedding_inference"], "real local Ollama")
        self.assertEqual(self.report["lab_version"], "0.3.0")
        for key, filename in [("gold_sha256","realistic.csv"),("catalog_sha256","catalog.csv")]:
            self.assertEqual(self.report[key], hashlib.sha256((ROOT/"datasets"/filename).read_bytes()).hexdigest())
        self.assertEqual(len(self.rows),700)
        self.assertEqual(len({(r["method"],r["id"]) for r in self.rows}),700)

    def test_rank_metrics_from_raw_csv(self):
        for method, aggregate in self.report["ranking"].items():
            rows=[r for r in self.rows if r["kind"]=="ranking" and r["method"]==method]
            values=[retrieval_metrics(json.loads(r["top10"]),json.loads(r["gold_skus"])) for r in rows]
            values=[v for v in values if v is not None]
            self.assertEqual(len(rows),100)
            self.assertEqual(len(values),80)
            for key in values[0]:
                self.assertAlmostEqual(sum(v[key] for v in values)/len(values),aggregate[key])
        for method, aggregate in self.report["decisions"].items():
            rows=[r for r in self.rows if r["kind"]=="decision" and r["method"]==method]
            self.assertEqual(len(rows),100)
            correct=0
            wrong=0
            for r in rows:
                gold=json.loads(r["gold_skus"])
                expected=gold[0] if r["expected_status"]=="match" else ""
                is_correct=r["status"]==r["expected_status"] and r["selected_sku"]==expected
                self.assertEqual(is_correct,r["correct"].lower()=="true")
                correct+=is_correct
                wrong+=r["status"]=="match" and not is_correct
            self.assertEqual(correct,aggregate["correct"])
            self.assertEqual(wrong,aggregate["incorrect_accepts"])

    def test_offline_reproducibility(self):
        indexed={(r["method"],r["id"]):r for r in self.rows}
        with (REPORTS/"offline-v03-realistic.csv").open(encoding="utf-8",newline="") as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),400)
        for row in rows:
            real=indexed[(row["method"],row["id"])]
            for key in ("gold_skus","top10","hit_at_1","hit_at_5","hit_at_10","status","selected_sku","correct"):
                self.assertEqual(row[key],real[key],(row["id"],row["method"],key))
