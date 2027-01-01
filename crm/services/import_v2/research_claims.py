"""Bounded first-party activity evidence. Never use a profile link or model text as evidence."""
from dataclasses import dataclass
import re

from . import enrichment, matching, model_package, research_build, schema

_PREDICATE = r"(?:arrangerer|driver|tilbyr|formidler|viser|presenterer|produserer|samler|forvalter|har|er|ligger)"
UNSAFE = re.compile(
    r"\b(?:aldri|ikke|ingen|ingensteder|uten|tidligere|historisk\w*|gjest\w*|samarbeid\w*|"
    r"partner\w*|planlegg\w*|sjelden|avlyst|nedlagt|fram til|før|var|hadde|kunne|vil|skal|"
    r"størst\w*|eldst\w*|alltid|eneste|bare|dessverre|sluttet|unntatt|unngår|neppe|"
    r"avdeling\w*|ansatt\w*|grunnlegger\w*|medarbeider\w*|snart|bortsett|med mindre|kun|forutsatt)\b")
_YEAR = r"(?:(?:gjennom )?hele året|året rundt)"
_RESERVATION = re.compile(r"^(?:men |bortsett |med unntak |unntatt |(?:dette|det|tilbudet) gjelder |med forbehold |kun |bare )")
_OTHER = re.compile(r"\b(?:gjest\w*|avdeling\w*|partner\w*|samarbeid\w*|tidligere|historie|planer|eier\w*|morselskap\w*|konsern\w*|datterselskap\w*|intervju\w*)\b")
_DENIAL = re.compile(r"\b(?:ikke(?: lenger)?|aldri|ingen|sluttet|nedlagt|opphørt|avlyst)\b")
_PERSON_CONTEXT = re.compile(r"\b(?:styreleder|leder|innehaver|artisten|musikeren|daglig leder|kontaktperson|ansvarlig)\b", re.I)


def _possible_person(value, name):
    # The shared person matcher rejects full names. Also guard a single
    # attributed name, except for a location such as "i Bergen".
    for sentence in value.split(". "):
        body = re.sub(r"\b" + re.escape(name) + r"\b", "", sentence, flags=re.I)
        if _PERSON_CONTEXT.search(body) or re.search(r"(?<! i)(?<! på) [A-ZÆØÅ][a-zæøå-]+\b", body):
            return True
    return False


@dataclass(frozen=True)
class Fact:
    activity: str
    frequency: str = ""


def _fact(part):
    # Keep qualifiers attached to their own activity, including geographical
    # limitations. A year-round fact is not evidence for "every month".
    part = re.sub(r"^er (?:en )?arrangør av ", "arrangerer ", part)
    when = ""
    if match := re.fullmatch(r"(.+?) " + _YEAR, part):
        part, when = match[1], "year"
    elif match := re.fullmatch(r"(.+) (jevnlig|hver måned|hver uke|gjennom året)", part):
        part, when = match[1], match[2]
    elif match := re.fullmatch(r"(arrangerer|viser) (månedlige|ukentlige) (konserter|forestillinger|filmer)", part):
        part, when = match[1]+" "+match[3], "hver måned" if match[2] == "månedlige" else "hver uke"
    return Fact(part, when)


