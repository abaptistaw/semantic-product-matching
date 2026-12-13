"""Deterministic synthetic catalog and labelled requests. No commercial data."""
import csv
import itertools
import json
import random
from pathlib import Path

from .schema import Product, Request

SEED = 20261213
SPECS = {
    "switch": {
        "brands": ("Voltara", "Electrixa", "Nordvolt", "Kivora", "Ampelon"),
        "attrs": {"poles": ("1","2","3","4"), "amps": ("6","10","13","16","20","25","32","40","50","63"), "curve": ("B","C","D","K","Z")},
    },
    "bearing": {
        "brands": ("Rotavia","Mekora","Axilon","Norteksa","Beralux"),
        "attrs": {"series": tuple(str(x) for x in range(6200,6210)), "seal": ("open","rubber","metal","hybrid"), "clearance": ("C2","CN","C3","C4","C5")},
    },
    "laptop": {
        "brands": ("Bytevia","Nexora","Computeksa","Lumitek","Novalap"),
        "attrs": {"ram": ("4","8","12","16","32"), "storage": ("128","256","320","500","512","640","750","1000","1024","2000"), "screen": ("13.3","14","15.6","17.3")},
    },
    "cable": {
        "brands": ("Cablera","Cobrevia","Flexora","Alumek","Wirevia"),
        "attrs": {"section": ("0.5","0.75","1","1.5","2.5","4","6","10","16","25"), "color": ("rojo","azul","negro","verde","blanco"), "material": ("cobre PVC","cobre XLPE","aluminio PVC","aluminio XLPE")},
    },
    "bolt": {
        "brands": ("Fixora","Tornavia","Metalix","Ferrolux","Anclora"),
        "attrs": {"diameter": ("4","5","6","8","10","12","14","16","18","20"), "length": ("10","15","20","25","30","40","50","60","80","100"), "material": ("acero","inoxidable")},
    },
}
PREFIX = {"switch":"INT","bearing":"ROD","laptop":"LAP","cable":"CAB","bolt":"TOR"}
POLES = {"1":"unipolar","2":"bipolar","3":"tripolar","4":"tetrapolar"}
SEALS = {"open":"abierto","rubber":"sellado goma","metal":"blindado metal","hybrid":"sellado hibrido"}

def describe(category, brand, a):
    if category == "switch":
        return f"Interruptor {POLES[a['poles']]} {brand} {a['amps']}A curva {a['curve']}"
    if category == "bearing":
        return f"Rodamiento {brand} {a['series']} {SEALS[a['seal']]} juego {a['clearance']}"
    if category == "laptop":
        return f"Notebook {brand} RAM {a['ram']}GB SSD {a['storage']}GB pantalla {a['screen']} pulgadas"
    if category == "cable":
        return f"Cable {brand} {a['section']} mm2 {a['color']} {a['material']}"
    return f"Tornillo {brand} M{a['diameter']} x {a['length']} mm {a['material']}"

def paraphrase(p):
    a = p.attrs
    b = p.brand
    if p.category == "switch":
        words = {"1":"un","2":"dos","3":"tres","4":"cuatro"}
        return f"térmico marca {b} de {words[a['poles']]} polos, {a['amps']} amperios, curva {a['curve']}" if a['poles'] != "1" else f"térmico marca {b} de un polo {a['amps']} amperios curva {a['curve']}"
    if p.category == "bearing":
        return f"rulimán marca {b}, ref {a['series']}, {SEALS[a['seal']]}, holgura {a['clearance']}"
    if p.category == "laptop":
        storage = "1 TB" if a["storage"] == "1000" else "2 TB" if a["storage"] == "2000" else f"{a['storage']} GB"
        return f"portátil marca {b} con {a['ram']} GB de RAM, disco {storage}, display {a['screen'].replace('.',',')} pulgadas"
    if p.category == "cable":
        return f"conductor marca {b}, {a['section'].replace('.',',')} mm², {a['color']}, {a['material']}"
    return f"perno marca {b}, diámetro {a['diameter']} mm, largo {a['length']} mm, {a['material']}"

def generate(seed=SEED):
    rng = random.Random(seed)
    catalog, requests = [], []
    for cat, s in SPECS.items():
        group = []
        keys = list(s["attrs"])
        for i, (brand, *vals) in enumerate(itertools.product(s["brands"], *s["attrs"].values()), 1):
            attrs = dict(zip(keys, vals))
            group.append(Product(f"{PREFIX[cat]}-{i:04}", cat, brand, describe(cat,brand,attrs), attrs))
        catalog.extend(group)
        chosen = rng.sample(group, 200)
        for i, p in enumerate(chosen):
            scenario = ""
            text = paraphrase(p)
            expected_sku, status = p.sku, "match"
            if i < 35:
                text = p.sku
                scenario = "code"
            elif i < 90:
                scenario = "paraphrase"
            elif i < 120:
                scenario = "noise"
                text = "Favor cotizar urgente: " + text.upper().replace(",", " ; ") + " gracias."
            elif i < 140:
                scenario = "typo"
                # A typo in the family name, not in mandatory specifications.
                text = text.replace("térmico","termco").replace("rulimán","ruliman").replace("portátil","portatil").replace("conductor","condutor").replace("perno","preno")
            elif i < 170:
                scenario = "ambiguous"
                status, expected_sku = "review", None
                text = {"switch":"interruptor", "bearing":"rodamiento", "laptop":"notebook", "cable":"cable", "bolt":"tornillo"}[cat] + " marca " + p.brand
            else:
                scenario = "unavailable"
                status, expected_sku = "no_match", None
                # Unlisted brand, declared explicitly, not a real manufacturer.
                text = text.replace(p.brand, "ZetaNoCatalogo")
            requests.append(Request(f"REQ-{PREFIX[cat]}-{i+1:03}",text,expected_sku,status,scenario,cat,"calibration" if i%5==0 else "test"))
    rng.shuffle(requests)
    return catalog, requests

def write_data(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    catalog, requests = generate()
    with (folder/"catalog.csv").open("w",encoding="utf-8",newline="") as f:
        w = csv.writer(f)
        w.writerow(["sku","category","brand","description","attributes_json"])
        for p in catalog:
            w.writerow([p.sku,p.category,p.brand,p.description,json.dumps(p.attrs,ensure_ascii=False,sort_keys=True)])
    with (folder/"requests.csv").open("w",encoding="utf-8",newline="") as f:
        w = csv.writer(f)
        w.writerow(["id","text","expected_sku","expected_status","scenario","category","split"])
        for r in requests:
            w.writerow([r.id,r.text,r.expected_sku or "",r.expected_status,r.scenario,r.category,r.split])
    return catalog, requests

def load_catalog(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        result = [Product(r["sku"],r["category"],r["brand"],r["description"],json.loads(r["attributes_json"])) for r in csv.DictReader(f)]
    if len({p.sku for p in result}) != len(result):
        raise ValueError("Duplicate SKU in catalog")
    return result

def load_requests(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return [Request(r["id"],r["text"],r["expected_sku"] or None,r["expected_status"],r["scenario"],r["category"],r["split"]) for r in csv.DictReader(f)]
