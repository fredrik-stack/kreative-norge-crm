"""One versioned schema feeds the package, AI prompt, parser and mapping UI."""
VERSION='KN_IMPORT/1'
SHEETS={
 'AKTØRER':('actor_source_id','name','org_number','email','phone','phone_country','category','subcategory','editorial_tags','internal_tags','description','website','is_published'),
 'PERSONER':('person_source_id','full_name','category','subcategory','editorial_tags','internal_tags','contact_source_id','contact_type','contact_value','contact_primary','contact_country'),
 'KOBLINGER':('link_source_id','actor_source_id','person_source_id','role','title','status','publish_person','contact_source_id','publish_contact'),
 'STEDER':('place_assignment_source_id','entity_type','entity_source_id','original_place_value','country_code','region','municipality','locality','kind','is_primary','is_public','provenance'),
}
TYPES={'AKTØRER':'actor','PERSONER':'person','KOBLINGER':'link','STEDER':'place'}
IDENTITIES=dict(zip(SHEETS,('actor_source_id','person_source_id','link_source_id','place_assignment_source_id')))
BOOLS={'is_published','contact_primary','publish_person','publish_contact','is_primary','is_public'}
PROFILES={'actor','person'}
ENRICHMENT=('NONE','TARGETED','EXTENDED')
FILTERS=('MISSING_CATEGORY','MISSING_SUBCATEGORY','PHONE_COUNTRY')
RULE_FIELDS={'category','subcategory','editorial_tags','internal_tags','phone_country','enrichment','place_mode','missing_place'}
CATEGORY_NAMES={'musikk':'Musikk','film':'Film','kunst-design':'Kunst & Design','scenekunst':'Scenekunst','kreativ-teknologi':'Kreativ teknologi','litteratur':'Litteratur'}
SUBCATEGORIES={'musikk':('Artister & Band','Konsertarrangører','Musikere','Musikkbransjen'),'film':('Produsent','Regi & Manus','Foto/ Lys','Filmlyd','Filmproduksjon'),'kunst-design':('Visuell kunst','Grafisk design','Klesdesign'),'scenekunst':('Teater','Dans'),'kreativ-teknologi':(),'litteratur':()}


def contract():
 return {'version':VERSION,'sheets':SHEETS,'types':TYPES,'enrichment':ENRICHMENT,'filters':FILTERS,'categories':CATEGORY_NAMES,'subcategories':SUBCATEGORIES}


PROMPT_REVISION = "2026-12-28.1"

# Public geographical advice for external tools. Editor must re-evaluate
# source-verified places against the currently active domain rules.
OFFICES = {
    "musikkontoretnord": "Nord", "musikkontorettempo": "Tempo",
    "musikkontoretbrak": "Brak", "musikkontoretstar": "STAR",
    "musikkontoretsorf": "SØRF", "musikkontoretoks": "ØKS",
    "musikkontoretmxst": "MØST",
}
AREAS = {
    "18": "Nordland", "55": "Troms", "56": "Finnmark", "2100": "Svalbard",
    "50": "Trøndelag", "15": "Møre og Romsdal", "46": "Vestland",
    "11": "Rogaland", "42": "Agder", "40": "Telemark", "33": "Buskerud",
    "39": "Vestfold", "03": "Oslo", "32": "Akershus", "34": "Innlandet", "31": "Østfold",
}


def ai_prompt():
    from pathlib import Path
    from crm.services.geography import DEFAULT_RULES
    from . import sources, storage
    prompt = Path(__file__).with_name("package_prompt.txt").read_text(encoding="utf-8")
    offices = []
    for slug, label in OFFICES.items():
        areas = [AREAS[code] for _, code, tenant in DEFAULT_RULES if tenant == slug]
        offices.append(f"• Musikkontoret {label}    " + ", ".join(areas))
    return prompt.format(
        revision=PROMPT_REVISION, version=VERSION,
        columns="\n\n".join(sheet + "\n" + ", ".join(fields) for sheet, fields in SHEETS.items()),
        taxonomy="\n".join(key.ljust(19) + (", ".join(values) or "La subcategory være tom")
                           for key, values in SUBCATEGORIES.items()),
        offices="\n".join(offices),
        rows=f"{sources.MAX_ROWS:,}".replace(",", " "),
        characters=f"{sources.MAX_CELL:,}".replace(",", " "),
        size=min(sources.MAX_TEXT_BYTES, storage.MAX_FILE_BYTES) // (1024 * 1024),
    )
