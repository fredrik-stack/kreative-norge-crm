# Sammenhengende volumprøve i Editor

## Underlag og omfang

Prøven 26. desember 2026 kjørte på utviklingsmaskinen med PostgreSQL 16,
Django i lokal utviklingsmodus, egen analysearbeider og Chromium mot
Vite. Den lokale samordningen kombinerte UI ved `018fc64` og API ved
`0b3fdc7`, med migrasjoner til og med 0067. Alle data og filområder var
isolerte. Vanlig syntetisk reviewer hadde redigeringstilgang ved ett
testkontor. Berikelse og bildesøk over nett var av. Testen brukte et lokalt
register for bildesikkerhet og testankeret fra `crm/test_managed_images.py`.

Hver Excel-pakke inneholdt nye aktører. Alle ble godkjent enkeltvis gjennom
«Godkjenn og neste». Den siste hadde en syntetisk logo, alternativ tekst,
rettighetsbekreftelse og et offentlig publiseringsvalg. De andre var private.
Nettleserprøven krevde alle oppføringene i sluttkontrollen, én offentlig
endring, én fullføring, ferdig rapport, ferdig bildelevering og riktig
antall profillenker etter gjenåpning. Ingen testresultater ble skrevet
til staging.

## Målinger

API-tid er nettleserens `responseEnd` i millisekunder fra starten på
forespørselen. P95 bruker observasjonen på rang `ceil(0,95 × n)` i sortert
rekkefølge. UI-tider følger testens automatiske klikk uten lesepauser.
Arbeidertiden inkluderer venting på statusoppdatering i Editor.

| Måling | 100 aktører | 500 aktører |
| --- | ---: | ---: |
| XLSX, byte | 7 105 | 22 833 |
| Opprett jobb, POST | 42 ms | 77 ms |
| Start analyse til valg av gjennomgang, UI | 2 319 ms | 2 320 ms |
| Kø, antall GET | 101 | 501 |
| Kø, median / p95 | 38 / 44 ms | 63 / 94 ms |
| Aktiv kandidat, GET median / p95 | 36 / 50 ms | 39 / 58 ms |
| Bildestatus, GET median / p95 | 43 / 58 ms | 46 / 70 ms |
| Godkjenning, PUT median / p95 | 43 / 56 ms | 51 / 90 ms |
| Svar fra kø, detalj og godkjenning samlet, byte | 807 177 | 4 037 979 |
| Bearbeid logo, POST | 83 ms | 96 ms |
| Godkjenn bildevalg, POST | 49 ms | 45 ms |
| Hele bildevalget, UI | 504 ms | 515 ms |
| Sluttplan, fullført GET | 182 ms | 864 ms |
| Sluttplan synlig i UI | 356 ms | 1 861 ms |
| Svar med sluttplan, byte | 16 404 | 80 405 |
| Fullfør import, én POST | 1 438 ms | 6 810 ms |
| Gjenåpne resultat i UI | 428 ms | 416 ms |
| Total tid fra innlogging til gjenåpnet resultat | 24,48 s | 174,22 s |

Svarstørrelsene er innhold før komprimering registrert i Django. I
utviklingsmodus registrerte Django to GET av sluttplanen ved åpning.
Én ble lest ferdig av nettleseren, og UI-tiden inkluderer begge.
PostgreSQL-kontroll bekreftet 600 forskjellige opprettede profiler, to
rapporter med alle radene og to publiserte bildeutgivelser. Begge
fullføringene hadde én oppgave for rapport og én for bilde, begge ferdige.

En egen Chromium-prøve viste varselet for en syntetisk 95 dager gammel
jobb. Gjenopptak, bekreftet avbrudd og sperret gjenåpning via direktelenke
ble kontrollert mot API med 0067. Prøven endret bare den syntetiske jobben
og slettet ingen arbeidsdata.

Dette er to enkeltkjøringer. De gir ikke en produksjonsgrense. Eksisterende
treff på tvers av kontorer, større offentlige endringer, sammensatte
kontaktdata og ekstern nettverkstid kan gi andre resultater.

## Slik gjentas prøven

