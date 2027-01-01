"""Independent, page-local support for editorial placement, never a text generator."""
import re
from . import matching, schema

# An action governs its object. A keyword elsewhere on the page, in the
# actor name, or in the description proposed by the model supplies no evidence.
_CREATE = {"lager", "skaper", "utvikler", "produserer", "utformer", "designer"}
_PUBLISH = {"utgir", "publiserer", "skriver", "formidler"}
_SCREEN = r"(?:dokumentar|spille|kort)?film(?:er|produksjon|opptak)?"
_RESERVED = re.compile(r"\b(?:sommerens|årets|i kveld|denne|dette|neste|en gang|enkelt\w*|"
                       r"eier\w*|konsern\w*|billetter|omtal\w*|andres?|gjennomførte|"
                       r"opphørt|tidligere|også hos|på vegne|midlertidig|\d+)\b")


def _tokens(label):
    return re.findall(r"\w+", label.casefold().replace("&", " og "))


def _specialty(body):
    # Derive subjects from the live contract, not from a closed set of
    # recognised sentences. A practice must be asserted by the actor.
    fact = re.fullmatch(r"(?:arbeider|jobber) (?:fast |profesjonelt )?med (.+)|"
                        r"spesialiserer (?:oss|seg) (?:på|i) (.+)", body)
    if not fact:
        return
    subject = _tokens(fact[1] or fact[2])
    if len(subject) < 1:
        return
    matches = [(parent, None) for parent, label in schema.CATEGORY_NAMES.items()
               if _tokens(label) == subject]
    for parent, labels in schema.SUBCATEGORIES.items():
        for label in labels:
            # Working *with* artists or producers is not the same as being one.
            if label not in {"Musikere","Artister & Band","Konsertarrangører","Produsent","Musikkbransjen"} and _tokens(label) == subject:
                matches.append((parent, label))
    if len(matches) == 1:
        return (*matches[0], False, False)


def _placement(verb, obj):
    """Domain, specialisation, confidence of each. Unknown objects abstain."""
    if verb in {"utgir", "gir", "spiller", "komponerer", "produserer"}:
        if verb == "gir":
            if not obj.startswith("ut "):
                return
            obj = obj[3:]
        if re.fullmatch(r"egen musikk(?: som (?:et )?band)?", obj):
            return "musikk", "Artister & Band", True, obj.endswith("band")
        if verb == "spiller" and re.fullmatch(r"som (?:studio)?musikere(?: på innspillinger)?", obj):
            return "musikk", "Musikere", True, True
    if verb in _CREATE | {"utfører", "skriver", "regisserer", "er"}:
        if verb == "er":
            if re.fullmatch(r"(?:en )?filmprodusent(?: for (?:norske )?"+_SCREEN+r")?", obj):
                return "film", "Produsent", True, True
            return
        if verb == "regisserer" and re.fullmatch(_SCREEN, obj):
            return "film", "Regi & Manus", True, True
        if match := re.fullmatch(r"(lyddesign|lyd|filmmusikk|manus|lyssetting|foto|regi) "
                                 r"(?:på|til|for) "+_SCREEN, obj):
            if verb == "skriver" and match[1] != "manus":
                return
            child = {"manus":"Regi & Manus", "regi":"Regi & Manus", "foto":"Foto/ Lys",
                     "lyssetting":"Foto/ Lys"}.get(match[1], "Filmlyd")
            return "film", child, True, match[1] != "filmmusikk"
    if verb in _CREATE:
        if re.fullmatch(r"(?:interaktive|digitale) (?:kunstinstallasjoner|kunstopplevelser|spill)", obj):
            return "kreativ-teknologi", None, True, False
        if re.fullmatch(r"(?:skulpturer|malerier|grafikk)(?: i (?:bronse|tre|stein))?", obj):
            return "kunst-design", "Visuell kunst", True, True
        if re.fullmatch(r"(?:klær|kleskolleksjoner)(?: i (?:ull|lin|bomull))?", obj):
            return "kunst-design", "Klesdesign", True, True
        if re.fullmatch(r"(?:visuelle identiteter|trykksaker|logoer)(?: og trykksaker)?", obj):
            return "kunst-design", "Grafisk design", False, False
    if verb in _PUBLISH and re.fullmatch(r"(?:diktsamlinger|romaner|bøker)(?: og romaner)?", obj):
        return "litteratur", None, True, False


def supported(name, proof, leads, passages, unsafe, denial):
    """Find all placements on cited pages, including credible competing activities."""
    parent = leads.get("category", {}).get("value")
    if parent not in schema.SUBCATEGORIES:
        return {}
    child = leads.get("subcategory", {})
    actor = matching.normalized_name(name)
    evidence, veto = {}, set()
    for url, text in proof.items():
        for sentence, usable in passages(text):
            if denial.search(sentence):
                veto.update(re.findall(r"\b\w{4,}\b", sentence))
            if not usable or unsafe.search(sentence) or _RESERVED.search(sentence):
                continue
            subject, _, body = sentence.partition(" ")
            if sentence.startswith(actor+" "):
                body = sentence[len(actor)+1:]
            elif subject != "vi":
                continue
            verb, _, obj = body.partition(" ")
            match = _specialty(body) or _placement(verb, obj)
            if match:
                evidence.setdefault(url, []).append((obj, *match))

    results = {"category": {}, "subcategory": {}}
    for url, activities in evidence.items():
        for obj, subject, detail, direct, specific in activities:
            if subject not in schema.CATEGORY_NAMES:
                continue
            terms = _tokens(obj) + _tokens(schema.CATEGORY_NAMES[subject]) + _tokens(detail or "")
            if veto.intersection(terms):
                continue
            for field, label, certain in (("category", subject, direct), ("subcategory", detail, specific)):
                lead = leads.get(field)
                if not lead or url not in lead["urls"]:
                    continue
                if field == "subcategory" and (detail not in schema.SUBCATEGORIES[subject]
                        or child["value"] not in schema.SUBCATEGORIES[parent]):
                    continue
                # Only present an uncited-by-value alternative alongside
                # another supported placement. Never invent a new default.
                options = results[field]
                origin = "MODEL" if label == lead["value"] else "OFFICIAL"
                item = dict(value=label, urls=[url], provider=origin)
                if not certain or origin != "MODEL":
                    item["review"] = True
                if label not in options or options[label].get("review"):
                    options[label] = item
    return results
