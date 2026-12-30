# Import 2.0 del B – fra navn til dokumentert felt

**Mandat 30. desember 2026.** Prosjekteier ber om bedre automatisk
kildeinnhenting, med kvalitet, riktig virksomhet og redaksjonell tid som
mål. Bare staging. Ingen produksjon, skriving i etablerte profiler,
fullføring av eierjobber, endring av PUBLIC eller fordeling mellom kontorer.
Se [ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
og [ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md). Global står ved lag.
Nye søkeverktøy, nye kallplasser og nye feltformål krever egen beslutning.

## Førmåling og avvik

Main etter #231 er `43eb1ee`. Staging har `bba1a9e` og skjema 0077.
Forskjellen er dokumentasjon. Den innloggede gjennomgangen i skrivebordsappen
viste treff og klikkbar kilde på fem kort. På fire kort var hovedkategori
tom og underkategorien skjult. På det siste var begge synlige. Køen teller
alle uavklarte avhengigheter mens aktivt kort trekker fra blant annet
entydige stedsforslag. Direkte Chrome viste innlogget kontor før Del B.
Ved ny økt svarte ikke nettlesertjenesten. En ny serverkontroll bekreftet
uendret utkast, fem aktive forslag og uendrede tellere. Ingen gjenkjøring.

Den gamle prøven brukte en forhåndsklarert adresse, tekst og alternativer.
Instruksen krevde også juridisk belegg for lenkevalget. Uten søkeverktøy
kunne modellen aldri oppdage en ukjent kilde. Fire avståelser sier derfor
lite om kvaliteten på nettsøk. Et uavklart driftsselskap og en uavklart
merkevare må vurderes separat.

## Avgrenset feilretting under eksisterende mandat

Den syntetiske førprøven med kontrollert HTML ga både en arrangementsside,
en privat LinkedIn-lenke og en sponsor i et sidefelt som virksomhetsprofiler.
Også det simulerte sosiale søket slapp gjennom arrangementssiden.
Kontroller plattformens profilformat og lenkens sammenheng ved ny innhenting.
Behold tidligere valg, manuell registrering, kildegrenser og kontortilgang.
En gyldig adresseform dokumenterer ikke eierskap. Redaktøren må fortsatt
kontrollere at virksomheten faktisk eier profilen.

Tilbakeføring er forrige kompatible kode. Ingen datamigrering for denne
rettelsen. Ikke gjenta betalte søk ved tilbakeføring.

Før rettelsen feilet tre nye tester med simulerte profiler. Etter rettelsen
bestod de samme tre og en ny kontroll av avsnitt og kontaktsti i en
sponsorseksjon. Uavhengig gjennomgang avdekket at et skjult ikon i en
synlig lenke også skjulte lenken, og at en partneroverskrift uten klassenavn
kunne slippe gjennom en uvedkommende profil. To nye regresjonstester
gjenskapte avvikene og bestod etter retting. Ny gjennomgang avdekket også
at en underoverskrift eller indre seksjon kunne avslutte en ytre
sponsorliste for tidlig. Begge er gjenskapt og dekket av samme regresjonstest.
Lokal PostgreSQL 16 med
syntetiske data ga 96 beståtte
tester i `test_import_source_profiles`, `test_import_enrichment_round2`,
`test_import_model_trial`, `test_import_site_search`,
`test_import_search_selection`, `test_import_v2_enrichment`,
`test_brave_trial` og `test_import_link_review` i crm.
De åtte kontrollene av prøveprotokollens måltall og format bestod separat.
Dette dokumenterer verken automatisk research eller tidsbesparelse.

## Foreløpig kildevalg før ny prøve

| Felt | Startpunkt og grenser |
|---|---|
| CRM-identitet | Lokal matching innen tilgang. Redaktøren avgjør tvil. |
| Juridisk enhet | BRREG. Krev dokumentert kobling mellom merke og enhet. |
| Nettsted | Uavhengig offisiell adresse. Bevar relevant underside ved presentasjon. |
| Sosiale profiler | Se først på virksomhetens side. Nettadresseformat og fravær av partnermerking er bare filtre. |
| Generell kontakt og sted | Bruk kilder med kjent betydning. Ikke overfør en privat mobil eller anta at arenaen er et kontor. |
| Tekst og kategorier | Tidligere modellprøve valgte blant gitte alternativer. Ingen påvist effekt av nettsøk eller ny tekst. |
| Foto og logo | Hold midlertidig visning adskilt fra opptak og rettigheter. Ingen modellvurdering av bilder. |

[Braves standardvilkår punkt 3.2](https://api-dashboard.search.brave.com/terms-of-service)
avgrenser lagring og avledet bruk og forbyr bruk av treff i KI-evaluering.
Search er bekreftet av eier uten ekstra lagringsrett. Planlegg separat
redaksjonell kontroll uten deling av data, rangering, feil eller fravær med
KI-prøven. Et nytt oppslag på samme spor skaper ikke en uavhengig kilde.
Ingen direkte vinner kan kåres på grunnlag av de tidligere prøvene.

[OpenAIs nettsøk](https://developers.openai.com/api/docs/guides/tools-web-search)
krever synlige klikkbare sitater ved gjengivelse. En liste over besøkte
adresser er ikke belegg for et felt. Global og `store=false` fjerner ikke
[reglene om misbrukslogger](https://developers.openai.com/api/docs/guides/your-data).
Se også [Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol),
[verktøypriser](https://developers.openai.com/api/docs/pricing) og
[Brave Search](https://api-dashboard.search.brave.com/app/plans?tab=normal).
Kontrollert 30. desember 2026. Se egen beslutning før utvidelse.
