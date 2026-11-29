# Feature: Public

## 6C – felles tekstlig stedsprojeksjon, defaultOFF – 2026-11-29

`place_public` brukes av API/liste/HTML og autorisert kontaktpreview. Bare aktive,
eksplisitt offentlige stedsrelasjoner i eksakt canonical domain projiseres.
Personsted krever dessuten publisert aktør og aktiv publish_person-kant; ingen
personkart-/markørrute inngår. Teksten trenger ingen koordinater/providerkart.

Særskilt gated `structured_places` har minimert sted/type/land/kontekst/rolle/
primær/tekstlabel og relevant fast SSB-/©Kartverket-/CC BY4.0-kreditering. Råtekst,
proveniens, privat sted og CRM-kontekst inngår aldri. Aktør/personlenker, redirect-
referanser og kilder batchhentes; requestcache hindrer vekst per offentlig rad.

Reell gammel stedstekst beholdes før godkjent PlaceDomainAuthority, også når nye
relasjoner mangler. Først etter separat godkjent mapping/cutover erstattes den av
offentlig stedsvalg. Deretter kan privat legacytekst heller ikke drive søk.
Flaggrollback etter marker feiler lukket i PUBLIC og preview; ingen skjult
avpublisering, fallback eller cutover er utført i leveransen.
[Felt, kilder, tester og faktisk status](../operations/STRUCTURED_PLACES.md).

## 6B – relasjonsspesifikk kontaktmålprojeksjon, fortsatt inaktiv

`contact_public.project_people` er felles målresolver for API/HTML og privat
Editor-preview. Bare eksplisitte kanalvalg og rolle/tittel på aktiv publisert
aktørkobling inngår, uten Person.title/is_public-fallback. To nye kontaktgater
er defaultOFF. Etter en senere enveis kontaktmarker gir flaggrollback503/no-store.
Dagens PUBLIC består før marker. Reell mapping, offentlig API-overgang og
aktivering er ikke utført. [Kontrakt og tester](../operations/CONTACT_RELATIONS.md).

## Publication writer i inaktiv D1 – 2026-11-29

Managed Org-writer kan endre is_published bare med separat PUBLISH og eksplisitt
global bekreftelse. Publisert core/offisiell e-post krever EDIT_PUBLISHED_CORE;
core/tagg/notat-save er atomisk og auditert. PRIVATE notater/interne tags inngår
aldri i PUBLIC. Ingen reell publisering eller gateaktivering er utført.
Eksisterende kontakt-/telefon-/imagekontrakt består. Unødvendig legacynotat i
image-prefetch deferred, uten ny resolver/projeksjon eller endret releasehistorikk.
[Presis felt-/autorisasjonsgrense](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--inaktiv-samlet-profil-notatwriter-2026-11-29).

## Leveranse C – teknisk stagingverifisert, target fortsatt av 2026-11-29

