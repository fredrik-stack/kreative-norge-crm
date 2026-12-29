# Staging and Deployment

**Status:** staging eksisterer, automatisk deploy planlagt

Dagens dokumenterte stagingoppsett bruker Caddy foran Docker Compose, PostgreSQL, Django/Gunicorn og nginx.

Caddy terminerer HTTPS for `staging.northernsound.no` og sender trafikk videre til `127.0.0.1:8080`. `web`-containeren binder derfor `127.0.0.1:8080:80`. Nginx i `web`-containeren serverer frontend og proxyer `/api/`, `/admin/` og `/public/` til Django. Nginx må videresende `X-Forwarded-Proto` fra Caddy, ellers vil Django tolke proxied HTTPS-kall som HTTP og svare med redirect til samme HTTPS-URL.

Public HTML-visning brukes foreløpig bare i staging.

## Obligatorisk beslutning før produksjonssetting

Legg ved en datert eierbeslutning om KI i Import 2.0 i produksjonssjekklisten.
MUSIKKONTORET AS må vurdere følgende samlet før produksjonssetting.

- Europeisk behandling og Zero Data Retention. Dokumenter valgt region,
  hvor innhold behandles og lagres, og hvilke logger og unntak som gjelder.
- Personvern. Kontroller datatyper, formål, kilder, rettigheter,
  behandlingsgrunnlag, avtaler, underleverandører, sletting og treningsdeling.
- Modellvalg. Legg ved faktisk kvalitet per oppgave, feil, avståelser,
  redaksjonell tidsbruk og verifisert støtte for valgt oppsett.
- Endelige driftskostnader. Beregn normal- og toppvolum, sats per modell,
  eventuelle regiontillegg, søkekostnader, varsling og harde kostnadstak.

Dokumenter utfallet også dersom produksjon skal gå uten KI. Uavklart
beslutning blokkerer produksjonssetting. Ikke overfør prøvenøkler,
kilder eller aktivering fra staging. [ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md)
avklarer Global gjennom hele stagingperioden innenfor gjeldende mandat.

## Verifisert frontendbaseline 2026-07-29

Den skrivebeskyttede fase 1-kontrollen sammenlignet en ren frontendbuild fra `main` med filene i kjørende web-container og filene levert over HTTPS.

- JavaScript- og CSS-bundle hadde samme filnavn, størrelse og SHA-256 i ren build, web-container og HTTPS-respons
- cache-busting returnerte samme innhold som ordinære forespørsler
- nginx lastet forventet stagingkonfigurasjon
- Caddy var aktiv og videresendte til den lokale web-tjenesten
- proxy- eller cachekjeden var derfor ikke årsak til de observerte UI-avvikene
- ingen containere, tjenester, cache, DNS, data eller deploy ble endret under kontrollen

Kjørende serverrepo var eldre enn GitHub `main`, men forskjellen bestod av dokumentasjon og arbeidsflytfiler; de kontrollerte runtimefilene og frontendbundlene matchet dagens applikasjonskode. Se [datert evidensrapport](../status/FRONTEND_BASELINE_2026-07-29.md).

## Tenant-avgrenset telefonreparasjon 2026-07-30

Fase 2 gjør ikke dataendringer automatisk ved deploy. Etter at fase 2-applikasjonsversjonen var verifisert på staging, ble følgende tenant-avgrensede dry-run brukt:

```bash
docker-compose -f docker-compose.staging.yml exec -T api python manage.py repair_person_contacts --contact-type PHONE --tenant musikkontoretnord
```

Kommandoen er dry-run fordi `--apply` ikke er angitt. Den undersøkte `49` personer og rapporterte kandidat-ID `1`, `2`, `132` og `150` uten konflikter eller kontaktverdier. Etter streng kontroll av tenant, direkte telefon, eksisterende kontaktsett og normaliserte duplikater ble backupfilen `staging-pre-phone-repair-20260729T222953Z.sql` opprettet og beholdt på stagingserveren. Den var `5 644 648` byte og hadde SHA-256 `e0cb54f1686f2b48c98ebd8b9a0ca3a9b5f1c52184d9b3b1a9258ec1012c5518`.

Prosjekteiers eksplisitt godkjente `--apply`-kjøring opprettet kontakt-ID `233`–`236` som private primære `PHONE`-kontakter for de fire kandidatene og rapporterte `changes_applied=4`. Umiddelbar dry-run etterpå rapporterte null kandidater, null konflikter og `changes_applied=0`. Felt- og fingeravtrykkskontroll bekreftet at eksisterende `PHONE`, samtlige `EMAIL`, direkte persontelefoner og publiseringsflagg var uendret. Editor-API og PUBLIC-smoke bekreftet henholdsvis intern tilgang og fravær av offentlig telefon-eksponering.

