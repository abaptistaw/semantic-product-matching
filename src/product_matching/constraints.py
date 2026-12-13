"""Conservative Spanish attribute grammar for the five synthetic families."""
import re
import unicodedata
from decimal import Decimal
from .schema import Constraints

FAMILY_PATTERNS = {
    "switch": r"\b(?:interruptor(?:es)?|termico|termco|termomagnetico)\b",
    "bearing": r"\b(?:rodamiento(?:s)?|ruliman(?:es)?)\b",
    "laptop": r"\b(?:notebook|laptop|portatil|computadora)\b",
    "cable": r"\b(?:cable(?:s)?|conductor|condutor)\b",
    "bolt": r"\b(?:tornillo(?:s)?|perno(?:s)?|preno)\b",
}
SKU_RE = r"\b[A-Z]{3}-\d{4}\b"

def normalize(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"(?<=\d)\s*[,\.]\s*(?=\d)", ".", text)

def tokens(text):
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", normalize(text))

# The lab's synthetic noise generator can replace decimal commas with
# semicolons. Only repair a single split numeric dimension immediately
# preceding an unambiguous dimension unit, never arbitrary punctuation.
# A real purchasing workflow must ask the user to confirm this assumption.
DAMAGED_DECIMAL = re.compile(r"(?<![\w.])(?P<whole>\d{1,2})\s*;\s*(?P<fraction>\d{1,2})(?=\s*(?:mm2\b|pulgadas?\b|\"))")

def repair_decimal(text, category):
    if category not in ("cable", "laptop"):
        return text, (), ()
    matches = list(DAMAGED_DECIMAL.finditer(text))
    if not matches:
        return text, (), ()
    if len(matches) != 1 or re.search(r"\d+\s*;\s*\d+\s*;\s*\d+", text):
        return text, (), ("ambiguous decimal separators",)
    m = matches[0]
    value = m.group("whole") + "." + m.group("fraction")
    return text[:m.start()] + value + text[m.end():], (f"decimal punctuation repaired: {m.group(0)} -> {value}",), ()

def canonical_number(x):
    return format(Decimal(x).normalize(), "f")

def extract(text, brands):
    t = normalize(text)
    families = [c for c,pat in FAMILY_PATTERNS.items() if re.search(pat,t)]
    issues = []
    if re.search(r"\b(?:sin|excepto|no|alternativa|o bien)\b",t):
        issues.append("negation or alternatives require manual review")
    if len(families)>1:
        issues.append("multiple product families")
    cat = families[0] if len(families)==1 else None
    if re.search(r"(?<![\w])-\d+\s*(?:mm2|mm|pulgadas?|gb|tb|a|amperios?|polos?)\b",t):
        issues.append("negative technical value")
    if re.search(r"\b(?:o|u)\s+(?:\d+(?:[.,]\d+)?|[a-z])\b",t):
        issues.append("alternatives require manual review")
    skus = set(re.findall(SKU_RE,text.upper()))
    if len(skus)>1:
        issues.append("multiple SKUs")
    sku = next(iter(skus)) if len(skus)==1 else None
    if not families and sku:
        cat={"INT":"switch","ROD":"bearing","LAP":"laptop","CAB":"cable","TOR":"bolt"}.get(sku[:3])
    t, notes, decimal_issues = repair_decimal(t, cat)
    issues.extend(decimal_issues)
    # Explicit unknown brand is retained and fails the catalog comparison.
    known = {normalize(b):b for b in brands}
    found = {b for b in known if re.search(r"(?<!\w)"+re.escape(b)+r"(?!\w)",t)}
    found.update(re.findall(r"\bmarca\s+([a-z0-9]+)",t))
    if len(found)>1:
        issues.append("multiple brands")
    brand = next(iter(found)) if len(found)==1 else None
    # SKU digits are identifiers, not bearing series or numeric attributes.
    t = re.sub(SKU_RE, " ", t, flags=re.IGNORECASE)
    a = {}
    def set_values(key, values):
        values = set(values)
        if len(values)>1:
            issues.append(f"conflicting {key}")
        elif values:
            a[key] = next(iter(values))
    def capture(key,pat,fn=lambda x:x):
        set_values(key,[fn(x) for x in re.findall(pat,t)])
    if cat=="switch":
        poles = {"unipolar":"1","bipolar":"2","tripolar":"3","tetrapolar":"4","un":"1","uno":"1","dos":"2","tres":"3","cuatro":"4"}
        set_values("poles",[poles[x] for x in re.findall(r"\b(unipolar|bipolar|tripolar|tetrapolar)\b",t)] + [poles.get(x,x) for x in re.findall(r"\b(\d+|un|uno|dos|tres|cuatro)\s*(?:polos?\b|p\b)",t)])
        capture("amps",r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:amperios?|a)\b",canonical_number)
        capture("curve",r"\bcurva\s+([a-z])\b",str.upper)
    elif cat=="bearing":
        capture("series",r"\b(\d{4})\b")
        seals={"abierto":"open","sellado goma":"rubber","blindado metal":"metal","sellado hibrido":"hybrid"}
        set_values("seal",[value for label,value in seals.items() if re.search(r"\b"+label+r"\b",t)])
        capture("clearance",r"\b(?:juego|holgura)\s+(c\d|cn)\b",str.upper)
    elif cat=="laptop":
        set_values("ram",[canonical_number(x) for x in re.findall(r"\bram\s*(\d+(?:\.\d+)?)\s*gb\b",t)+re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*gb\s*(?:de\s+)?ram\b",t)])
        set_values("storage",[canonical_number(str(Decimal(n)*(1000 if u=="tb" else 1))) for n,u in re.findall(r"\b(?:ssd|disco)\s*(\d+(?:\.\d+)?)\s*(gb|tb)\b",t)])
        capture("screen",r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:pulgadas?|\u0022)",canonical_number)
    elif cat=="cable":
        capture("section",r"(?<![\w.])(\d+(?:\.\d+)?)\s*mm2\b",canonical_number)
        capture("color",r"\b(rojo|azul|negro|verde|blanco)\b")
        capture("material",r"\b(cobre\s+(?:pvc|xlpe)|aluminio\s+(?:pvc|xlpe))\b",lambda x:x.split()[0]+" "+x.split()[1].upper())
        if "material" not in a and re.search(r"\b(cobre|aluminio|pvc|xlpe)\b",t):
            issues.append("incomplete cable material/insulation")
    elif cat=="bolt":
        dimensions=re.findall(r"\bm(\d+)\s*x\s*(\d+)\s*mm\b",t)
        set_values("diameter",[d for d,l in dimensions]+re.findall(r"\bdiametro\s*(\d+)\s*mm\b",t))
        set_values("length",[l for d,l in dimensions]+re.findall(r"\blargo\s*(\d+)\s*mm\b",t))
        capture("material",r"\b(acero|inoxidable)\b")
    return Constraints(cat,brand,sku,a,tuple(issues),notes)

def validate(c, p):
    reasons = []
    if c.category and c.category!=p.category:
        reasons.append("different product family")
    if c.brand and c.brand!=normalize(p.brand):
        reasons.append("different brand")
    if c.sku and c.sku!=p.sku:
        reasons.append("different SKU")
    for key,value in c.attrs.items():
        if key not in p.attrs:
            reasons.append(f"{key}: unknown in catalog")
        elif p.attrs[key]!=value:
            reasons.append(f"{key}: requested {value}, catalog {p.attrs[key]}")
    return tuple(reasons)
