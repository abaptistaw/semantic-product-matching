import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

from product_matching.constraints import extract, normalize
from product_matching.dataset import generate, write_data, load_catalog, load_requests
from product_matching.embeddings import OllamaEmbeddings, EmbeddingError
from product_matching.evaluation import evaluate
from product_matching.matcher import Matcher
from product_matching.schema import Product, Request

class DatasetTests(unittest.TestCase):
    def test_reproducibility_and_integrity(self):
        a,b=generate()
        self.assertEqual((len(a),len(b)),(5000,1000))
        self.assertEqual((a,b),generate())
        self.assertEqual(len({p.sku for p in a}),5000)
        self.assertEqual(len({r.id for r in b}),1000)
        self.assertEqual(len([r for r in b if r.split=="test"]),800)
        self.assertEqual(len([r for r in b if r.split=="calibration"]),200)
        self.assertTrue(all(r.expected_sku in {p.sku for p in a} for r in b if r.expected_status=="match"))

    def test_encoding_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=write_data(tmp)
            self.assertEqual(a,load_catalog(Path(tmp)/"catalog.csv"))
            self.assertEqual(b,load_requests(Path(tmp)/"requests.csv"))

    def test_reject_duplicate(self):
        p=Product("INT-0001","switch","X","x",{})
        with self.assertRaises(ValueError):
            Matcher([p,p])

class RulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog,cls.requests=generate()
        cls.matcher=Matcher(cls.catalog)

    def check(self,text,status,sku=None):
        result=self.matcher.match(text,"lexical_rules")
        self.assertEqual(result.status,status,result.explanation)
        self.assertEqual(result.selected_sku,sku)
        return result

    def test_switch_paraphrase(self):
        self.check("térmico marca Voltara dos polos 16 amperios curva C","match","INT-0067")

    def test_ambiguous(self):
        self.check("interruptor bipolar marca Voltara 16 A","review")
    def test_missing_brand(self):
        self.check("interruptor bipolar 16A curva C","review")
    def test_unknown_brand(self):
        self.check("térmico marca Desconocida dos polos 16A curva C","no_match")
    def test_unavailable_current(self):
        self.check("interruptor bipolar Voltara 999A curva C","no_match")
    def test_conflicting_values(self):
        self.check("interruptor bipolar Voltara 16A 20A curva C","review")
    def test_negation(self):
        self.check("interruptor bipolar Voltara 16A curva C no curva D","review")
    def test_exact_code_conflict(self):
        self.check("INT-0067 interruptor bipolar Voltara 20A curva C","review")
    def test_unknown_sku(self):
        self.check("INT-9999","no_match")
    def test_exact_code(self):
        self.check("INT-0067","match","INT-0067")
    def test_multiple_families(self):
        self.check("interruptor y rodamiento marca Voltara","review")
    def test_empty(self):
        self.check("   ","review")
    def test_unknown_category(self):
        self.check("quiero un artículo","review")
    def test_unknown_catalog_values_rejected(self):
        p=Product("INT-0001","switch","Voltara","interruptor Voltara",{"amps":"16","curve":"C"})
        result=Matcher([p]).match("interruptor bipolar Voltara 16A curva C","lexical_rules")
        self.assertEqual(result.status,"no_match")
    def test_unit_and_decimal(self):
        c=extract("conductor marca Cablera, 2,5 mm² rojo cobre PVC",{"Cablera"})
        self.assertEqual(c.attrs,{"section":"2.5","color":"rojo","material":"cobre PVC"})
        self.assertEqual(normalize("Térmico"),"termico")
    def test_storage_units_decimal(self):
        c=extract("portátil marca Bytevia 16 GB de RAM disco 1 TB display 15,6 pulgadas",{"Bytevia"})
        self.assertEqual(c.attrs,{"ram":"16","storage":"1000","screen":"15.6"})
    def test_incomplete_cable_material(self):
        self.check("cable marca Cablera 2.5 mm2 rojo cobre","review")
    def test_case_aliases(self):
        for cat in {"switch","bearing","laptop","cable","bolt"}:
            r=next(r for r in self.requests if r.category==cat and r.scenario=="paraphrase")
            self.check(r.text,"match",r.expected_sku)

