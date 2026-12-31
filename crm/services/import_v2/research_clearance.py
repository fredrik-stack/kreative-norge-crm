"""C3. Only independently cleared subjects may leave the bounded BRREG path."""
import hashlib
import re

from . import research_registry

FORMS = frozenset("AS ASA SA ANS DA NUF STI FLI IKS KF FKF SF STAT KOMM FYLK".split())
RESTRICTED = re.compile(r"\b(?:enk|enkeltpersonforetak|enkeltmannsforetak)\b", re.I)


def valid(value):
    return (type(value) is dict and set(value) == {"kind", "form", "unit_digest", "parent_digest", "legal_digest"}
            and all(type(item) is str for item in value.values())
            and value["form"] in FORMS and value["kind"] in ("enhet", "underenhet", "operator")
            and all(re.fullmatch("[0-9a-f]{64}", value[key]) for key in ("unit_digest", "legal_digest"))
            and (value["parent_digest"] == "" if value["kind"] != "underenhet"
                 else bool(re.fullmatch("[0-9a-f]{64}", value["parent_digest"]))
                 and value["parent_digest"] != value["unit_digest"]))


def approved_name(clearance, name):
    """The exact registered spelling must be cleared independently of number and form."""
    return (isinstance(name, str) and bool(name.strip())
            and hashlib.sha256(name.encode()).hexdigest() == clearance.get("legal_digest"))


def matches(pin, number):
    return bool(research_registry._number(number) and hashlib.sha256(number.encode()).hexdigest() == pin)


def compatible(clearance, candidate):
    """The grant binds the independent decision to the frozen name, place and draft.
    An imported billing number can veto, but never establish, the relationship.
    """
    fields = candidate["fields"]
    number = fields.get("org_number")
    return (valid(clearance) and candidate["type"] == "actor" and not candidate.get("conflicts")
            and not RESTRICTED.search(fields.get("name") or "")
            and (not number or matches(clearance["unit_digest"], number)))


def lookup(case, private, authorize):
    """A pinned digest is a comparison value, never a search input or evidence."""
    c = case.get("clearance")
    if not valid(c) or RESTRICTED.search(case["name"]) or not authorize():
        raise PermissionError()
    return research_registry.lookup(case["name"], case["place"], private, authorize, clearance=c)


def network(run, ordinal):
    from . import site_search
    return _independent(run, ordinal) and site_search.frozen_actor_basis(run.draft_id, ordinal)


def _independent(run, ordinal):
    """Revalidate clearance at dispatch. Historical selections only allow local work.
    No broadening from an actor label, checkbox, CRM match or bare company number.
    """
    from . import research_automation as worker, research_package, rules
    if run.stop_code or not worker.designated(run.draft.job_id):
        return False
    basis = rules.effective(run.draft.payload)
    plan = research_package.for_run(run, basis)
    if not plan or plan.mode != "live" or ordinal not in plan.actors:
        return False
    actor = plan.actors[ordinal]
    return (actor["agreement"] == run.agreement_id
            and compatible(actor.get("clearance"), basis[ordinal])
            and worker.source_window(run, ordinal, run.requested_by_id)
            and worker.discovery_allowed(run, ordinal, run.requested_by_id))


def registry_basis(payload, candidate):
    from . import site_search
    return (site_search.actor_search_basis(payload, candidate)
            and not candidate.get("conflicts") and not candidate.get("problems")
            and not site_search.private_overlap(site_search.sensitive_terms(payload),
                                                candidate["fields"].get("name") or ""))


def legacy_allowed():
    """Old excerpt and operator manifests cannot attest to a non-ENK relationship."""
    return False
