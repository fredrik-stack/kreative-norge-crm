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
RULE_FIELDS={'category','subcategory','editorial_tags','internal_tags','phone_country','enrichment','place_mode'}
CATEGORY_NAMES={'musikk':'Musikk','film':'Film','kunst-design':'Kunst & Design','scenekunst':'Scenekunst','kreativ-teknologi':'Kreativ teknologi','litteratur':'Litteratur'}
SUBCATEGORIES={'musikk':('Artister & Band','Konsertarrangører','Musikere','Musikkbransjen'),'film':('Produsent','Regi & Manus','Foto/ Lys','Filmlyd','Filmproduksjon'),'kunst-design':('Visuell kunst','Grafisk design','Klesdesign'),'scenekunst':('Teater','Dans'),'kreativ-teknologi':(),'litteratur':()}


def contract():
 return {'version':VERSION,'sheets':SHEETS,'types':TYPES,'enrichment':ENRICHMENT,'filters':FILTERS,'categories':CATEGORY_NAMES,'subcategories':SUBCATEGORIES}


def ai_prompt():
 return ('Lag en XLSX-importpakke med metadata dc:identifier='+VERSION+'. Nøyaktig fire ark med følgende kolonner:\n'+
 '\n'.join(k+': '+', '.join(v) for k,v in SHEETS.items())+
 '\nKilde-ID er lokal i pakken, aldri en CRM-ID. Flere kontaktlinjer per person gir samme person_source_id. '
 'Person uten kontakt er gyldig. Kontakt-ID tilhører bare én person. Koblings-ID peker til samme aktør/person-par. '
 'Bevar kilde og råtekst; ikke finn på kontakt, identitet eller sted. Tomt betyr ikke oppgitt/bevar; false er et eksplisitt valg. '
 'Ingen godkjenning eller publisering skjer ved opplasting. Land for nasjonale telefonnumre må være eksplisitt. '
 'Aldri ta med Google-koordinater, midlertidige providerresultater, private CRM-notater eller avtaledata.\n')