class SemanticTests(unittest.TestCase):
    def test_batch_and_normalization(self):
        e=OllamaEmbeddings(batch_size=2)
        with patch.object(e,"_request",side_effect=[{"embeddings":[[3,4],[0,2]]},{"embeddings":[[1,0]]}]) as api:
            a=e.embed(["a","b","c"])
        self.assertEqual(a.shape,(3,2))
        np.testing.assert_allclose(np.linalg.norm(a,axis=1),1)
        self.assertEqual(api.call_count,2)
        self.assertEqual(api.call_args_list[0].args[0],"/api/embed")
        self.assertEqual(api.call_args_list[0].args[1]["input"],["a","b"])
        self.assertFalse(api.call_args_list[0].args[1]["truncate"])
    def test_invalid_vector(self):
        for invalid in ({"embeddings":[[0,0]]},{"embeddings":[[float("nan"),2]]},{"embeddings":[]},{}):
            e=OllamaEmbeddings()
            with patch.object(e,"_request",return_value=invalid):
                with self.assertRaises(EmbeddingError):
                    e.embed(["a"])
    def test_cache_digest(self):
        with tempfile.TemporaryDirectory() as f:
            e=OllamaEmbeddings()
            with patch.object(e,"digest",return_value="digest-A"), patch.object(e,"embed",return_value=np.array([[1.,0.]],dtype=np.float32)) as embed:
                a,hit=e.cached_index(["a"],f)
                self.assertFalse(hit)
                b,hit=e.cached_index(["a"],f)
                self.assertTrue(hit)
                np.testing.assert_array_equal(a,b)
                self.assertEqual(embed.call_count,1)
            with patch.object(e,"digest",return_value="digest-B"),patch.object(e,"embed",return_value=np.array([[0.,1.]],dtype=np.float32)):
                self.assertFalse(e.cached_index(["a"],f)[1])
    def test_missing_model(self):
        e=OllamaEmbeddings()
        with patch.object(e,"_request",return_value={"models":[]}):
            with self.assertRaises(EmbeddingError):
                e.digest()
    def test_semantic_no_fabricated_fallback(self):
        catalog,_=generate()
        with self.assertRaises(ValueError):
            Matcher(catalog).match("interruptor","semantic")
    def test_hybrid_rejects_top_semantic_conflict(self):
        # Mock numerical vectors intentionally; not an AI benchmark.
        wrong=Product("INT-0001","switch","Voltara","Interruptor bipolar Voltara 20A curva C",{"poles":"2","amps":"20","curve":"C"})
        right=Product("INT-0002","switch","Voltara","Térmico Voltara de dos polos 16A curva C",{"poles":"2","amps":"16","curve":"C"})
        m=Matcher([wrong,right],vectors=np.array([[1,0],[0.6,0.8]],dtype=np.float32))
        q=np.array([1,0],dtype=np.float32)
        text="Interruptor bipolar Voltara 16A curva C"
        self.assertEqual(m.match(text,"semantic",query_vector=q).selected_sku,wrong.sku)
        self.assertEqual(m.match(text,"hybrid",query_vector=q).selected_sku,right.sku)
    def test_metrics(self):
        p=Product("INT-0001","switch","Voltara","interruptor Voltara",{})
        r=[Request("r","INT-0001",p.sku,"match","code","switch","test"),
            Request("s","INT-9999",None,"no_match","absent","switch","test")]
        report,records=evaluate(Matcher([p]),r,["exact"])
        self.assertEqual(report["methods"]["exact"]["accuracy_all"],1)
        self.assertEqual(report["methods"]["exact"]["coverage"],.5)
        self.assertEqual(len(records),2)

if __name__=="__main__":
    unittest.main()
