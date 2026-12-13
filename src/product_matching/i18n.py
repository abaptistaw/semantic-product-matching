"""Presentation-only translations. Machine-readable statuses stay stable."""
import re

ATTRIBUTES = {
    "poles":"polos","amps":"amperaje","curve":"curva","series":"serie",
    "seal":"sellado","clearance":"holgura","ram":"RAM","storage":"almacenamiento",
    "screen":"pantalla","section":"sección","color":"color","material":"material",
    "diameter":"diámetro","length":"largo","brand":"marca"
}
REASONS = {
    "Empty request":"Solicitud vacía",
    "Exact SKU":"Código exacto",
    "SKU contradicts constraints":"El código contradice las características solicitadas",
    "No unambiguous known SKU":"No se encontró un código único conocido",
    "No lexical overlap":"No hay coincidencias textuales",
    "Rank-only baseline; may be incompatible":"Solo ordena por similitud; puede proponer un producto incompatible",
    "Unknown product family":"Familia de productos no reconocida",
    "Known SKU contradicts request":"El código conocido contradice la solicitud",
    "No catalog product satisfies extracted constraints":"Ningún producto del catálogo cumple los atributos extraídos",
    "Missing mandatory attributes or brand":"Faltan atributos obligatorios o la marca",
    "Unique candidate satisfying extracted constraints; human verification recommended":"Único candidato que cumple los atributos extraídos; se recomienda verificación humana",
    "different product family":"Familia de productos diferente",
    "different brand":"Marca diferente",
    "different SKU":"Código diferente",
    "negation or alternatives require manual review":"La negación o las alternativas requieren revisión",
    "alternatives require manual review":"Las alternativas requieren revisión",
    "multiple product families":"Varias familias de productos",
    "multiple SKUs":"Varios códigos de producto",
    "multiple brands":"Varias marcas",
    "negative technical value":"Valor técnico negativo",
    "ambiguous decimal separators":"Separadores decimales ambiguos",
    "incomplete cable material/insulation":"Material o aislamiento del cable incompleto",
}

def translate_reason(message, lang="es"):
    if lang=="en":
        return message
    if message in REASONS:
        return REASONS[message]
    if message.startswith("Missing mandatory attributes or brand: "):
        keys=message.split(": ",1)[1].split(", ")
        return "Falta especificar: "+", ".join(ATTRIBUTES.get(k,k) for k in keys)
    if message.startswith("decimal punctuation repaired: "):
        return "Se interpretó la puntuación decimal dañada: "+message.split(": ",1)[1]+". Verificar antes de usar la referencia."
    if message.startswith("conflicting "):
        key=message[len("conflicting "):]
        return "Valores contradictorios: "+ATTRIBUTES.get(key,key)
    match=re.fullmatch(r"([^:]+): requested (.*), catalog (.*)",message)
    if match:
        k,wanted,actual=match.groups()
        return f"{ATTRIBUTES.get(k,k)}: solicitado {wanted}, catálogo {actual}"
    match=re.fullmatch(r"([^:]+): unknown in catalog",message)
    if match:
        return f"{ATTRIBUTES.get(match[1],match[1])}: desconocido en el catálogo"
    match=re.fullmatch(r"(\d+) compatible candidates; manual selection required",message)
    if match:
        return f"{match[1]} candidatos compatibles; selección manual necesaria"
    if "; " in message:
        return "; ".join(translate_reason(m,lang) for m in message.split("; "))
    return message
