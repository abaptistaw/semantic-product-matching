"""Regression and manually authored challenge tests (not external validation)."""
from pathlib import Path
import unittest
from unittest.mock import Mock
import numpy as np

from product_matching.constraints import extract
from product_matching.dataset import load_catalog, load_requests
from product_matching.i18n import translate_reason
from product_matching.matcher import Matcher
from product_matching.query import canonical_query

ROOT = Path(__file__).resolve().parents[1]

class V02Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(ROOT / "datasets/catalog.csv")
        cls.matcher = Matcher(cls.catalog)

    def test_original_noise_regressions(self):
        requests = load_requests(ROOT / "datasets/requests.csv")
        cases = [r for r in requests if r.split == "test" and r.scenario == "noise"]
        self.assertEqual(len(cases), 120)
        for r in cases:
            with self.subTest(request=r.id):
                result = self.matcher.match(r.text, "lexical_rules")
                self.assertEqual((result.status, result.selected_sku), (r.expected_status, r.expected_sku))

    def test_separate_manual_challenge(self):
        cases = load_requests(ROOT / "datasets/challenge.csv")
        self.assertEqual(len(cases), 45)
        for r in cases:
            with self.subTest(request=r.id):
                result = self.matcher.match(r.text, "lexical_rules")
                self.assertEqual((result.status, result.selected_sku), (r.expected_status, r.expected_sku))

    def test_decimal_repair_is_explicit(self):
        c = extract("conductor marca Cablera 2 ; 5 mm2 rojo cobre PVC", self.matcher.brands)
        self.assertEqual(c.attrs["section"], "2.5")
        self.assertTrue(c.notes[0].startswith("decimal punctuation repaired: "))
        r = self.matcher.match("conductor marca Cablera 2 ; 5 mm2 rojo cobre PVC", "lexical_rules")
        self.assertEqual(r.notes, c.notes)

    def test_multiple_separators_abstain(self):
        r = self.matcher.match("conductor Cablera 1 ; 2 ; 5 mm2 rojo cobre PVC", "lexical_rules")
        self.assertEqual(r.status, "review")
        self.assertIn("ambiguous decimal separators", r.explanation)

    def test_sku_digits_not_bearing_series(self):
        product = next(p for p in self.catalog if p.category == "bearing")
        self.assertEqual(self.matcher.match(product.sku, "lexical_rules").selected_sku, product.sku)

    def test_canonical_keeps_missing_values_missing(self):
        q = canonical_query("térmico Voltara de dos polos 16 amperios", self.matcher.brands)
        self.assertIn("16A", q)
        self.assertIn("bipolar", q)
        self.assertNotIn("curva", q.lower())

    def test_hybrid_embeds_both_views_and_respects_constraints(self):
        products = [p for p in self.catalog if p.sku in ("INT-0062", "INT-0067")]
        embedder = Mock()
        embedder.embed.return_value = np.array([[1.,0.],[0.,1.]], dtype=np.float32)
        matcher = Matcher(products, embedder, np.array([[1.,0.],[0.,1.]],dtype=np.float32))
        query = "térmico marca Voltara de dos polos, 16 amperios, curva C"
        result = matcher.match(query, "hybrid")
        self.assertEqual(result.selected_sku, "INT-0067")
        embedder.embed.assert_called_once_with([query, canonical_query(query, matcher.brands)])

    def test_translation_preserves_numeric_evidence(self):
        self.assertEqual(translate_reason("amps: requested 16, catalog 20"), "amperaje: solicitado 16, catálogo 20")
        self.assertEqual(translate_reason("Missing mandatory attributes or brand: curve"), "Falta especificar: curva")
        self.assertEqual(translate_reason("Exact SKU", "en"), "Exact SKU")