Serveren bruker fortsatt eldre Docker Compose `1.29.2`. Denne økten oppgraderte ikke Compose og kjørte ingen restart, recreate eller deploy. Ved fremtidig drift skal unødvendig recreate unngås; dersom den kjente `ContainerConfig`-feilen oppstår, skal kjøringen stoppes og håndteres som kontrollert feilretting med ny helsekontroll, ikke som del av en datareparasjon.

## Fase 3D.2 staginggate – teknisk gjennomført 2026-08-11

Fase 3D.2-commit `971a9c0` ble deployet til staging etter følgende gjennomførte gater:

1. fersk Borg-backup ble tatt og fullført grønt før deploy
2. en gyldig `BRAVE_IMAGE_SEARCH_API_KEY` ble midlertidig installert bare direkte i serverens ignorerte `/srv/kreative-norge-crm/.env.staging`; nøkkelen ble aldri lagt i Git, chat, PR, `.env.staging.example`, `VITE_`-variabler, frontend-buildargumenter, API-responser eller logger, og runtimekontrollen rapporterte bare configured/missing
3. Compose gir fortsatt `.env.staging` til `api` via `env_file`, uten frontendvariabel eller buildargument for nøkkelen
4. nginx laster `client_max_body_size 16m`, som gir headroom for applikasjonens 15 MiB kildefilgrense og multipart-overhead
5. direkte URL, faktisk multipart-upload, private previews, processing, blank alttekst, storage og PUBLIC-regresjon ble teknisk verifisert; den senere live-gaten returnerte 30 ekte Brave-kandidater og fullførte privat originalpreview, secure fetch og processing

Deployen beholdt dagens host-persistente `image_originals_private`-/`image_renditions_public`-aliaser, Borg-oppsett og dry-run-first `cleanup_image_storage_orphans` uendret. Orphan-dry-run rapporterte 0 avvik og 0 slettinger. Fase 3D.2 ga ingen PUBLIC-endring og innebar ingen produksjonssetting. Full evidens og eierens manuelle testinstruks står i [stagingrapporten](../status/STAGING_IMAGE_SOURCES_2026-08-11.md).

Precision/zoom-oppfølgingen ble senere deployet som runtimecommit `3686f08` etter grønn CI-run `31471806873` og grønt Borg-arkiv `kreative-norge-staging-20260811T081243Z`. Bare API og web ble rekreert i kontrollert rekkefølge; migrasjon `0028` ble anvendt uten database-/volumrecreate. En faktisk staging-API-reise prosesserte X/Y `0.3700/0.6800` og zoom `1.5000` til tre private no-store-previews uten selection-, event-, publiserings- eller public-releaseendring. Storagechecksum og orphan-dry-run var grønne. Lokal origin svarte 200, mens ekstern server-side curl traff Cloudflares browserchallenge. Prosjekteier fullførte senere browser-/visuell kontroll, og den separate live Brave-gaten ble teknisk grønn.

Etter at live-evidensen var sikret, ble `BRAVE_IMAGE_SEARCH_API_KEY` med hensikt satt tilbake til tom verdi 2026-08-11. Bare API-containeren ble stoppet, fjernet og opprettet med `--no-deps`; database, web, volum og media ble ikke rekreert. Django rapporterte boolsk `brave_configured=False`, og providerproben ga kontrollert `brave_not_configured`. Live-verifikasjonen består som historisk evidens, men Brave er nå **operativt ikke aktiv** for ordinære Editor-sluttbrukere. Senere reaktivering krever dokumentert oppfyllelse av sluttbrukerkravet i Braves gjeldende [Search API Terms of Use](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service) punkt 4(c), inkludert skriftlig avtale med forpliktelser vesentlig tilsvarende 3(b), samt nødvendige privacy notices/samtykker. Dette er en manuell drifts-/avtalegate, ikke manglende applikasjonskode.

## Ønsket neste steg

Push til avtalt branch skal kunne utløse en sikker automatisk deploy til staging etter at obligatoriske tester er bestått.

Før dette etableres må vi beslutte:

- hvilken branch som deployer
- GitHub Actions eller annen mekanisme
- secrets og servertilgang
- migrasjonsflyt
- helse-/smoke-test
- rollback ved feil