1. Bruk en ny, tom PostgreSQL 16-database `kn_dec_ux_perf` på
   `127.0.0.1:55446` med prosjektets vanlige lokale innlogging. Bruk
   separate, private kataloger for testfiler, importlager, bildeoriginaler,
   bearbeidede bilder og offentlig testlevering. Disse må aldri peke mot
   etablerte lagre.
2. Kjør migrasjoner og `PYTHONPATH=. python scripts/import_volume_e2e_fixture.py seed`
   fra prosjektroten. Fixturen skriver de genererte XLSX-filene i
   `IMPORT_VOLUME_DIR` og oppgir databaseidentiteten som arbeideren trenger.
3. I hver sin terminal med samme testmiljø kjører du
   `PYTHONPATH=. python scripts/import_volume_e2e_fixture.py serve` og
   `python manage.py run_import_analysis_worker --synthetic --database-identity "$IDENTITY"`.
   Bruk identiteten fra steg 2. Django lytter på `127.0.0.1:8286`.
4. Kjør Vite i `frontend` på `127.0.0.1:4286` med proxy for `/api` til
   `http://127.0.0.1:8286`. Kjør deretter
   `npx playwright test tests/e2e/import-volume-live.spec.ts --workers=1 --reporter=line`
   med samme voluminnstillinger. Kun fullførte prøver skriver en målefil
   `volume-100.json` eller `volume-500.json` i den private testkatalogen.
5. Kontroller lagrede godkjenninger, unike profiler, rapporter og bilder
   med `PYTHONPATH=. python scripts/import_volume_e2e_fixture.py verify`.
6. Etter begge importene kan du klargjøre én syntetisk 95 dager gammel
   jobb med `PYTHONPATH=. python scripts/import_volume_e2e_fixture.py notice`.
   Sett `IMPORT_VOLUME_NOTICE` til jobbnummeret som returneres og kjør
   Playwright-kommandoen med `-g "resume and cancel"`. Dette prøver varsel,
   gjenopptak og bekreftet avbrudd. Ingen fysisk sletting utføres i prøven.

### Lokal konfigurasjon

Sett `DB_HOST=127.0.0.1`, `DB_PORT=55446`, `DB_NAME=kn_dec_ux_perf`,
`IMPORT_VOLUME_E2E=synthetic-only`,
`DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:4286` og
`IMPORT_VOLUME_DIR` til en tom mappe med rettighet 0700. Bruk lokale
teststier i `IMPORT_PRIVATE_ROOT`, `IMAGE_ORIGINALS_ROOT`,
`IMAGE_RENDITIONS_ROOT` og `PUBLIC_IMAGE_DELIVERY_ROOT`.

Bruk disse funksjonsvalgene i det isolerte miljøet.

```sh
export IMPORT_V2_ENABLED=true IMPORT_V2_ANALYSIS_ENABLED=true IMPORT_V2_MATCHING_ENABLED=true
export IMPORT_V2_ENRICHMENT_ENABLED=true IMPORT_V2_ENRICHMENT_FETCH_ENABLED=false
export IMPORT_V2_IMAGE_PREP_ENABLED=true IMPORT_V2_IMAGE_NETWORK_ENABLED=false
export IMPORT_V2_DASHBOARD_ENABLED=true IMPORT_V2_REVIEW_ENABLED=true
export STRICT_TENANT_ACCESS_ENABLED=true SHARING_ACCESS_ENABLED=true
export CANONICAL_WRITER_ENABLED=true CONTACT_WRITER_ENABLED=true
export PLACE_READ_ENABLED=true PLACE_WRITE_ENABLED=true PLACE_PROVIDER_LOOKUP_ENABLED=false
export SHARED_EDITORIAL_TAGS_ENABLED=true TENANT_NOTE_OVERLAYS_ENABLED=true
export CONTACT_PUBLIC_PROJECTION_ENABLED=true CANONICAL_PUBLIC_PROJECTION_ENABLED=true
export IMAGE_ASSET_FEATURE_ENABLED=true OPENAI_IMPORT_ENABLED=false BRAVE_IMAGE_SEARCH_API_KEY=""
```