[PR #130](https://github.com/fredrik-stack/kreative-norge-crm/pull/130) er ordinært
merget til `cfa9bc628e784391b65143deea083d4ea95d2fc2`. Separat review på base
`6fd2531ff7ffbec8bdb64e9ad00f2bbd4c2ca268` / head
`5693cf2bca1e4c4449fce133dcbcd8c74dcd1930` har ingen gjenstående blokkere.
[PR-CI46200753234](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46200753234)
og [main-CI46201436584](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46201436584)
er SUCCESS6/6. Isolert PostgreSQL16:852 tester OK med ett opt-in-browser-skip;
15 målrettede C-/concurrencytester og faktisk desktop1280/mobil390 Chromium mot
syntetisk Django LiveServer består. Den opt-in-browseren ble kjørt lokalt;
ordinær CI er beholdt. Eksisterende bilde-E2E venter på dekoding av samme512px-
krav, uten endret bildekontrakt. Dokumentasjonens reversevern er presisert og
re-reviewet: det kontrollerer authority, ikke en generell audit-/restoregaranti.

API-only er kilde-/dependencyverifisert fra mergecommiten, image
`sha256:dd157be5ecd99902e950b21d516903a04798a8a91d8e4d59f7120947262dc491`.
Frontend fra PR #128 / `ed6a155b1da81814dc0582f2611552198a43faef`, web-image
`sha256:f6ead77145a288a20a5adb9c1886cc570f8b3b3a639550bcf88e0e0c101d6668`
og samme web-container/bundlebytes er bevart. API bygger på eksisterende image
med låste dependencies, direkte Gunicorn og ingen automatisk migrate,
collectstatic eller installasjon. Bare nødvendig nginx-configtest/upstreamreload.
DB-container, miljø, Docker/Compose, mounts, media/static, Caddy, hostbridge og
installerte driftsfiler er uendret.

Kun `0044_canonical_public_tag_fence` ble anvendt med eksplisitt MigrationExecutor,
READ COMMITTED/2s lock_timeout/30s statement_timeout. Restplanen er tom. Ingen
nye tabeller eller rader bortsett fra én migrasjonsrad. Ny SQL-funksjon
crm_tag_cutover_ready og erstattet authority-insertguard er kontrollert mot
kildekroppene; øvrige målte schemakataloger består. Alle63 tabellers eksisterende
rader, relasjoner, timestamps/canonical-stamps og gammel migrasjonshistorikk er
sammenlignet i ferskt stille vindu og bevart. Ingen reelle profiltestwrites.

Fersk **SHADOW_MATCH/writes0**, ingen blokkere:62 godkjente kilder→58 begreper,
77 aktør-/26 personkoblinger,0 nye/endrede/manglende kilder og122 publiserte
aktører. Faktisk target-serializerrespons er nøyaktig legacyresponsen med bare
godkjente shared tags erstattet/deduplisert, innen samme READ ONLY/REPEATABLE
READ-snapshot. Hele private manifest/digest ligger utenfor Git. Rapporten gir
activation_allowed=false og er **ingen apply-/aktiveringsplan**.

Alle sju gater er effektivt og varigFalse, inklusive
CANONICAL_PUBLIC_PROJECTION_ENABLED. Authority, EditorialTagAudit, canonical audit,
medlemskap, avtaler/aksepter/tilbakekallinger, fullmakter, notatoverlays og
notatkopibatcher er0. Ingen shared-/PUBLIC-cutover, note-copy eller image-home-
transfer. API/HTML/søk/filtre bruker fortsatt legacyruntime; C-target er teknisk
klart bak avslått gate. Samlet D og reelle tilgangs-/restoreporter gjenstår før
noen autoritetsovergang kan vurderes.

Autentisert API/session/Admin, membership-Admin skrivebeskyttet også for superuser,
legacy privatnotat og private tags er leseverifisert.128 aktører/157 personer,
62 legacyTags,8 InternalTag/104 aktør-/131 personkoblinger og A-kopi58/77/26/62/1
består.122 publiserte Editor-previews matcher PUBLIC (28 asset/94 fallback),
privat preview/feil-tenant-avvisning og Brave-eiergrense består,0 providerkall.
HTTPS bevarer hele målte PUBLIC-payload,122 canonical-ID-er, to representative
entydige aliaser/ID/HTML/301 og seks bildevarianter, samt aktive JS/CSS-bytes/MIME.
Alle mediafiler og hele ledgerbytes/denyhistorikk er uendret; safety READY75→75.

Arkiver `kreative-norge-staging-20261128T233527Z` og
`kreative-norge-staging-20261128T233650Z` har arkiv-ID-/dumpchecksum-bundet
fullverify og isolert PostgreSQL16-restore, med schema-/funksjons-/taggkontroller.
Egne restorevolumer er fjernet; ingen prune, compact eller live restore.
Uavhengig ny runtime-readback bekrefter normal API/web, tom restplan og tre
aktive/enablede timere; backup-/verify-services inaktive. C-vedlikeholdsvinduet
er avsluttet. Eiers avtale om ingen redigering under samlet A–D-økt består.
Dokumentasjonsmerge utløser ingen ny deploy, og D fortsetter automatisk.

[Sanitert maskinevidens](../status/evidence/phase6a-canonical-public-0044-2026-11-29/checks.json).
Live schemabevis dekker kolonner, constraints, triggere og crm-funksjonskropper,
ikke alle indekser/sekvenser/eiere/grants/views. Restore følger etablert prosedyre
med ekstra schema-/taggkontroller, ikke alle restaurerte radfingeravtrykk.
Ingen ny eiergodkjenning av visuelt design eller aktivering påstås.

## Leveranse C – inaktiv canonical målprojeksjon 2026-11-29

**Implementert og nå teknisk stagingverifisert som dokumentert ovenfor, fortsatt inaktiv:**
`CANONICAL_PUBLIC_PROJECTION_ENABLED=False` er en egen fail-closed gate. Uten
SharingDomainAuthority og med gaten av beholdes legacy API/HTML. Med markør og
gaten av svarer PUBLIC 503/no-store; flaggrollback åpner aldri gamle lesere.
Gaten på uten gyldig authority/assignment feiler også lukket. Ingen markør,
bruker, avtale, medlemskap eller publisering opprettes automatisk.

API, HTML, søk og filtre bruker samme canonical Organization-PK og samme
SharedOrganizationTag-grunnlag fra aktørens SharingDomain. Flere assignments
gir én offentlig rad. Taggobjekter beholder formen id/name/slug, men **target-ID
og slug tilhører SharedEditorialTag**, ikke legacy Tag. Klienter må derfor hente
katalog/filtre på nytt ved den senere, eksplisitte kompatibilitetsgrensen;
gamle tagg-ID-er er ingen target-aliaser. Org.nr.-aliaser/ID-ruter og eksisterende
kontakt-/telefonregler består. PRIVATE data inngår ikke i projeksjon eller søk;
ACTIVE/publish_person/is_public gjelder fortsatt for publiserte kontaktpersoner.
Organisasjonsnotat og personens rå legacykontakt/notat er ikke nødvendige reads.
Bildeprojection, releases, media/fallback/deny og Brave gjenbrukes uendret.

Målresponsen rendres ferdig i én PostgreSQL READ ONLY / REPEATABLE READ-
transaksjon, med 2s lock_timeout/30s statement_timeout og no-store. Ingen
streaming eller fallback ved feil. Batch-prefetch gir ikke en taggquery per kort.

**0044** legger bare til SQL-funksjonen `crm_tag_cutover_ready(bigint)` og
utvider eksisterende authority-insertguard. Ingen tabell/raddata/backfill.
Guard låser domain og reevaluerer etter eventuelle ventende legacywrites:
alle kildeidentiteter, godkjent proveniens, domain/tenant, vokabular og eksakte
aktør-/personkoblinger må stemme med kopien. Nye/endrede kilder eller targetdrift
stopper overgangen. Interne tags/notater og legitime private endringer påvirker
ikke taggklassifiseringen. Etter authority er legacytags frosset av 0043;
autoriserte shared writes kan endre target uten å reimportere historisk snapshot.
Dette er en **før-overgangsgaranti**, ikke en løpende legacy/target-synkronisering.

### Skrivebeskyttet shadow og senere cutover

`shadow_canonical_public` har bare dry-run, ingen apply. Den krever eksplisitt
scope-path (eksakt domain og alle tenants), environment, expected-database,
operator-id og 40-tegn code-baseline. Bruk eksisterende verifiserte operatør-
identitet; dette er ingen shared brukerfullmakt. Kjør mot verifisert skjema0044 i
READ ONLY/REPEATABLE READ. Manifest-path må ligge utenfor repo, i privat 0700-
katalog, og skrives 0600 uten overskriving. Hele plan/digest/individuelle verdier
forblir private. Stdout inneholder bare SHADOW_MATCH/BLOCKED, writes0, aggregater
og blokkeringskoder; activation_allowed er alltid false.

Shadow bruker den faktiske PUBLIC-serializeren og bildeprojection i samme
snapshot. Target skal være nøyaktig legacyresponsen med bare godkjente, dedupliserte
shared tags erstattet. Nye/endrede/manglende kilder, scopefeil eller forskjeller
stopper; ALREADY_MANAGED kan ikke brukes som ny kopiplan. Ingen reparasjon.
En eldre SHADOW_MATCH er datert evidens og aldri autoritativ for senere apply.

**Aktivering er ikke utført.** Før senere authorityovergang: fullfør D sine
core/notat/image-home-/managed-Editor-kontrakter, reelle eksplisitte medlemskap/
vedtatt avtale/egenaksept og nødvendige bevarings-/restoreporter. Varsle vedlikehold,
stopp og tøm gamle skrivere/lesere, ta fersk baseline/backup/restore og shadow,
og bruk én gjennomgått overgang med SQL-fence før target-gater åpnes. Ingen
markør kan slettes eller legacynotater gjenopplives som rollback. Før semantic
writes kan API-kode tilbakeføres med additivt0044 beholdt; etter authority må
rollbackkode kjenne markøren og feile lukket. Destruktiv schema-reverse eller
live restore inngår ikke. 0044 sin reverse nekter dersom authority er registrert; dette er ikke et generelt
audit-/restorevern. Denne leveransen autoriserer ingen schema-reverse.

Lokal verifikasjon omfatter syntetisk multiassignment, private søkefelt, alias-
konflikt, stale kopitilstand, auditert shared endring, fresh recheck etter lockwait,
konsekvent snapshot ved samtidig write og faktisk desktop-/mobilbrowser.
Separat review/CI og faktisk stagingevidens følger leveranseportene før deploy.

## Taggkopi A – stagingutført, ingen aktivering 2026-11-28

Godkjent 62→58-mapping er nå atomisk kopiert og uavhengig read-back-verifisert:
58 begreper,77 aktør-/26 personkoblinger,62 proveniensrader,én batch. Legacy/private
rader og koblinger er bevart; ingen nye capabilities eller PUBLIC-reader er
aktivert. Seks gater er av. [Faktisk bevis og autoritetsgrense](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-a--godkjent-mapping-utført-2026-11-28).


## API/taggskjema stagingverifisert, PUBLIC uendret – 2026-11-28

API er nå PR #125 / `4e84d7f04c20ece2b5491a04dcfe8259f6d40bd6`, schema0042.
Frontend PR #121, PUBLIC API-/HTML-/bildeprojeksjon, media, Brave og safety består.
Seks tomme shared-tabeller og READY/writes0-plan aktiverer ingen taggprojection
eller shared tilgang. [Sanitert bevis og grenser](../operations/SHARED_EDITORIAL_TAGS.md#teknisk-stagingverifisert-fortsatt-inaktiv--2026-11-28).
Tidligere daterte runtimeidentiteter nedenfor beskriver historiske leveranser.

## Godkjent taggpolicy, fortsatt legacy-projeksjon – 2026-11-28

Eier har godkjent 62 historiske vanlige tags som 58 Shared editorial-begreper.
Dette avklarer klassifiseringen av disse kildene, med fire eksplisitte grupper;
Sami/Sápmi og alle private InternalTag holdes separate. Nye/endrede kilder
klassifiseres ikke gjennom det daterte vedtaket. [Operatør- og tilgangskontrakt](../operations/SHARED_EDITORIAL_TAGS.md).

Dagens PUBLIC-kompatibilitet endres ikke. Framtidig `public_shared_tags` bruker
bare shared relasjoner i publisert aktørs domain, feiler lukket ved legacydrift
og har ingen private/unmapped/legacy-fallback. Den er ikke koblet til dagens
PUBLIC og publiserer ikke personens egne tags. PUBLIC-target-cutover og samlet
reader-/writerovergang krever fortsatt separat implementering/godkjenning.
Tidligere omtale av uavklart mapping nedenfor gjelder historisk status: bare de
62 navngitte kildene er nå godkjent; øvrige kilder og faktisk apply er uavklart.

## Canonical PUBLIC-identitet – teknisk stagingverifisert 2026-11-15

**Faktisk runtime:** PR #123 / API `c602e229e6e637aa50c412f598b9e2f7c6d8f3d9`,
image `sha256:a3f27a4c08f5733dcb1559b79cb222a4a5037e20c4710abca6f4e51dac080020`.
Frontend fra PR #121 / `4d2740043c73ed1b560876585ebdb5ce743891d3` og web-image
`sha256:dc5c71bc54267780913cd504abce7e59a148646cffc69f24a5f6340ba63d29a4` er bevart.
DB-container, schema 0041, miljø, dependencies, mounts, hostbridge, operative
filer, media/static og øvrig infrastruktur er uendret. API starter direkte
Gunicorn; ingen migrate, collectstatic, seed, dependencyinstallasjon eller apply.
Kun nødvendig nginx-configtest/upstreamreload; ingen web-/frontend-recreate.

[Sanitert evidens](../status/evidence/canonical-public-2026-11-15/checks.json)
registrerer fersk, varslet pause på omtrent 207 sekunder. Alle 56 tabellers
rader/felt/relasjoner/tidsstempler/stamps og migrasjonshistorikk er eksakt
sammenlignet. Målte schemakataloger består av kolonnenes type/null/default/lengde,
constraintdefinisjoner/-validering, triggerdefinisjoner/-status og `crm_%`-
funksjonskropper. Dette er ikke full sammenligning av indekser, sekvensegenskaper,
views, eiere, grants eller annen metadata. 128 Organizations/157 Persons består.
Private tabell-/profilfingeravtrykk, responsinnhold og miljøverdier er ikke publisert.

**PUBLIC-kontroller:** 122 publiserte rader med unike canonical_id, tre nye
ID-detaljer (én eksisterende aktør uten org.nr.), to entydige gamle org.nr.-API,
HTML-ID/301, manglende alias/ID og to upubliserte ID-er. Sammenlignede API-lister
og representative detaljer er identiske etter at bare canonical_id fjernes.
PUBLIC HTML-liste/detail er bevart; eksisterende tilfeldig taggrekkefølge er
normalisert bare i isolert operatørrender. Faktiske HTTPS-kall bekrefter ny
ID-detalj, gamle aliaser/HTML, uendrede JS/CSS-bytes/MIME/indexreferanser og seks
asset-/fallback-bildevarianter. Ingen tvetydige publiserte aliaser fantes i
staging. Konflikt-/multiassignment- og øvrige negative tester gjenbruker PR #123s
801 backend-/58 siste målrettede tester og grønne PR-/main-CI, 6/6; ingen
syntetiske profiler, assignments eller positive writes er opprettet i staging.

**Editor/bilder/safety:** Eksisterende autentisert API/session/Admin-lesing,
interne tags/notater, publiserte Editor-previews lik PUBLIC, beskyttet privat
preview, batchlesing, scope-avvisning og Brave-eiergrensen er leseverifisert.
Ingen providerkall, ny approval/complete, bildevalg, release eller profilwrite.
Alle gamle image-/release-/fallback-/media-/denydata og hele ledgerbytes er
bevart, READY 73→73. Fem tilgangs-/writer-/notatgater er effektivt og varig av;
øvrige flagg og Brave-nøkkel/eierbinding er uendret. Forvaltnings-/avtale-/audit-/
medlemskaps-/overlay-/kopibatchtabeller er fortsatt tomme.

**Drift og bevisgrenser:** Pre-backup `kreative-norge-staging-20261115T212116Z`
og post-backup `kreative-norge-staging-20261115T212230Z` har fullverify og isolert
PostgreSQL 16-restore uten nettverk mot live DB. Private kopier av etablerte
backupmoduler hopper over prune/compact; installert kode er uendret. Restore
validerer etablert schema-/kontakts-/historikkgrunnlag og ferske private-tag-antall;
56-tabellers eksaktsammenligning gjelder live før/etter, ikke full radfingerprinting
av alle restoretabeller. Engangsvolumer er ryddet, timere aktive/enabled og
redigering frigitt. Før runtimeendring ble to lesefeil i operatørverktøyet
(header-case og containerens localhost) rettet og separat re-reviewet. Avbrutt
forsøk er bevart privat; nytt kontrollområde og fersk baseline ble brukt.
Dette var ingen data-/schema-/safetyreparasjon eller deployreplay.

Dette verifiserer identitets-/kompatibilitetsdelen. **Ingen canonical PUBLIC-
målprojeksjon, publication-writer, shared/writer/strict-tenant/overlayaktivering,
notatkopiering eller taggklassifisering er utført.** Full cutover krever fortsatt
uttrykkelig eiergodkjent mapping av uklassifiserte legacytags og senere godkjent
publication-/aktiveringsflyt. Daterte snapshots gir ikke fullmakt eller ferskt
grunnlag for fremtidig data-apply. API-rollback bevarer 0041, nåværende data,
media/releases og nyere safety-/deny-state; ingen schema-/data-reverse.
Dokumentasjonsleveransen følger separat review/PR/merge/CI og deployes ikke.

## Canonical PUBLIC-identitet før cutover – 2026-11-15

**Vedtatt:** ADR-011 §10 bevarer Organization-PK som offentlig identitet.
**Implementert (nå teknisk stagingverifisert):** `canonical_id` er et additivt, read-only heltallsfelt
på hver public API-rad/detalj, alltid samme eksisterende PK. Det er verken
assignment-ID, tenant-ID, org.nr., revision eller ny hub. API-listen, ID-detalj
og eksisterende HTML-side starter i publiserte Organization-rader; ingen join
mot assignments kan multiplisere disse. Flere reelle Organization-PK-er med
samme signal/org.nr. holdes adskilt; dette slår ikke sammen duplikater.

**Eksplisitt kompatibilitetsgrense:**

- `GET /api/public/actors/` beholder alle eksisterende felter og legger bare til
  `canonical_id`. Kontakt-/telefonvalg og bilde-/legacytagginnhold består.
- `GET /api/public/actors/id/<canonical_id>/` er ny, read-only ID-detalj med
  nøyaktig samme legacy-kompatible respons som eksisterende detail.
- `GET /api/public/actors/<org_number>/` er fortsatt org.nr.-alias, aldri et
  heuristisk PK-oppslag. Ett publisert treff gir samme 200/JSON; null eller flere
  distinkte publiserte treff gir samme 404 uten telling, ID-er eller kandidater.
  Interne treff teller ikke og påvirker ikke svaret. Ingen ny normalisering.
- HTML `/public/actors/id/<actor_id>/`, kortlenker og canonical/head beholder
  eksisterende PK-identitet. Org.nr.-ruten beholder 301 ved ett publisert treff
  og 404 ellers. ID-rutene virker uten org.nr. eller ved tvetydig alias.
- Ingen nye writes eller publication authority. `is_published` er fortsatt
  autoritativt i denne compatibility-grensen; assignments gir ingen publisering.

**Bevart:** PUBLIC-image projection, release/fallback/media/ledger/safety,
image-home/legacytenant, Editor, Brave, kontakter, rå aktørdata og alle gater.
Ingen modell-/migrasjons-/dataendring eller ny aktivering. Samme serializer og
prefetch/projection brukes for begge API-detaljer; ingen ny bilderesolver.

**Ikke levert/aktivert:** full canonical PUBLIC-targetprojection med shared
editorial tags, ny publication-writer/capabilityflyt, shared tilgang eller
legacydeprecation. Dagens `Tag`-innhold beholdes som eksisterende compatibility-
data. Det er ikke erklært shared editorial eller brukt som grunnlag for nye
PUBLIC-publiseringer. Full cutover krever eksplisitt eiergodkjent taggmapping;
uklassifiserte tags skal holdes utenfor fremtidig shared/PUBLIC-target til da.
Denne beslutningen blokkerer ikke identitetsfeltet eller det sikre aliasoppslaget.

Faktisk test-/review-/merge-/CI-status føres i prosjektstatus/PR #123. Den opprinnelige
kodeleveransen forbød staging; den separat bestilte tekniske etappen ovenfor er nå
utført uten schema-/data-apply eller PUBLIC-target-cutover. Rollback av
kode krever ingen schema-revers; nye klienter må tåle manglende `canonical_id`
eller ny rute dersom de rulles tilbake til kode før denne leveransen. Gamle
API-URL-er og HTML-lenker beholdes, og data/media/nyere deny-state bevares.



**Editorretting2026-11-15:** Aktørnavn i Editor-fallback, færre skjulte bilde-
requests og restaurerte interne tags endrer ikke PUBLIC-projeksjonen eller
publiserte bildebytes. Interne tags er kun Editor-data i riktig tenant og
inngår ikke i PUBLIC, provider eller shared taxonomy. [Kontrakt/status](../architecture/SECURITY_AND_ROLES.md#editor-bilder-og-historiske-interne-tags--2026-11-15).



## Bildebytte og onlinekvalitet – 2026-11-14

Alle fire kilder kan åpnes direkte også når aktøren allerede har et bilde.
Små gyldige bilder resamples; redaktøren vurderer serverpreview og bekrefter
rettighetene før samme bilde tas i bruk for Editor og eventuell PUBLIC.
Eksisterende releases og publiseringsvalg endres ikke automatisk. Ny kompakt
Brave-flate har eksplisitte egne taggvalg og første nye rad i synsfeltet;
filvelger og drag-and-drop bruker samme sikre behandling.
[Implementasjon og leveransestatus](../architecture/SECURITY_AND_ROLES.md#bilderedigering-etter-desktoptest--2026-11-14).
PR #115 /67a95ad er stagingverifisert uten reelle bildewrites eller migrasjon.
122 publiserte Editor-previews er like PUBLIC, gamle bytes/historikk er bevart,
og fem øvrige gater er av. Ingen ny visuell eieraksept påstås.
Eldre daterte no-upscale-/kildeprioritetsbeskrivelser er overstyrt av ADR-007.



## Ett bekreftet aktørbilde – stagingverifisert 2026-11-09

Foto kan zoomes ut til10 % med hvit bakgrunn, eller inn til300 %. Standard er100 %.
Etter preview, rettighetsbekreftelse og eventuell kreditering brukes én handling:
«Bekreft og bruk bildet». Separate PUBLIC-/standardbildeknapper fjernes. Bildet
klargjøres også for en upublisert aktør, men blir først offentlig når aktøren
selv er bekreftet for offentlig visning. Samme release følger senere publisering;
avpublisering sperrer bilde-URL-ene igjen. Ved teknisk feil kan bekreftelsen
fullføres eksplisitt uten nytt bildevalg eller automatisk retry.
[Kontrakt, tester og status](../architecture/SECURITY_AND_ROLES.md#samlet-bildebekreftelse-og-zoom-ut--2026-11-08).
PR #113 /efba875 og bare0040 er stagingverifisert med leseprober; nye positive
bildereiser er syntetisk testet lokalt/CI. Editor viser upubliserte bilder privat,
mens PUBLIC forblir sperret. Eldre v1-bildevalg omskrives ikke.

## Bilderedigering – avgrenset retting, stagingverifisert 2026-11-08

PUBLIC-handlingen ligger etter preview og intern rights approval. Editor bruker
samme autoritative bilde som PUBLIC ved aktiv cutover og oppdaterer kort/modal
straks; en intern approval uten release viser fortsatt fallback. Legacykandidater
består. Brave har synlige alternative queryer og opptil200 transient treff i
puljer på12; «Vis flere» sender ikke et nytt søk og skjulte treff previewhentes
ikke. Ingen automatisk publisering eller garanti for Facebook-/operatorresultater.
[Kontrakt, visuelt grunnlag og stagingstatus](../architecture/SECURITY_AND_ROLES.md#avgrenset-bilderetting--2026-11-08).
PR #111 / eksakt API/frontend `2a86bb4` er stagingverifisert uten bildewrites.
Alle 122 publiserte Editor-previews samsvarer med PUBLIC (4 asset /118 fallback);
syntetiske lokale E2E viser umiddelbar oppdatering og PUBLIC-handling nederst.


## Eksplisitt bildeflyt – stagingverifisert2026-11-08

Editor skiller internt godkjent bilde fra bildet som brukes offentlig. Etter
preview og eksplisitt rettighetsbekreftelse velger redaktøren separat «Ta bildet
i bruk på PUBLIC». Aktørprofilen må allerede være publisert. Preview fra PUBLIC
bruker samme projeksjon som kort, detalj og bilde-URL-er. Ingen gamle URL-er
konverteres automatisk. «Bruk standardbilde i stedet» bevarer bildehistorikken;
rettighets-/personvernkrav håndteres fortsatt med formell takedown.
[Server-, Brave- og driftskontrakt](../architecture/SECURITY_AND_ROLES.md#editor-bildepublisering-og-en-brave-konto--kodeleveranse-2026-11-08).
PR #109 er stagingverifisert med syntetisk aktør, erstatning/fallback og tre
serverte bildevarianter. Brave er aktivert bare for eierkontoen. Reelle aktørbilder
er ikke endret; eier kan ferdigstille dem med separat rettighets- og PUBLIC-valg.


## Helhetlig ferdigstilling – presisering 2026-10-24

[PUBLIC-V1 og samlet produktaksept](../status/EDITOR_PUBLIC_UI_COMPLETION_PLAN_2026-10-24.md)
samler liste/søk/filter og aktørdetalj med offentlig kontakt-/stedsvisning.
Konkretisering kan gå parallelt under fase 6; implementering krever nødvendige
6A–6C-kontrakter og kan gå parallelt med import. Begge Google Maps-aktørkart er
fortsatt v1-omfang i separat KART-V1, uten å blokkere kjerneimport. PUBLIC er ikke
ferdig bare fordi 7E/importen lukkes. Detaljdesign, filter-/API-valg og forholdet
til Musikkontoret.no er fortsatt åpne; ingen ny integrasjon eller administrasjons-
flate vedtas. Daterte bevis nedenfor er ikke en ny visuell helhetsgodkjenning.


**Status:** grunnløsning implementert; kontakt-, lenke- og tittelregel stabilisert i fase 2; 3E.3-bilde-/head-cutover er `CLOSED / ACTIVE` i staging

Public skal vise et kontrollert utvalg av publiserte aktørdata i et symmetrisk og skalerbart grensesnitt.

Dagens public API fungerer, og HTML-visningen brukes i staging. Public API og public HTML bruker samme kontaktregel: personer vises bare når `OrganizationPerson.status=ACTIVE` og `OrganizationPerson.publish_person=True`, og e-post/telefon vises bare fra `PersonContact` med `is_public=True`.

`Person.email` og `Person.phone` brukes ikke som offentlig fallback. PUBLIC HTML-kort lenker til kanoniske ID-baserte aktørsider, slik at publiserte aktører uten organisasjonsnummer fortsatt får fungerende detaljside.

På PUBLIC HTML beholdes telefonens rå skrivemåte som synlig tekst. Når kontakten
har lagret canonical E.164-identitet, bruker lenken dette som `tel:`-mål;
manglende canonical identitet gir ikke-klikkbar råtekst. Public API-shape og
publiseringsreglene er uendret.

Når en publisert kontaktperson har `Person.title`, vises tittelen både i public API og på PUBLIC HTML-kortet. Null eller tom tittel gir ikke en tom visningsrad eller et tomt API-felt.

Etter 3E.3-gaten bruker API, PUBLIC list/detail og delingsmetadata samme read-only bildeprojection i staging. Kort og hero bruker square, Open Graph/Twitter bruker share, og canonical kommer fra konfigurert site-origin. Manglende eller ikke-autorisert asset gir production fallback v1 med blank alttekst, aldri legacybilde. Kode-/eksempelstandarden `PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=False` bevarer sikker opt-in; den ignorerte stagingverdien er `True` etter dokumentert aktivering og rollbacktest.

Nye publiseringsvalg i Editor starter avslått. En telefon fra legacy-feltet kan repareres til en privat primær `PersonContact` gjennom en eksplisitt, dry-run-først-kommando, men blir aldri offentlig som bivirkning.

Editor viser nå den effektive kombinasjonen av `publish_person` og
`PersonContact.is_public` per aktørkobling. Dette er forklarende UX rundt dagens
mellommodell, ikke relasjonsspesifikk kontaktpublisering og ikke full ADR-005.

Staging-data ble rettet 2026-07-26 slik at eksisterende e-postkontakter er offentlige, unntatt at tre navngitte aktør-person-koblinger er interne via `publish_person=False`.

`ADR-005` har besluttet at personkontakt senere skal publiseres per aktør–person-kobling gjennom én felles offentlig projeksjon. Den langsiktige omleggingen er ikke implementert. Endelig visuelt design, filtrering, API-versjonering og integrasjon mot Musikkontoret.no er fortsatt uavklart.

[ADR-011](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md)
har i tillegg godkjent én framtidig PUBLIC-identitet og global publication state
per canonical Organization. Identitetsdelen er additivt implementert i leveransen ovenfor; full
canonical targetprojection er ikke implementert/aktivert. Dagens legacy-scope
og tags består fortsatt i kompatibilitetsprojeksjonen. Målprojeksjonen skal returnere aktøren én gang,
bruke bare shared editorial tags og aldri eksponere assignments eller private
overlays. Offisiell `Organization.email` følger aktørens PUBLIC-state uten et
nytt `publish_email`-flagg; telefon beholder eget publiseringsvalg. Structured
places og actor-only maps følger nå den godkjente
[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md),
men er ikke implementert. PUBLIC-kartet gjelder bare Organizations med
eksplisitt offentlig OrganizationPlace, tilstrekkelig source-backed/system- eller
brukerbekreftet Place og gyldig godkjent koordinat. Autoriserte tenantbrukere kan
publisere relasjonen med riktig capability; plattform-superadmin er ikke et
kartkrav, og OrganizationPlace kopieres ikke per assignment. Tvetydige Places og
personer får aldri kartpunkter, Organizations uten koordinat forblir i listen,
og Google skal kunne være deaktivert uten at PUBLIC-listen eller aktørsidene
slutter å fungere. Google krever i tillegg en separat, juridisk godkjent Customer
Application-vilkårsgate med gjeldende End User Additional Terms- og
Privacy-lenker.