def _facts(name, text, *, source):
    """Keep the C3 subject/verb/object test and parse fronted time phrases."""
    actor = matching.normalized_name(name)
    text = matching.normalized_name(text)
    if not actor or len(text) > 700 or UNSAFE.search(text):
        return ()
    if text.startswith(actor + " "):
        body = text[len(actor)+1:]
    elif source and text.startswith("vi "):
        body = text[3:]
    elif match := re.fullmatch(r"(" + _YEAR + r") (" + _PREDICATE + r") (.+)", text):
        target = "vi" if source and match[3].startswith("vi ") else actor
        if not match[3].startswith(target + " "):
            return ()
        body = match[2] + " " + match[3][len(target)+1:] + " " + match[1]
        if " og " in body:  # A fronted qualifier must not migrate to only the last clause.
            return ()
    elif match := re.fullmatch(r"(konserter|forestillinger|utstillinger) arrangeres av (.+)", text):
        target = "oss" if source and match[2].startswith("oss") else actor
        if not (match[2] == target or match[2].startswith(target + " ")):
            return ()
        body = "arrangerer " + match[1] + match[2][len(target):]
    else:
        noun = next((noun for stem, noun in (("museum", "museet"), ("kulturhus", "kulturhuset"),
                    ("festival", "festivalen"), ("klubb", "klubben"), ("scene", "scenen"))
                    if actor.endswith((stem, noun))), None)
        if not noun:
            return ()
        if text.startswith(noun + " "):
            body = text[len(noun)+1:]
        elif source and (match := re.fullmatch(r"på " + noun + r" (" + _PREDICATE + r") vi (.+)", text)):
            body = match[1] + " " + match[2]
        else:
            return ()
    parts = re.split(r" og (?=" + _PREDICATE + r" )", body)
    if not all(re.fullmatch(_PREDICATE + r" .+", part) for part in parts):
        return ()
    return tuple(_fact(part) for part in parts)


def passages(text):
    """Keep a reservation on the next line with the sentence it qualifies."""
    sentences = [s for line in text.splitlines()
                 for s in re.split(r"(?<=[.!?])\s+", matching.normalized_name(line)) if s]
    ambiguous = False
    for i, sentence in enumerate(sentences):
        if _OTHER.search(sentence):
            # A guest's "vi" after a guest heading must not become our own.
            ambiguous = True
        qualified = i+1 < len(sentences) and _RESERVATION.match(sentences[i+1])
        if i+1 < len(sentences):
            following = sentences[i+1]
            if re.match(r"^(?:det|dette|slik|nå|tilbudet|ordningen|aktiviteten) ", following):
                qualified = qualified or _DENIAL.search(following)
        yield sentence.rstrip("."), not (ambiguous or qualified or sentence.endswith(("!", "?")))


def evidence(name, proof):
    """Index intact claims by their exact supporting page. No raw content leaves the worker."""
    facts, denied, negatives = {}, set(), []
    for url, text in proof.items():
        for line, usable in passages(text):
            if _DENIAL.search(line):
                # A denial is a veto only, never positive evidence. Distinguish
                # "we do not arrange festivals" from a denial about concerts.
                negatives.append(line)
                opposite = _DENIAL.sub("", line)
                denied.update(f.activity for f in _facts(name, opposite, source=True))
            if not usable:
                continue
            for fact in _facts(name, line, source=True):
                facts.setdefault(fact, set()).add(url)
                # A neutral summary may omit nonessential size adjectives.
                plain = re.sub(r"\b(?:store|små) (?=(?:saler|scener|rom|lokaler)\b)", "", fact.activity)
                facts.setdefault(Fact(plain, fact.frequency), set()).add(url)
    # A change of verb or a narrower seasonal exception can contradict a
    # positive statement. Shared topic can veto but never establish a fact.
    for fact in facts:
        topics = [word for word in fact.activity.split()[1:] if len(word) >= 5]
        for word in topics:
            stem = re.sub(r"(?:ene|er|en|et)$", "", word)
            if len(stem) >= 4 and any(re.search(r"\b"+re.escape(stem)+r"\w*\b", line)
                                      for line in negatives):
                denied.add(fact.activity)
    return facts, denied


