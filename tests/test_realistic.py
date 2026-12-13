import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import Mock
import numpy as np

from product_matching.dataset import load_catalog
from product_matching.matcher import Matcher
from product_matching.realistic import (Case, CharIndex, Ranker, load_cases, reciprocal_component, retrieval_metrics, run_cases)

ROOT=Path(__file__).resolve().parents[1]

class RealisticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=load_catalog(ROOT/"datasets/catalog.csv")
        cls.cases=load_cases(ROOT/"datasets/realistic.csv",cls.catalog)

    def test_frozen_gold(self):
        self.assertEqual(len(self.cases),100)
        self.assertEqual({s:sum(c.status==s for c in self.cases) for s in ("match","review","no_match")},{"match":60,"review":20,"no_match":20})
        self.assertEqual(hashlib.sha256((ROOT/"datasets/realistic.csv").read_bytes()).hexdigest(),"bda9bba2efefa838275d9eb125abbfa345468019a8ea6b77860aaf7ba4a60343")

    def test_metrics_unique(self):
        metrics=retrieval_metrics(["x","a","b"],["a"])
        self.assertEqual(metrics["hit_at_1"],0)
        self.assertEqual(metrics["hit_at_5"],1)
        self.assertEqual(metrics["mrr_at_10"],0.5)

    def test_metrics_ambiguous_partial(self):
        v=retrieval_metrics(["b","x","y"],["a","b","c"])
        self.assertEqual(v["hit_at_1"],1)
        self.assertAlmostEqual(v["set_recall_at_10"],1/3)
        self.assertIsNone(retrieval_metrics(["x"],[]))

    def test_char_typo(self):
        idx=CharIndex(["notebook Bytevia","cable Cablera"])
        self.assertGreater(idx.scores("notebok Byt evia")[0],idx.scores("notebok Byt evia")[1])

    def test_rank_ties_and_zero(self):
        score=reciprocal_component([2,2,0,1],True)
        self.assertEqual(score[0],score[1])
        self.assertEqual(score[2],0)
        self.assertGreater(score[0],score[3])

    def test_full_offline_structure(self):
        report,details=run_cases(Matcher(self.catalog),self.cases)
        self.assertEqual(len(details),400)
        self.assertEqual(set(report["ranking"]),{"word","char3","text_fusion"})
        self.assertEqual(report["ranking"]["char3"]["answerable"],80)
        self.assertEqual(report["ranking"]["char3"]["unique"]["answerable"],60)
        self.assertEqual(report["ranking"]["char3"]["ambiguous"]["answerable"],20)
        self.assertEqual(report["decisions"]["lexical_rules"]["count"],100)
        self.assertTrue(all(r["metrics"] is None for r in details if r["kind"]=="ranking" and r["expected_status"]=="no_match"))

    def test_no_gold_leakage(self):
        products=self.catalog[:20]
        ranker=Ranker(Matcher(products))
        a=Case("a","breaker Voltara 6A","switch","typo","match",("INT-0001",))
        b=Case("b",a.text,"bolt","absent","no_match",())
        rank_a=ranker.ranked(ranker.scores(a.text)["text_fusion"])
        rank_b=ranker.ranked(ranker.scores(b.text)["text_fusion"])
        self.assertEqual(rank_a,rank_b)

    def test_mock_semantic_comparison(self):
        products=self.catalog[:20]
        mat=np.tile(np.array([[1.,0.]],dtype=np.float32),(20,1))
        mat[1]=[0.,1.]
        matcher=Matcher(products,vectors=mat)
        case=Case("test","Voltara interruptor unipolar 6A curva C","switch","manual","match",("INT-0002",))
        q=np.array([[0.,1.]],dtype=np.float32)
        report,details=run_cases(matcher,[case],q,q)
        self.assertEqual(len(details),7)
        self.assertEqual(report["ranking"]["semantic"]["hit_at_1"],1)
        self.assertIn("retrieval_hybrid",report["ranking"])
        self.assertEqual(report["decisions"]["hybrid"]["correct"],1)
