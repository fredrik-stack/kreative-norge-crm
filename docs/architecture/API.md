# API

## Import 2.0 – modelltilbud i staging

Under `/api/tenants/{tenant_id}/import-v2/jobs/{job_id}/` gjelder
[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) for den klarerte
prøven. [Prosjektstatus](../status/PROJECT_STATUS_CURRENT.md) viser
hvilken versjon som er prøvd.

- I Global-versjonen kan `GET analysis/selection/` gi `model` med
  `model_id`, oppgaver, tillatte kandidatindekser, kapasitet og `basis`.
  Serveren binder grunnlaget til kildefil, omfang, modell, pris og instruks.
  Ved analysestart godtas bare `basis` og `ordinals` i modellvalget.
  Klienten kan verken oppgi en annen modell eller utvide utvalget.
- `POST analysis/selection/` med `purpose=MODEL` kan legge en godkjent
  oppgave i kø. `GET review/{ordinal}/model/` med `revision` og
  `expected_revision` leser status uten å starte oppslag. Ved gyldig
  modellresultat returneres modell-ID, oppgaveutfall og eventuelle
  kilder. Bruk `MODEL_SOURCE` for eksplisitt feltvalg i prøvejobben.
- Søketillatelse i Brave gir ingen modelltillatelse. Ingen servernøkkel
  eller rå modellsvar inngår i API-svarene.

## Delt Editor etter 0068

Under `/api/tenants/{tenant_id}/` gir `managed-profiles/organization/{id}/`
kjernefeltene for den aktive tildelingen. PUT bruker fortsatt revisjon, unik
operasjon, eksplisitt PUBLIC-bekreftelse og egne patcher for notat og tags.
Send bare endrede verdier i `values`. Telefon og `phone_normalization_region`
normaliseres på serveren. `publish_phone` krever publiseringstilgang. De fem
sosiale URL-feltene har samme skrivevern som nettsiden. `category_ids` og
`subcategory_ids` er komplette ID-lister per medsendt type. Alle underkategorier
må høre til valgt hovedkategori. Utelatte verdier beholdes. Nye aktører
opprettes private, publisering bekreftes ved redigering.

`POST contact-persons/new/` med tom `relation_patch` og `confirmed_public=false`
oppretter person, kontortildeling og eventuelle kontaktkanaler atomisk.
`contact-persons/at/{id}/` krever fortsatt aktørkoblingen. Begge bruker
`contact-persons/read-back/` ved tapt svar. Ingen import- eller PUBLIC-ruter endres.

## 7C – redaksjonell gjennomgang

Under `/api/tenants/{tenant_id}/import-v2/jobs/{job_id}/` leverer
`GET review/` filtrert kø med opptil 50 kandidater og scoped nabonavigasjon.
`GET review/{ordinal}/` leverer den fryste kandidatens grunnlag og gjeldende
problemer. `PUT review/{ordinal}/` tar expected review-revisjon, UUID og en
uttrykkelig kommando. `POST review/{ordinal}/read-back/` avstemmer tapt svar.
Privat no-store, reviewer-, tenant-, avtale-, kilde- og objektscope gjelder.
Observerte felt- og kontaktstempler blir kontrollert før eksisterende
CRM-grunnlag kan inngå i en ny beslutning.
[Status, felter og gater](../operations/IMPORT_V2_REVIEW.md).

## 7B – privat analyse og klargjøring

