"""Canonical query expansion from observed attributes only (no catalog lookup)."""
from .constraints import extract, normalize
from .dataset import POLES, SEALS

CATEGORY = {"switch":"interruptor","bearing":"rodamiento","laptop":"notebook","cable":"cable","bolt":"tornillo"}

def canonical_query(text, brands):
    """Return a second retrieval view without inventing unknown fields.

    Only extracted facts enter this view. The raw request is retained as
    a separate embedding so unmodeled wording is not silently discarded.
    """
    c = extract(text, brands)
    if c.problems or not c.category or not c.attrs:
        return normalize(text)
    parts = [CATEGORY[c.category]]
    if c.brand:
        parts.append(c.brand)
    attrs = c.attrs
    def add(key, prefix="", suffix="", mapping=None):
        if key in attrs:
            value=attrs[key]
            parts.append(prefix+(mapping.get(value,value) if mapping else value)+suffix)
    if c.category == "switch":
        add("poles",mapping=POLES)
        add("amps",suffix="A")
        add("curve",prefix="curva ")
    elif c.category=="bearing":
        add("series")
        add("seal",mapping=SEALS)
        add("clearance",prefix="juego ")
    elif c.category=="laptop":
        add("ram",prefix="RAM ",suffix="GB")
        add("storage",prefix="SSD ",suffix="GB")
        add("screen",prefix="pantalla ",suffix=" pulgadas")
    elif c.category=="cable":
        add("section",suffix=" mm2")
        add("color")
        add("material")
    elif c.category=="bolt":
        if "diameter" in attrs and "length" in attrs:
            parts.append(f"M{attrs['diameter']} x {attrs['length']} mm")
        else:
            add("diameter",prefix="diámetro ",suffix=" mm")
            add("length",prefix="largo ",suffix=" mm")
        add("material")
    if c.sku:
        parts.append(c.sku)
    return " ".join(parts)