def assess(name, lead, proof, index):
    """Only model sentences supported by cited evidence. Editorial nuance never replaces evidence."""
    value = lead["value"]
    urls = lead["urls"]
    if not urls:
        return None, "NO_VERIFIED_SOURCE"
    try:
        model_package._text(value, set(), name)
    except ValueError:
        return None, "UNSAFE"
    if (_possible_person(value, name) or not enrichment._description(value)
            or not research_build._description(value, "")
            or value.count(".") != len(value[:-1].split(". "))):
        return None, "UNSAFE"
    if not research_build._description(value, " ".join(proof.values())):
        return None, "COPY"
    claims, denied = index
    supported, sources, review = [], set(), False
    sentences = value[:-1].split(". ")
    for sentence in sentences:
        needed = _facts(name, sentence, source=False)
        if not needed:
            return None, "UNPARSED_OR_UNSAFE"
        sentence_sources = set()
        check = False
        for fact in needed:
            if fact.activity in denied:
                return None, "CONTRADICTION"
            support = claims.get(fact, set()).intersection(urls)
            if not support and fact.frequency == "jevnlig":
                # A specific cadence documents repeated events. The editor decides
                # if omitting the precise frequency conveys the intended meaning.
                for interval in ("hver måned", "hver uke"):
                    support.update(claims.get(Fact(fact.activity, interval), set()).intersection(urls))
                check = True
            if not support:
                break
            sentence_sources.update(support)
        else:
            sources.update(sentence_sources)
            supported.append(sentence + ".")
            review |= check
    if not supported:
        return None, "NO_SUPPORT"
    if len(supported) != len(sentences) and not all(s.startswith(name + " ") for s in sentences):
        return None, "DEPENDENT_SENTENCE"
    result = dict(lead, value=" ".join(supported), urls=[url for url in urls if url in sources])
    if review:
        result["review"] = True
        return result, "REVIEW"
    return result, "SUPPORTED" if len(supported) == len(sentences) else "PARTIAL"


# An editorial classification of permanent activity, not a translation of
# the actor name or an event calendar. Only current schema pairs may pass.
_ACTIVITIES = {
    "arrangerer konserter": ("musikk", "Konsertarrangører"),
    "driver et plateselskap": ("musikk", "Musikkbransjen"),
    "formidler musikk": ("musikk", None),
    "presenterer musikk": ("musikk", None),
    "viser filmer": ("film", None),
    "produserer filmer": ("film", "Filmproduksjon"),
    "viser malerier": ("kunst-design", "Visuell kunst"),
    "viser billedkunst": ("kunst-design", "Visuell kunst"),
    "viser teaterforestillinger": ("scenekunst", "Teater"),
    "produserer teaterforestillinger": ("scenekunst", "Teater"),
    "viser danseforestillinger": ("scenekunst", "Dans"),
    "formidler litteratur": ("litteratur", None),
}


def taxonomy(index, verified, *, name="", proof=None):
    from .research_activity import supported
    claims, denied = index
    parents, children = {}, {}
    for fact, sources in claims.items():
        if fact.activity not in _ACTIVITIES or fact.activity in denied:
            continue
        parent, child = _ACTIVITIES[fact.activity]
        if parent not in schema.SUBCATEGORIES:
            continue
        parents.setdefault(parent, set()).update(sources)
        if child in schema.SUBCATEGORIES[parent]:
            children.setdefault(child, set()).update(sources)

    # The first-party grammar can support a cited placement independently of
    # the tighter description parser. Keep deterministic local facts alongside it.
    model = supported(name, proof or {}, verified, passages, UNSAFE, _DENIAL)
    result = {}
    for key, candidates in (("category", parents), ("subcategory", children)):
        lead = verified.get(key, {})
        options = []
        for value, urls in candidates.items():
            if lead.get("value") == value and (cited := urls.intersection(lead["urls"])):
                options.append(dict(value=value, urls=sorted(cited), provider="MODEL"))
            else:
                options.append(dict(value=value, urls=sorted(urls), provider="OFFICIAL"))
        proposed = model.get(key, {})
        for value, item in proposed.items():
            if value in candidates:
                continue
            if key == "subcategory" and not any(value in schema.SUBCATEGORIES[p] for p in parents):
                continue
            if item["provider"] == "OFFICIAL" and not candidates and lead.get("value") not in proposed:
                continue
            options.append(item)
        if not options:
            continue
        if key == "category":
            for option in options:
                parents.setdefault(option["value"], set())
        if len(options) > 1:
            for option in options:
                option.pop("review", None)  # every alternative requires a choice
            result[key] = {"options": options}
        else:
            item = options[0]
            if key == "subcategory" and (len(parents)>1 or result["category"].get("review")):
                item["review"] = True
            result[key] = item
    return result