Under `/api/tenants/{tenant_id}/import-v2/jobs/{job_id}/` starter og leser
`analysis/` den gjeldende analysen. `analysis/read-back/` gjenfinner en
startoperasjon etter tapt svar. `analysis/results/` leverer serverfiltrert
status og opptil 50 kandidater per pulje. En uttrykkelig utelatelse krever
gjeldende jobb- og analysegrunnlag. Bildestien `analysis/images/{ordinal}/`
lar gjeldende reviewer forberede og gjenåpne et bilde, med egen `approve/` og
privat preview av lagrede renditions. `candidate-preview/<ref>/` henter et
åpnet treff med fersk scoped tilgang og gir en kortlivet respons uten
persistent lagring. API-et revaliderer grunnlag og tilgang ved bruk og
read-back. [Ruter, status og arbeidskontrakt](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7B-A – vedvarende arbeidsgrunnlag

Analysegrunnlagskontroll har privat POST/GET og operasjonsbundet read-back. Serveren returnerer status og antall, uten kandidatdata eller reservasjonstokens.
[Kontrakt og verifikasjon](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7A – aktiverings- og retensjonsgrense, 2026-11-29

Privat lagring og reviderte utkast er merget. `IMPORT_V2_ENABLED` og de15
forutgående6A/6B/6C-gatene forblir OFF i levende staging. Ingen nysharedtilgang via
superuser/grupper/legacyfallback. [Godkjent retensjonsretning](../operations/IMPORT_V2_RETENTION.md)
er ikke implementert samlet retensjon; reell upload er HOLD. Se den gjeldende
7B-statusen ovenfor.


## Import v2 – privat 7A API, kodeleveranse 2026-11-29

Egne gatebeskyttede tenantinnganger gir immutable kildesnapshot, revidert utkast, settings/mapping/frosset regelutvalg og scoped UUID-read-back. Ingenanalyse-/reviewgodkjenning/PUBLIC-/commit-rute. Legacyjobber forblir v1. [Kontrakt, autorisasjon og API-innganger](../operations/IMPORT_V2_START.md).

## 6C – additive, inaktive stedskontrakter – 2026-11-29

Under `/api/tenants/<tenant_id>/`:

| Rute | Metode og kontrakt |
| --- | --- |
| `places/context/` | GET: egen Place-lese-/opprettings-/provider-/geografistatus |
| `places/?q=&country_code=&kind=` | GET: eksisterende steder, kilder, historikk og land |
| `places/` | POST: operation_id + enten bekreftet manual, source_key eller signert confirmation_token |
| `places/read-back/` | POST: egen scopebundet opprettings-/gjenbrukskvittering |
| `places/source-lookup/` | POST: eksplisitt stedsstreng og valgfri kontrollert kommune; egen providergate |
| `places/<id>/correction/` | POST: revisjonsbundet rettelsesforslag uten global mutasjon |
| `places/<id>/govern/` | POST: separat global capability/grant, revisjon og eksplisitt global bekreftelse |
| `place-profiles/<organization|person>/<id>/` | GET/PUT: ett canonical typed stedsaggregat under eksakt assignment |
| `place-profiles/<organization|person>/<id>/read-back/` | POST: operation_id + before_revision |
| `places/geography/rules/` | GET/PUT: domainbundet versjonert regelsett med egen capability |
| `places/geography/read-back/` | POST: egen regelsettkvittering |
| `places/geography/suggestions/` | POST: Place-ID-er, valgfri aktiv tenant; alltid advisory_only/writes0 |

Klienten kan ikke binde bruker/domain/assignment gjennom body. Stedsaggregat har
revisjon, UUID, eksplisitt alle gamle rader med KEEP/SET/REMOVE og
confirmed_public; nye rader er private som standard. Private svar er no-store.
Stale/ukjent commit bevarer utkast og bruker scoped read-back, aldri blind replay.
Relasjonens id/Place/domain kan ikke flyttes; REMOVE bevarer historikken.

Privat managed-profil får additivt `structured_places` når Place-read er aktiv.
PUBLIC får særskilt gated, minimert `structured_places`, tekst og kildekreditering;
personfelt følger den aktive publiserte aktørkanten. Legacytekst består før
separat godkjent mapping/cutover. Ingen personkart- eller kartmarkørrute finnes.
Alle seks nye gater er defaultOFF. [Felt, autorisasjon og faktisk status](../operations/STRUCTURED_PLACES.md).

## 6B – inaktive kontaktkontrakter

Legacykontakt-API-et nedenfor er fortsatt aktivt før faktisk cutover. Den nye
kontrakten er implementert i PR #140–143, defaultOFF, med følgende private ruter
under `/api/tenants/<tenant_id>/`:

- `contact-profiles/<person_id>/`: GET for autorisert aggregat, PUT for samlet
  personnavn/kontakter/primær/koblinger/rolle/tittel/publiseringsvalg.
- `contact-profiles/<person_id>/read-back/`: POST med operation_id og before_revision.
- `contact-profiles/<person_id>/preview/`: POST med utkast, ingen lagring.
- `contact-persons/at/<organization_id>/`: POST for atomisk ny person og egen assignment.
- `contact-persons/at/<organization_id>/preview/`: privat preview før oppretting.
- `contact-persons/read-back/`: scoped opprettingsreceipt, ingen ny person ved retry.
- `contact-actors/<organization_id>/`: egne assigned personkoblinger hos aktøren.

Serveren binder autentisert bruker og autoriserer eksakt tenant/domain/assignment; klienten velger aktør-ID eksplisitt. Kontaktpatch er eksplisitt
KEEP, CLEAR eller EDIT med KEEP/SET/DELETE-rader; utelatte gamle rader avvises.
Alle private svar er no-store. Feil/stale/ukjent commit gir ingen automatisk
retry eller fallback. PUBLIC-target er særskilt defaultOFF og bruker samme
resolver som HTML/preview. [Detaljkontrakt og bevis](../operations/CONTACT_RELATIONS.md).

## Inaktive shared taggkontrakter – 2026-11-28

0042 oppretter seks tomme, additive tabeller med domain-/FK-/unikhetsvern og
immutable vokabular/proveniens/audit/batchhistorikk. Ingen gamle modellfelt
eller serializers/API/Admin-ruter endres. Ett default-av-flagg beskytter nye
server-side read/write-kontrakter; capabilities krever eksplisitt medlemskap,
gjeldende agreement og eksakt scope, uten global rollefallback. Private tags
leses/skrives bare i eget tenant-scope. Legacy Editor/PUBLIC/import er fortsatt
autoritative, og senere drift må avklares før shared aktivering.
[Modeller, felt-/audit-/token-/operatørkontrakt og stoppgrenser](../operations/SHARED_EDITORIAL_TAGS.md).
Ingen staging-schema/apply eller aktivering inngår i kodeleveransen.

## Canonical PUBLIC-identitet, additiv kontrakt – 2026-11-15

`PublicActorSerializer.canonical_id` er read-only integer fra Organization.pk.
Eksisterende felt/URL-er består; eneste additive responsfelt er `canonical_id`.
Ny `GET /api/public/actors/id/{canonical_id}/` returnerer samme publiserte
Organization som eksisterende `GET /api/public/actors/{org_number}/`. Numerisk
org.nr.-URL tolkes aldri som PK. Begge detaljer bruker samme serializer/prefetch,
image projection og kontaktregler. LIST viser én Organization én gang uten
assignmentjoin. Begge lookup er read-only og skjuler upubliserte aktører.

Org.nr.-API og HTML deler at-most-two-oppslag av distinkte publiserte PK-er i
én databasespørring. Ingen/tvetydig alias gir kontrollert 404 uten kandidater eller
private eksistenssignaler; HTML beholder 301 og API 200 ved ett publisert treff.
Et internt treff telles ikke. HTML-ID-route og canonical metadata endres ikke.
Ingen org.nr.-normalisering eller ny aliasmodell/unikhetsconstraint/datareparasjon.

Dette er legacy-kompatibilitet før canonical target PUBLIC-cutover. Legacytags
bevares uten klassifisering; assignments/private overlays, interne tags/notater,
revisjonsstempel og rå personkontakt serialiseres ikke. Ingen ny publication-
writer, featureflagaktivering eller migrasjon. [Full avgrensning og taggport](../features/PUBLIC.md#canonical-public-identitet-før-cutover--2026-11-15).
Identitetsdelen er nå API-only stagingverifisert fra PR #123 / `c602e229…`,
uten migrasjon/cutover. Ferske før/etter-responser har kun canonical_id som
additiv forskjell; gamle URL-er, kontakter og bilder består. [Faktiske kontroller
og bevisgrenser](../features/PUBLIC.md#canonical-public-identitet--teknisk-stagingverifisert-2026-11-15).



## Editor-presisering2026-11-15

Autentisert Organization får `preview_image_kind` fra samme projector/cache som
preview-URL; systemfallback vises med aktørnavn i Editor. PUBLIC-shape/bytes er
uendret. Bildestate gir `editor_preview_image_kind` og gjenbruker den publiserte
projeksjonen; skjulte aktive fullpreviews er behovsstyrte i klienten.

Tenant-Organization/Person gir egne `internal_tags` som `{id,name,slug}`.
`internal_tag_names` er write-only, eksplisitte navn opptil64 tegn. Utelatt felt
bevarer relasjonen; tom liste fjerner kun profilens koblinger. Tags opprettes i
den faktiske routetenant og lagres atomisk med profilen. Foreign ID-payload
`internal_tag_ids` avvises. GET `/api/tenants/{id}/internal-tags/` er read-only og
private/no-store med samme legacy-tenantautoritet som Editor, pluss eksplisitt
inaktivitetsavvisning. Profilsvar er private/no-store. Ingen intern-tag-felter i
PUBLIC, nested offentlig personprojeksjon eller provider/matching/import.
Editorens «Søk tag» bruker nå samme private GET-katalog og autoriserte
profilverdier til lokal type+ID-filtrering; ingen ny serverrute eller responsform.
Bare denne valgfrie katalogens403 håndteres lokalt i API-klienten (ApiError
beholdes), slik at gyldig legacy-session/utkast ikke kastes ved privat avslag.
401 og øvrige lesende403 beholder auth-feilflyten. Backendens avslag, scope og
private/no-store er uendret. [Søkekontrakt og faktisk stagingstatus](../features/UI_6_FELLES_SPEC.md#interne-tags-i-søk-tag--2026-11-15).
[Kontrakt, migrasjon og bevisgrenser](SECURITY_AND_ROLES.md#editor-bilder-og-historiske-interne-tags--2026-11-15).


**Editor-layout, runde 2 (25.10.2026):** Gjenopprettet Slett aktør bruker dagens
`DELETE /api/tenants/{tenant_id}/organizations/{id}/`. Eksisterende autorisasjon
og `profile_delete_protected`/409 består. Kun bekreftet DELETE fjerner aktør
og koblinger fra Editor-cache; personer beholdes. Ingen ny backend-writekontrakt.

## Additiv Editor-auth og eksisterende personwrites – 2026-10-25

`GET /api/auth/session/` og `POST /api/auth/login/` returnerer additivt
`user.display_name` (eksisterende fullt navn, ellers username) og
`user.can_access_admin` (aktiv Django-staff, samme adgangskrav som standard
AdminSite). `is_superuser` og memberships består. Ingen nye brukerfelt,
roller, tillatelser eller adminflater. Frontend skjuler Admin når indikatoren
mangler/er false; selve admin beskytter fortsatt sine ruter.

Personens `contacts` er read-only i Person-payload. Manuell samlet Editor-lagring
orkestrerer dagens Person- og PersonContact-endepunkter sekvensielt. Person POST/
PATCH synkroniserer oppgitte hovedfelt til tekniske primærkontakter; uendrede
email/phone utelates. Kontakt-ID-er fra vellykkede write-responser beholdes før
senere kall. Ingen transaksjon/idempotencykey eller ny backend-writekontrakt er
innført. Ukjent POST-resultat skal ikke blindt gjentas eller gjenfinnes ved verdi.
DELETE kontakt tømmer ikke Person-feltet; Editor må derfor eksplisitt tømme
hovedfeltet etter sletting av kjent hovedkontakt-ID. Delvis gjennomført sekvens
kan etterlate gammelt hovedfelt inntil retry lykkes. Ingen automatisk opprykk.
Telefonens eksisterende clear-/normaliseringskontrakt består.

Kodeleveranse før merge/staging; senere deploy omfatter API + frontend.

**Status:** implementert grunn-API; 3E.2 public image projection/API shadow er `CLOSED / SHADOW VERIFIED`; 3E.3-targetschemaet er `CLOSED / ACTIVE` i staging; 3E.4-takedownaction er `CLOSED / ACTIVE` i staging med kode-/eksempelstandard fortsatt av; 3F legacy-/Import-kontrakten er `CLOSED / VERIFIED` med Import-gaten av i shared staging; fase 4 API-/Editor-/Import-telefonkontrakt, kontrollert backfill og siste additive read-only UI-polish er eiergodkjent og `PHASE 4 = CLOSED / VERIFIED`

API-et omfatter autentisering, tenants, taksonomi, aktører, personer, koblinger, kontaktkanaler, interne bildekandidathandlinger, public actors, importjobber og eksportjobber.

Tenant-scope Editor-API returnerer både interne og offentlige `PersonContact` for autoriserte brukere.

Ordinære interne telefonwrites på Organization, Person og PHONE-
`PersonContact` tar et eksplisitt `phone_region`-kontekstfelt. Nasjonale numre
uten region avvises kontrollert; internasjonale `+`-numre er regionuavhengige.
Intern respons kan returnere `phone_region_used`, et read-only
`phone_dial_uri` og et read-only `phone_country_calling_code_hint` for
Organization, Person og PHONE-`PersonContact`. Dialfeltet bygges server-side
som `tel:<E.164>` når lagret canonical identitet finnes. Landkodehintet bygges
server-side fra libphonenumbers-regionmetadata og returneres bare når den
lagrede normaliseringsregionen er kjent og forskjellig fra tenantens
defaultregion. Manglende/ukjent region eller samme region gir `null`.
Råverdien er fortsatt visningsverdien, canonical databasefelt serialiseres
ikke, og klienten trenger ingen egen landkodetabell. Personens readfelt utledes
fra autoritativ primær PHONE-`PersonContact`. Manglende canonical identitet gir
`null` dialmål, ikke en gjetning fra råverdien. `Tenant.default_phone_region`
er read-only i intern tenantrespons og endres ikke gjennom denne
API-kontrakten. Public API er uendret og returnerer fortsatt bare
presentasjonsverdien etter eksisterende publiseringsregler.

Den ene kanoniske public API-ruten under `/api/public/` bruker `crm.urls_public`, `crm.views_public.PublicActorPublicViewSet` og `crm.serializers_public.PublicActorSerializer`. Legacy detail-ruten slår opp entydig på publisert `org_number`; additiv ID-detalj bruker `canonical_id`/Organization-PK som beskrevet ovenfor. Den tidligere overlappende registreringen gjennom `crm.urls`, `PublicActorViewSet` og `PublicOrganizationSerializer` er fjernet i 3E.2. API-et returnerer bare kontaktpersoner fra aktive `OrganizationPerson`-koblinger med `publish_person=True`, og bare kontaktverdier fra `PersonContact` der `is_public=True`. Public API bruker ikke fallback fra `Person.email` eller `Person.phone`.

Personobjektet i public-kontrakten inneholder additivt `title` når `Person.title` har en verdi. Feltet utelates når tittelen er null eller tom. Tittelen er foreløpig global på `Person`; relasjonsspesifikk tittel er planlagt senere.

Import har egne handlinger for opplasting, preview, rader, AI-generering, beslutninger, commit og feilrapport.

Ved oppretting kan en importjobb ta nullable `phone_region`. Eksplisitt verdi,
også `null`, vinner over tenantdefaulten og fryses i `config_json`; manglende
felt snapshotter tenantens nullable default. Preview klassifiserer telefon som
`VALID`, `INVALID`, `NEEDS_REGION` eller blank `KEEP`. Usikre utfall krever
review, og bare gyldige numre kan skrive canonical identitet ved commit.

Eksport har foreløpig grunnleggende oppretting, listing og visning av eksportjobber. Filgenerering og nedlasting er ikke bekreftet ferdig.

## Godkjent strukturert sted- og kartkontrakt – ikke implementert

[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md)
krever senere additive structured-place-felt ved siden av dagens
`municipalities`/`municipality`. Eksakte ruter og serializernavn avgjøres ved
implementering.

Actor-only kart skal ha separate read-only, dataminimerte Editor- og PUBLIC-
projections. De kan returnere canonical Organization-ID, OrganizationPlace-ID,
stedsnavn, godkjent koordinat/presisjon, nødvendige filter-ID-er og eksisterende
image projection/fallback. De skal ikke returnere personer, kontakter,
assignments, andre tenanters overlays/internal tags, private bildeoriginaler,
providercredentials eller audit-/agreementdetaljer.

PersonPlace kan få additive tekst-/profilfelt, men aldri kartendepunkt,
koordinat- eller providerprojection. Provideroppslag er en separat default-off
handling; vanlig read, lister og import-commit gjør ingen skjulte Google-,
geokodings- eller kartkall. Dagens API har ingen Place- eller kartruter.

## Intern bildekandidatflyt og public bildekontrakt – ADR-007

**Gjeldende presisering 2026-11-09:** PR #113 /efba875 og kun0040 er teknisk
stagingverifisert. Én Editor-handling bruker approve→complete med separate
commitgrenser; privat Editor-bilde følger aktørens publiseringsvalg. De daterte
eldre fasebeskrivelsene nedenfor er historikk der denne presiseringen overstyrer.
[Serverkontrakt og evidens](SECURITY_AND_ROLES.md#samlet-bildebekreftelse-og-zoom-ut--2026-11-08).


[ADR-007](../decisions/ADR-007-IMAGE_ASSET_ARCHITECTURE.md) er godkjent målarkitektur. Fase 3D.1s offisielle flyt er aktivert og visuelt godkjent i staging. Fase 3D.2 utvider den interne, feature-gated API-flyten med Brave-søk, limt URL, manuell upload, fokusforvalg, presis X/Y, Foto-zoom og valgfri asset-alttekst. Precision/zoom-oppfølgingen er gjennomført og merget til `main` med PR #33, CI-grønn på mergecommiten, teknisk stagingverifisert, historisk live Brave-verifisert og visuelt eiergodkjent. Brave ble historisk deaktivert etter denne fasen; fra2026-11-08 er provider aktivert bare for prosjekteiers eksplisitte konto med dokumentert avtalegrunnlag. Andre brukere avvises. Targetschemaet er aktivt i staging etter den separate 3E.3-gaten.

På én tenant-scopet Organization finnes følgende interne handlinger under `images/`:

- `GET legacy-candidates/` returnerer maksimalt tre dedupliserte, transient signerte kandidater fra de eksisterende `thumbnail_image_url`-, `og_image_url`- og `auto_thumbnail_url`-feltene uten DNS/HTTP, automatisk preview, approval eller write; safetyfeil og blokkert legacykilde feiler lukket
- `POST discover/` gjør én kontrollert sidefetch fra `website_url` og finner maksimalt seks Open Graph-/nettsidekandidater fra den hentede siden; lagrede legacy-URL-er inngår bare i `legacy-candidates/`
- `GET search-context/` returnerer deterministisk Brave-forslag, synlige opt-in-queryforslag og eksplisitt valgbare kommuner, kategorier, aktørens egne tenanttags og aktive tilknyttede personer; klienten viser opptil200 treff i puljer på12 uten nytt søk og uten forhåndshenting av skjulte previews
- `POST brave-search/` tar eksakt synlig `query`, `query_edited` og eventuelle eksplisitte refinement-ID-er og returnerer transient signerte kandidater
- `POST url-candidate/` normaliserer én direkte bilde-URL og returnerer en transient signert kandidat uten å fetche eller velge bildet
- `POST candidate-preview/` tar en kortlivet signert `candidate_ref` og returnerer et begrenset, privat/no-store rasterpreview; `original=true` tvinger preview fra den signerte originale bilde-URL-en i stedet for eventuell provider-thumbnail
- `POST process/` verifiserer og fetcher den samme signerte originale bilde-URL-en for én official-, Brave- eller URL-kandidat og sender bare det valgte bildet gjennom online-v3 når oppskalering trengs, ellers historisk v1 eller white-frame-v2 for fotozoom<1; Foto kan sende komplett `focus_x`, `focus_y` og `zoom`
- `POST upload-process/` tar multipart-upload og prosesserer bare valgt JPEG, PNG eller WebP gjennom samme profil og samme Foto-oppskrift
- `POST rendition-preview/` tar en signert previewref og én av `square`, `landscape` eller `share`; privat original og storage key eksponeres aldri
- `POST approve/` krever `rights_confirmed=true`, signert `approval_ref`, `expected_revision`, valgfri asset-alttekst og eventuell offentlig kreditering; eksisterende locking/replacement og immutable v2-consentsnapshot brukes
- `POST complete/` tar eksakt `expected_revision` og `confirmed=true`, reautoriserer gjeldende aktiv v2-selection og klargjør samme release, også før aktørpublisering; retry bruker samme revisjon/reservasjon og kan ikke oppgradere v1 automatisk
- `GET active-preview/{revision}/{variant}/` er autentisert, eksakt aktiv tenant/aktør/revisjon og private/no-store; aktiv DB-bruker/medlemskap og fresh safety/filintegritet kreves, mens offentlig serving fortsatt krever publisert aktør
- `GET state/` returnerer aktiv selection, expected revision, signert intern previewinformasjon, advisory `image_use` og autentisert `editor_preview_image_url`; PUBLIC-state inneholder aldri privat URL
- `POST publish/` og `POST fallback/` er kompatibilitetsinnganger etter tidligere kontrakt; ny Editor bruker dem ikke
- `POST takedown/` mottar eksakt `{"reason_code": "rights_request|privacy_safety|legal_compliance|editorial_policy"}` og utfører en formell deny-first takedown når `PUBLIC_IMAGE_TAKEDOWN_ENABLED=True`; serveren utleder eksakt aktiv release og avviser ekstra callerfelt

Kildeprioriteten i Editor er offisiell nettside/Open Graph → Brave → direkte URL → upload. Alle fire kilder er direkte tilgjengelige også ved bildebytte, uten innledende nettsidesøk. Dette er ikke automatisk godkjenning: søk, discovery, preview, URL-oppretting, upload og processing kan ikke opprette selection eller event alene.

Legacykandidatene vises i en separat read-only gruppe og inngår ikke i automatisk discovery. Først et eksplisitt klikk bruker den eksisterende kontrollerte kandidat-previewen; listing alene starter ingen DNS-, HTTP- eller previewrequest. Vanlig `POST`/`PATCH` av Organization kjører ikke Open Graph-refresh, og `og_*`, `auto_thumbnail_url` og `thumbnail_image_url` er read-only i serializer. Eksplisitt `POST refresh-preview/` er fortsatt den eneste vanlige API-ruten som oppdaterer legacy Open Graph-state.

Fase 3F eksponerer ingen ny Import 2.0-image-UX eller fri beslutningspayload. Den interne typed domenekontrakten er default-off med `IMPORT_IMAGE_DECISIONS_ENABLED=False`, krever både den eksisterende image asset-gaten og safety-materialiseringsruntimeen og kan bare anvende en forhåndsgodkjent beslutning som allerede er bundet til importrow og review-snapshot. Dermed kan gaten ikke konfigureres på uten tenant-checksum-guard. Import-commit uten slik beslutning bevarer eksisterende bilde; commit utfører aldri providerkall, fetch, Open Graph-refresh, processing, release eller publiseringswrite.

Takedownhandlingen er en intern sikkerhetsaction, ikke en offentlig lifecycle-API. Plattform-superadmin kan bruke den på tvers av tenants; aktiv tenant-`SUPERADMIN` og `GRUPPEADMIN` kan bruke den i egen tenant; redigerer/leser og cross-tenant object-ID-angrep avvises. Successresponsen inneholder bare ny selection/revisjon, review-event-ID, idempotens/dispositions, anchorcursor og aggregerte delete-tall. Source-checksum, reasonaudit, ledgerhistorikk, private paths og release-ID eksponeres ikke i public API, PUBLIC eller image response.

### Brave-kontrakt

Standardforslaget består av lagret aktørnavn og automatisk kommune bare når aktøren har nøyaktig én kommune. Ved flere kommuner må én velges eksplisitt. Kategori og aktivt tilknyttet person legges bare til ved eksplisitt valg. Fra eierbeslutning2026-11-14 kan egne aktørtags også velges eksplisitt; navnene legges i synlig query som `query_edited=true`, uten strukturerte ID-er eller skjulte rangeringssignaler. Ingen tags/notater sendes automatisk. Den eksakte teksten er synlig og redigerbar, og det brukes ingen AI. Strukturerte kommune-/kategori-/person-refinements gjelder bare det urørte deterministiske forslaget. Ved første manuelle tekstendring nullstiller klienten alle chips og ID-er. Backend avviser en crafted request med `query_edited=true` og nonempty refinement, signerer provenance kun som `manual_edit` og lar dermed ingen skjulte refinement-signaler påvirke lokal rangering. Manuell tekst sendes uendret innenfor lengde-/ordgrensene.

Provideradapteren bruker `GET https://api.search.brave.com/res/v1/images/search`, server-side `X-Subscription-Token` og de eiergodkjente faste parameterne `country=NO`, `search_lang=nb`, `safesearch=strict`, `spellcheck=false` og `count=200`, i tråd med Braves offisielle [API-referanse](https://api-dashboard.search.brave.com/api-reference/images/image_search) og [Image Search-dokumentasjon](https://api-dashboard.search.brave.com/documentation/services/image-search). `search_lang=nb` er godkjent fordi den offisielle enumen ikke støtter `no`. Timeout, rate limit, providerfeil og malformed respons oversettes til kontrollerte API-feil uten å eksponere nøkkelen.

Full providerrespons lagres aldri. Bare eksakt query og det normaliserte, nødvendige delsettet for kandidaten — blant annet tittel, publisher/domene, dimensjoner, thumbnail, bilde-URL og kildeside når feltene finnes — bæres i kortlivede signerte referanser; appen oppretter ingen persistent kandidatmodell eller søkehistorikk. Ved valgt Brave-bilde lagres `brave_image_search` og provider på review-eventet, mens source-URL og side-URL er tomme. Dette følger Braves [standardvilkårs](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service) begrensning på lagring/caching uten særskilte storage-rettigheter; redaktørens godkjenning må fortsatt dekke rettighetene til selve bildet.

Appens omtrent 30 minutter gamle signed-ref må ikke forveksles med providerens egen logging. Braves [privacy policy](https://api-dashboard.search.brave.com/privacy-policy) opplyser at standard query-logger kan beholdes i opptil 90 dager; Zero Data Retention krever Enterprise/egen avtale.

Eierbeslutning2026-11-14 fjerner de to lange provider-/operatorforklaringene fra bildeflaten. Providerens retensjon og kundens avtaleforpliktelser består. Ved resultater vises rettighetspåminnelsen om at redaktøren må kontrollere bruken før godkjenning. Prosjekteier har godkjent parametrene; tidligere copy er nå overstyrt som beskrevet. Braves gjeldende Terms punkt 4(c) krever at hver End User er bundet av en skriftlig avtale med Customer med forpliktelser vesentlig tilsvarende 3(b), og legger ansvaret for nødvendige privacy notices/samtykker på Customer. Dette er en manuell operativ avtaleplikt, ikke en egen samtykkemotor i API-et. Staginggaten 2026-08-11 bekreftet 30 live-kandidater, privat originalpreview, secure fetch og processing med `search_lang=nb`; ingen credentialverdi ble eksponert. Credentialen ble da deaktivert. Dette er historisk: dagens staging har dokumentert eierbinding og Brave aktivt bare for denne ene kontoen.

Foto krever enten ingen fokusverdier eller begge verdiene; manglende zoom betyr `1.0000`. Fokus må være endelig tall i intervallet 0–1 og zoom et endelig tall i intervallet0.1–3. Logo/contain avviser enhver fokus- eller zoomverdi. Ved zoom≥1 krympes cover-vinduet som før. Ved zoom<1 tillates plass rundt hele bildet med hvit sluttflate og samme klient-/servergeometri; ingen kilde-stor paddingcanvas allokeres. Kildeoppløsning er fra2026-11-14 ikke en hard readiness-gate: gyldige bilder resamples til de tre faste onlineformatene, og redaktøren vurderer serverpreview før bruk. Source byte-/pixelgrenser, tenant-scope og secure fetch er uendret.

### Signering, tilgang og approval

Referansene er tidsstemplet, omtrent 30 minutter gamle maksimalt, og bundet til tenant, Organization og autentisert bruker. Caller kan ikke levere fri proveniens, asset-ID eller rendition-sett ved approval. Lesere kan lese image state og interne rendition-previews, men kan ikke starte discovery, søk, URL-oppretting, fetch, upload, processing eller approval. Når featureflagget er av, feiler rutene før nettverk, storage eller bildedomene-write.

Asset-alttekst kan være eksakt tom streng; den fylles ikke skjult med aktørnavn. En ikke-tom whitespace-only verdi avvises. Den separate systemfallback-selectiontjenesten krever fortsatt ikke-tom fallbacktekst. Brave og upload kan ha tom `source_url` i eventet; øvrige ikke-tomme source types krever URL.

Schema-migrasjon `0027` omskriver ingen data og kan reverseres mens alle selection- og event-altverdier fortsatt er ikke-tomme. Etter første blanke asset-/event-alt er den forward-only fordi de gamle databaseconstraintene avviser raden. Operativ rollback er da feature-off og en fremoverrettet retting; en pre-deploy-backup må tas og verifiseres før aktivering. Data skal aldri omskrives til en skjult aktørnavn-fallback for å tvinge schemaet bakover.

Schema-migrasjon `0028` legger additivt til `ImageRenditionSet.zoom` med default `1.0000` og constraint 1–3. Eksisterende rows beholder dermed dagens cropsemantikk. Reverse er tillatt så lenge alle rows fortsatt har default; den blokkeres før feltet droppes dersom en non-default zoomoppskrift finnes, fordi tap av zoom da ville gjøre historisk rendermetadata uriktig.

Uploadtjenestens filgrense er 15 MiB. Staging-nginx har 16 MiB request-body-grense for å gi plass til multipart-overhead. 3D.2-konfigurasjonen og faktisk multipartflyt er deployet og stagingverifisert.

Den godkjente overgangen i [ADR-009](../decisions/ADR-009-PUBLIC_IMAGE_RUNTIME_RELEASE_DELIVERY_AND_RESTORE_SAFE_DENY_STATE.md) er implementert med default-off kode-/eksempelgater og er aktiv i staging gjennom ignorert miljøkonfigurasjon:

- et strukturert `image`-objekt får `kind` med enum `asset|system_fallback`, `alt_text`, nullable `credit` og `square`-, `landscape`- og `share`-renditions med `url`, `width` og `height`
- bare CRM-kontrollerte renditions eller systemfallback blir aktive bildekilder etter cutover
- offentlige rendition-URL-er blir absolutte HTTPS-URL-er
- intern kilde, proveniens, review, audit og privat original eksponeres ikke
- `thumbnail_image_url` og `preview_image_url` beholdes midlertidig som deprecated aliaser; etter cutover kommer begge fra samme `PublicImageProjection` og peker til `image.square.url`
- aliasene fjernes bare i en senere eksplisitt API-versjon eller integrasjonsfase
- aliasene og `image.square.url` kan ikke divergere
- API-lesing gjør ingen ekstern bildefetch

Canonical app-URL-er og public rendition-URL-er skal bygges fra miljøkonfigurerte, allowlistede site- og media-origins, ikke fra vilkårlig request-host.

`PublicImageProjection` er read-only og blir eneste resolver for public API, PUBLIC HTML og head. Den gjør ingen HTTP-/DNS-oppslag, decode, render eller storage-write og leser samme journal/read-model som serving-gaten. De interne refsene og previewene er ikke public projection eller public serving.

`PUBLIC_IMAGE_PROJECTION_ENABLED=False` er kode-/eksempelstandard og styrer projection/shadow; den ignorerte stagingverdien er `True` etter den separate [shadowgaten](../status/STAGING_PHASE_3E2_SHADOW_2026-08-24.md). Projection krever gyldige site-/media-origins slik at både static fallback og release-URL-er er absolutte. Den reproducerbare, skrivebeskyttede fullkataloggaten er `python manage.py audit_public_image_projection`; request-shadow kjøres bare for detail, ikke for hele listen. `PUBLIC_IMAGE_API_SCHEMA_ENABLED=False` styrer target-response og OpenAPI; den ignorerte stagingverdien er `True` etter [3E.3-cutovergaten](../status/STAGING_PHASE_3E3_CUTOVER_2026-08-24.md). Schemaflagget krever projection og controlled serving. Med schemaflagget av er responsefeltene og legacyverdiene uendret. Med flagget på kommer `image` og begge deprecated aliasene fra samme projection. `PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=False` er en separat global PUBLIC/head-gate og krever projection, targetschema, serving og gyldige origins; den ignorerte stagingverdien er `True`. Ingen tenant-enrollment er innført uten en konkret blocker.

Projection og byte-serving deler samme fail-closed validering av publication, tenant/Organization/selection/revision/rendition-sett, eksakt tre mappinger, canonical keys og immutable snapshots. Projection autoriserer alle tre varianter gjennom 3E.1Cs read-only bridge, men leser ikke bildefiler. Serving beholder den separate byte-/filverifikasjonen. Ved ukjent eller utilgjengelig safety-state returnerer projection production fallback v1, aldri legacybilde. Fallback v1 gjenbruker de visuelt kontrollerte 3B.1-bytene på canonical `fallback-{square,landscape,share}.png`-stier og bruker blank alttekst.

Endelig endepunktliste skal genereres fra aktive ruter og kontrolleres mot Swagger/OpenAPI.
