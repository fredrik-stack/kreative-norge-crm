"""Authorize only the exact category membership delta in the committed plan."""
from crm.models import Category, Subcategory
from . import jobs, rules


def _list(value):
    return value if isinstance(value, list) else [value]


def prepare(profile):
    values = profile.values
    entity = profile.entity
    current = list(entity.categories.all()) if entity else []
    children = list(entity.subcategories.all()) if entity else []
    chosen, nested = current, children
    if values.get("category"):
        slugs = {rules.category_slug(item) for item in _list(values["category"])}
        chosen = list(Category.objects.filter(slug__in=slugs))
        if len(chosen) != len(slugs):
            raise jobs.DraftError("INVALID_CATEGORY")
    if values.get("subcategory"):
        names = set(_list(values["subcategory"]))
        nested = list(Subcategory.objects.filter(category__in=chosen, name__in=names))
        if len(nested) != len(names) or names != {item.name for item in nested}:
            raise jobs.DraftError("INVALID_CATEGORY")
    if (values.get("category") or values.get("subcategory")) and any(
            item.category_id not in {cat.pk for cat in chosen} for item in nested):
        raise jobs.DraftError("INVALID_CATEGORY")
    delta, before, after = {}, {}, {}
    for key, old, new in (("category", current, chosen), ("subcategory", children, nested)):
        old_ids = {row.pk for row in old}
        new_ids = {row.pk for row in new}
        if new_ids != old_ids:
            delta[key] = {"INSERT": sorted(new_ids - old_ids), "DELETE": sorted(old_ids - new_ids)}
        before[key] = sorted(row.name for row in old)
        after[key] = sorted(row.name for row in new)
    return delta, before, after


def apply(plan, profiles):
    for profile in profiles.values():
        for kind, change in plan["rows"][profile.ordinal].get("classification", {}).items():
            links = profile.entity.categories if kind == "category" else profile.entity.subcategories
            if change["DELETE"]:
                links.remove(*change["DELETE"])
            if change["INSERT"]:
                links.add(*change["INSERT"])
