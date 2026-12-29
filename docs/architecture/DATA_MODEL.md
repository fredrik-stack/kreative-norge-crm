# Data Model

## 0076 og 0077 – modellprøve i Import 2.0

0076 opprettet `ImportModelOffer` og `ImportModelBudget`.
Tilbudet knyttes til en analyse og en kandidat og lagrer lokale valg
og status. Et tomt `CLOSED`-stempel bevarer fullføringssperren for
prøvejobben etter opprydding. Regnskapet per trinn består uavhengig
av prøvejobben. Beløp er heltall i mikro-USD.

0077 erstatter bare `import_model_tier_cap`. Regnskapet fra 0076 må
fortsatt være gyldig, også den eldre grensen for `EXCERPT`. Tabellen
kan romme fem kall med inntil 2 USD samlet reservasjon per trinn for
Global. Den ordinære arbeideren bruker bare `IDENTITY` eller `CATEGORY`
som høyeste trinn i et samlet kall. Den isolerte sammenligningen
har separat aggregert regnskap og én delramme på 2 USD. Dette utvider
ikke [eiermandatet](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md).
Ingen omskriving av jobbdata eller nullstilling av kostnader. Ved feil
stans modellbehandlingen, bevar regnskapet og rett fremover. De gamle
grensene kan avvise nye reservasjoner ved nedmigrering.
Se [drift og kontroll](../operations/IMPORT_MODEL_TRIAL.md).

## 0068 – aktørprofil i delt Editor

Skjemamigrasjon uten omskriving av eksisterende rader. Nytt valgfritt
`ManagedProfileCommit.classification` lagrer sorterte kategori-ID-er før og
etter en eksplisitt endring og bekreftelsesstatus. Låste tildelinger,
avtale, bruker og revisjon kontrolleres i samme transaksjon. Førtriggeren
tillater bare de konkrete innsettingene og fjerningene for denne aktøren.
Utsatt kontroll sammenligner sluttsett og kategori-hierarki. Direkte endring
av katalog eller koblingsrad er fortsatt sperret. Den separate importplanen
fra 0063 består. De fem sosiale feltene inngår i samme skrivestempel og
revisjonskontroll som telefon og nettside. Gamle kvitteringer bevares.

Ved feil stans skriving og kontroller skjema, journal, mediefiler og siste
fullverifiserte kopi. Reversering til 0067 er sperret etter første lagrede
kategorikvittering. Bevar data og rett fremover etter gjenåpning.

## Privat bildevalg ved oppretting

0064 legger bare til ActorImageDraftReceipt. En unik UUID per skjema og
tidspunktet da skjemaet ble brukt hindrer dobbeltlagring. Raden inneholder
ingen profil, bildekilde eller brukeridentitet. Første binding krever en
gyldig signatur og følger profiltransaksjonen helt til commit.
[Eksisterende valg og utløp](../operations/IMAGE_DISCOVERY.md#bilde-før-aktøren-har-id).

## 7D – fullføring av en gjennomgått import

0063 legger til ImportCompletion med én uforanderlig kvittering per
jobb og analyse og en unik operasjon. ImportDelivery har én oppgave
per kvittering og ordinal for rapport eller konkret bildevalg. Tidligere
importjobber endres ikke. Databasens kontroller forvalter medlemskap i
kategorier og utvidede profilfelt i en autorisert transaksjon.
[Fullføring og tilbakeføring](../operations/IMPORT_V2_COMPLETION.md).

## 7B – versjonerte analyseresultater og private bildevalg

0058 legger til kompakte, versjonerte ImportAnalysisResult-poster med
kandidat-, kilde- og problemreferanser. 0059 innfører typed provideroppgaver,
forsøksbudsjett og avhengigheter i samme PostgreSQL-kjede. 0060 legger til
ImportImagePreparation og append-only ImportPreparedImageApproval. Valgt
grunnlag peker til immutable asset og renditionset gjennom eksisterende
bildemodell. 0061 utvider resultatkontrakten for dashboard, reviewklargjøring
og uttrykkelige utelatelser. Historiske analyse- og utkastrevisjoner beholdes.
[Arbeidsdata og restore](../operations/IMPORT_V2_ANALYSIS_WORKER.md).
[Retensjonskontrakt](../operations/IMPORT_V2_RETENTION.md).

## 7B-A – vedvarende arbeidsgrunnlag

0057 legger til ImportAnalysisRun, ImportAnalysisTask og ImportAnalysisAttempt. Analysegrunnlaget peker til en immutable utkastrevisjon med kildemanifest.
[Kontrakt og verifikasjon](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7A – aktiverings- og retensjonsgrense, 2026-11-29

Privat lagring og reviderte utkast er merget. `IMPORT_V2_ENABLED` og de15
forutgående6A/6B/6C-gatene forblir OFF i levende staging. Ingen nysharedtilgang via
superuser/grupper/legacyfallback. [Godkjent retensjonsretning](../operations/IMPORT_V2_RETENTION.md)
er ikke implementert samlet retensjon; reell upload er HOLD. Se den gjeldende
7B-statusen ovenfor.


## Privat import v2 – additive 0055–0056, teknisk stagingverifisert 2026-11-29

ImportJob.workflow_version(default1), ImportFileSnapshot, ImportDraftState og append-only ImportDraftRevision gir kilde-/fil-/revisjonskjede uten datakonvertering. SQLconstraints/immutabletriggere og deferred commitkontroll bevarer kilde og sammenhengende revisjonshistorikk. 0055–0056 er anvendt i staging: 87 tabeller og tom migrasjonsplan; alle tre nye tabeller er tomme og gamle jobber forblir v1. [Modell, rollback og faktisk isolertrestore](../operations/IMPORT_V2_START.md).

## 6C – global Place og typed stedsrelasjoner – 2026-11-29

0052–0054 er additive:12 tomme tabeller, ingen seed/backfill eller gammel
stedsfeltendring. Global Place har stabil intern ID, land/type/kontekst,
SOURCE/USER-verifisering, status/revisjon/redirect og separate immutable
PlaceSourceIdentity-rader med namespace, ekstern ID, versjon, gyldighet og
proveniens. Place har verken tenant-/domain-eier eller koordinater. Global
forvaltning krever egen grant; immutable PlaceChange binder faktisk write og audit.

OrganizationPlace/PersonPlace følger canonical objektets eksakte SharingDomain,
uavhengig av tenantassignments. Flere steder, BASE/ACTIVITY_LOCATION/OTHER,
maks ett aktivt primærsted, eksplisitt privat/offentlig status, råtekst/proveniens,
revisjon og historikk. PlaceRelationCommit dekker hele atomiske aggregatet.
PlaceDomainAuthority er enveis godkjent mappinggrense, uten apply-rute eller
seed. Gamle `Organization.municipalities`/`Person.municipality` bevares frem til
separat godkjent cutover.

GeographicTenantRuleSet, immutable GeographicTenantRule og GeographicRuleChange
gir domainbundet versjon/gyldighet/audit med16 standardregler. De gir kun råd,
aldri assignment/tilgang. [Presise modeller, SQL-vern og status](../operations/STRUCTURED_PLACES.md).

0050 legger til tom ContactDomainAuthority og ContactWriteCommit, med enveis
cutoververn, atomisk audit/read-back og SQL-dekning av offentlig aktøreffekt.
0051 tillater ny Person/egen assignment bare med receipt i samme transaksjon.
Ingen backfill, reell marker, medlemskap eller avtale opprettes ved migrering.
[Samlet6B-kontrakt og faktisk leveransestatus](../operations/CONTACT_RELATIONS.md).

## 6B – additivt kontakt-/relasjonsgrunnlag teknisk stagingverifisert

0049 legger til private, nullable sammenligningsnøkler, koblingsspesifikk
rolle/tittel/domain og eksplisitte OrganizationPersonContactPublication-rader.
Primær per person/type og canonical kant per domain/aktør/person er unike.
Eksisterende kontaktverdier, legacytitler og global publisering beholdes uten
backfill. Gamle API-er/Admin får ingen nye skrivefelt. [Mandat, kartlegging,
invarianter og leveransestatus](../operations/CONTACT_RELATIONS.md).

## D2 – teknisk stagingverifisert metadata, ingen reell image-home 2026-11-29

[PR #134](https://github.com/fredrik-stack/kreative-norge-crm/pull/134) er ordinært
merget til `0034a64d08499813344c35bb78f494b19d884ecd`. Separat review uten blokkere
bandt base `bca898e04529cfdb1701928ca7a9ac416071a76f` til head
`b54df5e0991d5960e60b59dd5a8fe8fbff1aaedd`. Merge bevarer også separat reviewet
D1-evidens fra PR #133; forskjellen fra kode-head til target er bare dokumentasjon.
[PR-CI46208033372](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46208033372)
og [main-CI46208783046](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46208783046)
er SUCCESS6/6. PR-CI:882 backendtester OK, ett opt-in-browser-skip. Lokalt13 home-
tester/42 kombinerte regresjoner, frontend91/TypeScript/bygg og15 faktiske
Chromium desktop 1280/mobil 390-reiser består. To eldre fixtures ble flyttet til
før authority fordi det nye vernet korrekt avviste direkte assignmentopprettelse
etter overgangen. Ingen SQL-vern ble svekket.

API/frontend er kilde-/bundleverifisert fra samme merge. API-image
`sha256:fb76995399262c1da3d3bcc77dd4955ec3aa6a11f63b369543102dad6ce926a7`,
web-image `sha256:92f7c37e3a144b0c3e4e3834681d5b4d4ddd805effaac07373afccd83e8fd77a`.
Eksisterende images/dependencies, miljø/mounts, DB-container, Docker/Compose,
media/static, Caddy og driftsfiler er bevart. Direkte Gunicorn, ingen automatisk
migrate/collectstatic/installasjon; gamle frontendassets beholdes med ny bundle.

Kun `0046_image_home_and_assignments` er anvendt én gang med eksplisitt
MigrationExecutor, READ COMMITTED/2s lock_timeout/30s statement_timeout.
65→68 tabeller: OrganizationImageHome, ImageHomeAudit og CanonicalAssignmentAudit
er tomme. Åtte funksjonskropper og ti triggere er kildebundet kontrollert;
42 constraints inklusive tre nye constraint-triggere på gamle tabeller er
verifisert. Gamle D1- og tilgangsvern består. Alle65 tidligere tabellers rader,
relasjoner, timestamps, canonical stamps og migrasjonshistorikk er bevart;
bare én migrasjonsrad er ny. Øvrig målt schema består. Ingen backfill, home,
assignment, transfer, reelle rettigheter, profiltestwrites eller notatkopiering.

Første preflight stoppet før DB-leseren startet: katalogassertene var146772 byte
og overskred Linux-grensen for ett kommandolinjeargument. API ble ikke stanset,
og migrasjon/deploy/dataoperasjon ble ikke forsøkt. Samme leserkode/SQL ble
flyttet til stdin, uten semantiske unntak. Avgrenset retting fikk separat review
på manifest `72bff9c1f70a2d9a44993de1b6d368359bd0b5d725e5badd5287d25c3f51785c`.
Endelig vindu tok ny baseline, som også matcher D1s siste rader og ledger.
0046 ble aldri reversert eller gjentatt.

Pre-arkiv `kreative-norge-staging-20261129T010956Z` og post-arkiv
`kreative-norge-staging-20261129T011119Z` har arkiv-ID-/dumpchecksum-bundet
fullverify og isolert PostgreSQL16-restore med ekstra schema-/funksjons-/
tagg-/privathistorikkontroller. Egne restorevolumer er fjernet; ingen live
restore, prune, compact eller historisk datarydding. Uavhengig ny read-back
bekrefter eksakt runtime, tom restplan, tre aktive/enablede timere og inaktive
backup-/verify-services. Vinduet er avsluttet med normal drift.

Sju gater er effektivt og varigFalse. Alle nye ruter er stengt med404 uten
writes, og de nye modellene er ikke registrert i Admin. Ingen reelle homes,
assignments eller brukerreiser er aktivert. Authority, canonical/tagg-/privatnotat-
audit, commitbevis, medlemskap/avtaler/aksepter/fullmakter, overlays og kopibatcher
er fortsatt0. Den gamle Editor-/Admin-/session-/PUBLIC-bruken er leseverifisert,
med skrivebeskyttet membership-Admin også for superuser.

128 aktører/157 personer,62 Tags,8 InternalTags/104 aktør-/131 personkoblinger og
A-kopi58/77/26/62/1 består.122 publiserte Editor-previews matcher PUBLIC (28 asset/
94 fallback); privat preview/feil-tenant-avvisning og Brave-eiergrense består,
0 providerkall. HTTPS verifiserer ny JS/CSS/MIME og uendrede relevante PUBLIC-
payloads, canonical-ID/alias/HTML/301 og seks bildevarianter. Hele media-/
ledgerbytes og denyhistorikk er uendret, safety READY75→75.

D2 er metadata-/operasjonsgrunnmur. Privat image-bridge og samlet note/home/
assignment-cutoververn følger videre innen D, med eksisterende gater av. Ingen
full6A-aktivering eller flerbrukerdeling påstås. Eiers ingen-redigering-avtale
for samlet A–D-økt består til samlet sluttvarsel. Dokumentasjonsmerge deployes ikke.
[Sanitert maskinevidens](../status/evidence/phase6a-image-home-0046-2026-11-29/checks.json).
Live schemabevis omfatter kolonner, constraints, triggere og crm-funksjonskropper,
ikke alle indekser/sekvenser/eiere/grants/views. Restore bruker etablert prosedyre
med ekstra schema-/tellinger, ikke alle restaurerte radfingeravtrykk.

## Leveranse D1 – additiv managed profil-/notatmetadata 2026-11-29

0045 tilføyer to tomme immutable historikktabeller: PrivateNoteAudit uten råtekst
og ManagedProfileCommit med UUID/eksakt scope/opaque før-ettertoken. Eksisterende
CanonicalWriteAudit får operation_id, transaction_id, previous_write_stamp og
publication_confirmed, samt publish som tillatt handling. Begge noteoverlays får
revision0, is_deleted=False og updated_at, med NULL-tombstoneconstraint. Ingen
source-note endres/kopieres, assignment opprettes eller migreringsseed kjøres.
Nye SQL-guards krever fersk transaksjonell autorisasjon og audit etter authority;
legacy core/notes/relatert M2M og fysisk notatsletting kan ikke omgå tjenesten.
Core-stamp inkluderer nå offisiell aktøre-post; ingen eksisterende UUID endres av
migrasjonen. Kun0045 er nå teknisk stagingverifisert på PR #132-merge, tom restplan.
63 gamle tabellers data/stamps er bevart; to tomme historikktabeller gir65.
Eksakte før-/etterkataloger og ni funksjoner/17 triggere består. Ingen note-copy
eller aktivering. [Driftsevidens](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-29).
[Modell-/write-/revisjons-/rollbackgrense](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--inaktiv-samlet-profil-notatwriter-2026-11-29).

## Leveranse C – SQL-fence for canonical PUBLIC 2026-11-29

0044 oppretter ingen modell/tabell eller rader. `crm_tag_cutover_ready(bigint)`
kontrollerer domainets godkjente kildeidentiteter/proveniens/vokabular og eksakte
legacy→shared aktør-/personkoblinger. Authority-insertguard reevaluerer dette etter
domainlås før permanent markør. Ingen datareparasjon eller ny assignment.
Etter markør beskytter 0043 gamle skrivere; målprojeksjonen bruker eksisterende
canonical PK/SharedOrganizationTag, ikke et nytt PUBLIC-lager. InternTag/notater
holdes separate. Gaten er av; kun0044 er nå teknisk stagingverifisert, ingen cutover.
Alle gamle63 tabellers rader/stamps og øvrig målt schema består; kun de to
SQL-funksjonene og én migrasjonsrad er tilsiktet delta.
[Reader-, shadow- og rollbackkontrakt](../features/PUBLIC.md#leveranse-c--inaktiv-canonical-målprojeksjon-2026-11-29).

## Leveranse B – additiv autoritetsgrense 2026-11-28

0043 legger til tom SharingDomainAuthority (én immutable markør per SharingDomain,
operatør-ID, godkjenningsreferanse, kodebaseline og tidspunkt) og transaction_id/unik nullable operation_id på
EditorialTagAudit. Ingen seed/backfill eller endring av profiler/legacy/private
koblinger. DB-triggere er dormante uten markør; senere managed writes krever
atomisk autorisert audit. Markøren er ikke et grant og har ingen aktiv oppretter.
[Kontrakt og rollbackgrense](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--inaktiv-editor-reise-og-autoritetsgrense-2026-11-28).


**Faktisk staging:** PR #128 / `ed6a155b1da81814dc0582f2611552198a43faef`, API og
frontend, kun0043/tom restplan er verifisert etter grønne PR/main-CI og separat
review. Authority/audit tomme, seks gater av; alle gamle data og bilde-/safety-
kontrakter bevart. Ingen aktivering. [Sanitert evidens og bevisgrenser](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-28).

## Taggkopi A – stagingutført, ingen aktivering 2026-11-28

Godkjent 62→58-mapping er nå atomisk kopiert og uavhengig read-back-verifisert:
58 begreper,77 aktør-/26 personkoblinger,62 proveniensrader,én batch. Legacy/private
rader og koblinger er bevart; ingen nye capabilities eller PUBLIC-reader er
aktivert. Seks gater er av. [Faktisk bevis og autoritetsgrense](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-a--godkjent-mapping-utført-2026-11-28).


## Shared editorial tags – additiv modell 2026-11-28

0042 oppretter seks tomme, additive tabeller med domain-/FK-/unikhetsvern og
immutable vokabular/proveniens/audit/batchhistorikk. Ingen gamle modellfelt
eller serializers/API/Admin-ruter endres. Ett default-av-flagg beskytter nye
server-side read/write-kontrakter; capabilities krever eksplisitt medlemskap,
gjeldende agreement og eksakt scope, uten global rollefallback. Private tags
leses/skrives bare i eget tenant-scope. Legacy Editor/PUBLIC/import er fortsatt
autoritative, og senere drift må avklares før shared aktivering.
[Modeller, felt-/audit-/token-/operatørkontrakt og stoppgrenser](../operations/SHARED_EDITORIAL_TAGS.md).
Ingen staging-schema/apply eller aktivering inngår i kodeleveransen.
Separat stagingetappe har nå verifisert kun0042, seks tomme tabeller og
READY-plan/writes 0 med alle seks gater av. Alle gamle data og private tags er
bevart; ingen mapping-apply eller autoritetsovergang. [Faktisk stagingevidens](../operations/SHARED_EDITORIAL_TAGS.md#teknisk-stagingverifisert-fortsatt-inaktiv--2026-11-28).

## Canonical PUBLIC-ID, ingen schemaendring – 2026-11-15

`canonical_id` er et read-only API-kontraktsnavn for eksisterende Organization.pk,
ikke et nytt modellfelt eller ny identitets-/alias-/assignmenttabell. Eksisterende
PK-er, domainbindinger, assignments, is_published og canonical_write_stamp
beholdes. Flere assignments kopierer ikke PUBLIC-rader. Doble publiserte org.nr.
avvises ved aliasoppslag, men PK-identiteter merges ikke og får ingen ny global
org.nr.-unikhetsconstraint. Ingen migrasjon, seed eller data-apply. [Kompatibilitetsgrense](../features/PUBLIC.md#canonical-public-identitet-før-cutover--2026-11-15).



PR #123 / `c602e229…` er teknisk API-only stagingverifisert med fortsatt schema
0041 og tom migrasjonsplan. Alle 56 tabellers eksisterende rader/relasjoner,
tidsstempler, stamps og migrasjonshistorikk er eksakt bevart i ferskt kontrollvindu;
ingen aktør-/assignment-/publiserings-/tagg-/notat-/auditwrite. [Datert evidens
og målte schemakataloger](../features/PUBLIC.md#canonical-public-identitet--teknisk-stagingverifisert-2026-11-15).

## Historiske interne tags – 2026-11-15

0041 gjeninnfører InternalTag og de historiske Organization/Person.internal_tags-
relasjonene. Eksisterende kompatible tabeller/rader adopteres, med uendrede PKs,
navn, slugs, koblinger og timestamps; ren database får tomme tabeller. State-revers
beholder alle tabeller/data. `Tag` og framtidig shared editorial mapping er uendret.
PR #117 /`b63b7e4` er stagingverifisert:0041 adopterte de tre
historiske tabellene intakt uten DDL. Bare én migrasjonsrad er lagt til;
8 tags/104 aktørkoblinger/131 personkoblinger og alle gamle verdier/stamps er bevart.
[Adopsjonskontroller, tilgang og faktisk leveransestatus](SECURITY_AND_ROLES.md#editor-bilder-og-historiske-interne-tags--2026-11-15).



## Online-bildebehandling – 2026-11-14

Ingen modell-/schemaendring. `ImageRenditionSet.processing_version` og render-
config/hash identifiserer ny `phase3c-pillow-online-v3` når valgt oppskrift
krever oppskalering. Gamle v1-/white-frame-v2-sett og deres bytes beholdes.
Ingen automatisk konvertering, assignment-, profil-, notat- eller taggwrite.
PR #115 /67a95ad er nå stagingverifisert:0040/migrasjonshistorikken, registrerte
kolonneegenskaper, constraints, triggere og `crm_%`-funksjonskropper er sammenlignet
og uendret. Alle56 tabellers rader/tidsstempler/stamps er eksakt bevart.
Ingen schema-DDL er kjørt; detaljert bevisgrense følger lenken nedenfor.
[Kontrakt og faktisk leveransestatus](SECURITY_AND_ROLES.md#bilderedigering-etter-desktoptest--2026-11-14).


## Samlet bildebekreftelse og zoom ut – stagingverifisert 2026-11-09

[PR #113](https://github.com/fredrik-stack/kreative-norge-crm/pull/113), eksakt
API/frontend `efba875976564cf181fd8177c268bfce4e632e3c`, er levert etter separat
review/re-review og grønn PR-/main-CI, 6/6. Fotozoom er 10–300 %, standard 100 %,
med hvit flate under 100 %. «Bekreft og bruk bildet» erstatter de separate
PUBLIC-/standardbildevalgene. Samme godkjente bilde brukes privat i Editor og
følger aktørens senere publiseringsvalg; PUBLIC-URL-er for upubliserte avvises.
Gamle bildevalg/bytes/historikk er bevart og v1-godkjenninger konverteres ikke.

Kun schema 0040 utvider zoom-constrainten. Etter varslet eierpause bestod fersk
kontroll av alle 56 tabeller: gamle rader, tidsstempler, relasjoner og stamps er
bevart. Bare én ny migrasjonsrad og tilsiktet constraint er endret. 122 publiserte
Editor-previews er like PUBLIC (9 asset /113 fallback); én eksisterende privat
preview var lesbar for operatøren og avvist anonymt. Tre safety-batcher for syv
lister, ingen single-/legacykall per kort. Ingen profil-/bildewrite, v2-godkjenning,
notatkopiering eller aktivering av de fem avslåtte gatene. READY33→33; miljø,
DB-container, hostbridge og gamle media/static er uendret. Pre/post-backup,
fullverify/isolert restore, faktiske HTTPS-assets og normale timere er grønne.
[Kontrakt, sanitert evidens og kontrollbilder](SECURITY_AND_ROLES.md#samlet-bildebekreftelse-og-zoom-ut--2026-11-08).

[Varig eierregel](../development/WORKFLOW.md#levende-redaksjonelle-stagingdata--eierregel-2026-11-08)
bevarer levende redaksjonelle data og krever ferske planer/baselines og varslet
skrivefrys. Pausen er opphevet. Ingen ny visuell eieraksept påstås; dokumentasjons-
merge deployes ikke. Eldre daterte runtime-/testtall nedenfor er historikk.

## Avgrenset bilderetting – stagingverifisert 2026-11-08

[PR #111](https://github.com/fredrik-stack/kreative-norge-crm/pull/111), eksakt
API/frontend `2a86bb4df23d8aa87c31e70568adfa965bd30bc1`, er levert etter separat
review og grønn PR-/main-CI, 6/6. PUBLIC-handlingen avslutter bildeflyten;
Editor-thumbnail gjenbruker PUBLIC-projeksjonen og oppdateres uten refresh med
bevarte utkast. Brave har synlige søkeforslag og «Vis flere» i puljer på 12
fra opptil 200 treff, med previews bare for synlige treff. Intern approval og
PUBLIC-release er fortsatt separate.

Under varslet eierpause ble 122 publiserte Editor-previews sammenlignet med
PUBLIC: 4 asset og 118 fallback, alle like; reell detalj og eksakt scope er
leseverifisert. Syv tenantlister brukte tre safety-batcher og ingen single-
eller legacykall. Bare additiv read-only bridgekode er oppdatert på hosten.
Alle 56 tabeller, canonical-stamps, eksisterende media/static, miljø og DB-
container er bevart; ingen migrasjon, profil-/bildewrite eller ledgerhendelse.
Safety READY23→23, fem gater av, Brave fortsatt bare for eier. Pre/post-backup,
fullverify/isolert PostgreSQL16-restore, HTTPS-bundle og normale timere består.
[Kontrakt, sanitert evidens og bevisgrenser](SECURITY_AND_ROLES.md#avgrenset-bilderetting--2026-11-08).
Skrivefrysen er opphevet. Tre syntetiske skjermbilder viser kort kontrollgrunnlag;
ingen ny visuell eieraksept påstås. Dokumentasjonsmerge deployes ikke, og eldre
daterte runtime-/testtall nedenfor er historikk.


## Editor-bilder til PUBLIC – stagingverifisert 2026-11-08

PR #109 / API og frontend fra `4c2ca2b88dd51d982956935248445e0a104ed0b5`
er levert etter separat review/re-review og grønn PR-/main-CI,6/6.
Brave er liveverifisert og aktivert **bare for prosjekteierens eksplisitte konto**:
HTTP200/30 kandidater, annen syntetisk superuser avvist før provider. Ingen nye
brukere, medlemskap eller avtaler. Kun eier bruker CRM frem til solid v1.

Den dedikerte syntetiske bildereisen bestod processing/crop/zoom, eksplisitt
rights approval, separat PUBLIC-release, tre offentlige renditions, erstatning,
replay og fallback. Testaktøren er igjen upublisert; immutable historikk beholdes.
Ingen reelle aktørbilder eller gamle bilde-URL-er er automatisk endret.
Skjema0039/tom migrasjonsplan, reelle CRM-data og fem avslåtte tilgangs-/writer-/
notatgater er bevart. Safety er READY17 med bare fire forventede nye hendelser.
Pre/post-backup/fullverify/isolert restore og normale timere er verifisert.
Webretting av statiske rettigheter og cache-URL-er beholder identiske JS/CSS-bytes;
faktiske HTTPS-assets og appskallets referanser er kontrollert.
[Kontrakt, sanitert evidens og bevisgrenser](SECURITY_AND_ROLES.md#editor-bildepublisering-og-en-brave-konto--kodeleveranse-2026-11-08).
Eier kan nå ferdigstille aktørkort selv med separat bildepublisering og egen
rettighetsvurdering. Ingen ny visuell eieraksept eller neste produktetappe påstås.
Dokumentasjonsmerge utløser ingen ny deploy; eldre daterte leveranser er historikk.


## Streng tenantmodus – teknisk stagingverifisert, fortsatt av 2026-11-08

PR #107 / eksakt API `276592cf0ad77960dd83187b3e002afcc2edd3ab` er levert
API-only etter grønn review/re-review, PR-CI42495335446 og main-CI42495870458,
6/6. Frontend er uendret PR #105/8cc160e; skjema0039 og tom migrasjonsplan består.
Alle fem gater, inklusive ny streng tenantmodus, er effektivt/varig av.
Alle56 tabeller og eksisterende schema/auth/session/notater/tags/revisjoner/
bilder/PUBLIC er bevart; medlemskap0→0, avtale-/forvaltningshistorikk/audit/
overlays/kopibatch fortsatt0. Pre/post-backup/fullverify/isolert PostgreSQL16-
restore og normale timere/safetyREADY13 er verifisert. Ingen reelle
rettighetsendringer, testwrites, kopiering eller aktivering.
[Detaljert evidens, kontrakt og neste separate gate](SECURITY_AND_ROLES.md#streng-tenantmodus--stagingverifisert-med-gaten-av-2026-11-08).
Dokumentasjonsmerge utløser ingen ny deploy. Gammel fallback består aktiv frem
til separat kontrollert medlemskapsetablering og aktiveringsbeslutning.


## Streng legacytenanttilgang – inaktiv kodeleveranse 2026-11-08

Egen default-off `STRICT_TENANT_ACCESS_ENABLED` gjør eksplisitt aktivt
medlemskap og relevant rolle autoritativt for tenant-API/session/tenantvalg,
import/eksport og bildehandlinger når separat aktivert. Global rolle gir da
ingen adgang; eksisterende uscopede Admin-/operatørinnganger sperres. Avtaleaksept
kreves ikke for ren legacytenanttilgang. Avslått modus bevarer dagens adferd.
Ingen migrasjon eller reell data-/rettighetsendring. Stagingverifisering med
alle fem gater av er senere gjennomført som beskrevet øverst.
[Kontrakt, tester, oppstart og rollback](SECURITY_AND_ROLES.md#streng-legacytenanttilgang--implementasjonskontrakt-2026-11-08).


## 0039 – faktisk stagingtilstand 2026-11-08

Eksakt API/frontend `8cc160e` og bare0039 er teknisk stagingverifisert med tom
sluttplan. Tre nye tabeller har0 rader,17 constraints er validerte, fem triggere
er aktive og én ny funksjon matcher kilde. Ny juridisk referanse er NOT NULL
varchar(200), kontrollert separat; ingen avtaler/referanser er opprettet.
Alle gamle data i53 tabeller, inklusive canonical UUID-stamps, auth/session,
roller og tidligere kolonne-/constraint-/trigger-/funksjonsmetadata, er bevart.
Medlemskap er0→0; eksisterende avtalehistorikk/canonical audit/overlays/batch er0.

Alle fire tilgangs-/writer-/notatgater er effektivt/varig av. Avgrensede
serverautentiserte og faktiske HTTPS/browserlesekontroller bestod, inklusive
read-only medlemskaps-Admin. Ingen reell forvaltningshandling eller profilwrite.
Pre/post-backup/fullverify/isolert restore og normal timer-/safetystatus er grønne.
[Full kontrakt, bevaring og bevisgrenser](SECURITY_AND_ROLES.md#stagingverifisering-av-første-tilgangsreise--2026-11-08).
Daterte «ingen staging»-avsnitt nedenfor beskriver tidligere kodeleveranse.


## Første tilgangsreise – additiv0039, 2026-11-08

`AccessManagementGrant` er immutable sentral utpekning av én bruker til enten
medlemskapsforvaltning i eksakt tenant/domain eller avtalepublisering i eksakt
domain uten tenant. Request-UUID er unik; operatør, mandat og tid bevares.
`AccessManagementGrantRevocation` er immutable én-til-én tilbakekalling.
`MembershipManagementAudit` bevarer minimale historiske ID-er, før/etter rolle/
aktivstatus og tidspunkt, atomisk med støttet medlemsendring. Alle tre tabeller
har ORM- og SQL UPDATE/DELETE-vern; fullmaktens scopetype har CHECK-constraint.
Ingen modeller er registrert i Admin. TenantMemberships gamle Admin er read-only.

SharingAgreement får `legal_approval_reference` med tom default. Eksakt tekst og
avtale-/aksept-/revokasjonsaudit gjenbrukes; ingen reelle rader seedes. Reverse
avvises ved ny historikk eller juridisk referanse. Eksisterende medlemskap,
roller og CRM-data endres ikke av schema. Kun lokal syntetisk validering;
ingen staging/schema-apply. Alle nye operasjoner krever egen default-off gate,
uten endring av shared/writer/notatgater eller legacyautoritet.
[Full kontrakt og aktiveringsavhengigheter](SECURITY_AND_ROLES.md#forvaltningsfullmakter-og-første-tilgangsreise--2026-11-08).


## 0038 – faktisk stagingtilstand 2026-11-08

Eksakt API-kode `06e6594` og bare0038 er teknisk stagingverifisert. Ny audit er
tom,13 constraints er validerte, tre triggere er enabled og stamp-funksjonen
matcher godkjent migrasjonskilde. Sluttplanen er tom; ingen seed/post_migrate.
Alle tidligere felt, relasjoner, PK-er, publication og tidsstempler i52 tabeller
er bevart. Kun nye canonical_write_stamp-felt og tom auditstruktur, samt én
migrasjonsregistrering, er tilkommet.128 Organization-/157 Person-stamps har
typen uuid og NOT NULL og er stabile fra første schema-readback til slutt.
UUID-verdiene er privat metadata og publiseres ikke i Git.

Isolert post-restore bekrefter0038, tom audit,13 constraints/tre triggere og
NOT NULL UUID-metadata. Ingen testwrites eller schema-reverse er utført mot
staging. Writer/shared/notatgater er av og medlemskap/avtalehistorikk er tomme.
[Mandat, bevaring og legacykompatibilitetens bevisgrense](SECURITY_AND_ROLES.md#stagingverifisering-av-trinn-9--2026-11-08).
Dette er teknisk staginggrunnmur, ingen autoritetsovergang eller delt redigering.


## ADR-011 trinn 9 – additiv0038, kodegrunnmur 2026-11-08

`Organization.canonical_write_stamp` og `Person.canonical_write_stamp` er skjulte,
ikke-redigerbare UUID-felt. Eksisterende rader får kun ny metadata ved migrasjon;
ingen legacyfelt, domener, assignments, medlemskap eller avtaler endres. En
PostgreSQL-trigger fornyer stamp ved innsetting og ved faktisk endring av
Organization name/description/is_published eller Person full_name. Andre
oppdateringer bevarer DB-stamp, også når en gammel ORM-instans sender gammel
stamp tilbake. Feltet er utelatt fra Admin og eksisterende serializers.

`CanonicalWriteAudit` er immutable med historiske actor-/tenant-/assignment-/
domain-/agreement-/objekt-ID-er, handlingsnavn, forrige/neste canonical revisjon,
stamp, endrede **feltnavn** og tidspunkt. Ingen rå feltverdier eller privatdata.
ID-er er snapshots uten CASCADE; ingen reassosiering eller skjult profilbeskyttelse
innføres via nye FK-er. Unik objekt/revisjon, neste=forrige+1 og gyldig type/
handling er DB-begrenset. UPDATE/DELETE avvises også i SQL via eksisterende
historikkvern. Dette verner mot vanlig mutasjon, ikke privilegert DDL/TRUNCATE.

Canonical revisjon beregnes fra immutable audit under profillås og teller bare
støttede servicewrites. Ingen separat skrivbar counter/cache/hubmodell opprettes.
Reverse av0038 avvises ved enhver audithistorikk og krever READ COMMITTED og
profil-/auditlåser. Etter første semantiske write: behold schema/audit, slå av
writer og rett framover. [Full låse-, stale-, rollback- og cutoverkontrakt](SECURITY_AND_ROLES.md#adr-011-trinn-9--inaktiv-canonical-writer-2026-11-08).
Ingen staging/schema-apply eller funksjonell shared redigering i denne leveransen.


## 0037 – faktisk stagingtilstand 2026-11-07

API-kode `d410e8e` er teknisk stagingverifisert med bare0037 anvendt og tom
migrasjonsplan. De fire nye historikktabellene er tomme; 22 constraints,
11 aktive triggere og fire kildeverifiserte funksjoner er kontrollert, også
22 constraints/11 triggere/tomme tabeller i isolert post-restore. Nytt
`TenantMembership.is_active` er NOT NULL; medlemskapstall er0 før/etter, så
ingen reelle eksisterende medlemskapsrader er backfillvalidert. Ingen seed.
Alle tidligere felt/PK/tidsstempler/relasjoner og gamle schema-vern er bevart.
[Full evidens, tilgangsgrenser og neste gate](SECURITY_AND_ROLES.md#stagingverifisering-av-trinn-8--2026-11-07).
Ingen avtale-/akseptstate, shared-aktivering, notatkopiering eller authority-cutover.
Den opprinnelige lokale kodeleveransen beskrives datert nedenfor.


## ADR-011 trinn 8 – additiv0037, inaktiv grunnmur 2026-11-07

Nye tabeller: `SharingAgreement` (domain/immutable versjon/tekst/effective_at/
forfatter), `SharingAgreementAcceptance` (bruker/avtale/aksepttenant/tid),
`SharingAgreementRevocation` (unik aksept/actor/tid) og `SharingAccessAudit`
(DB-generert hendelse med minimale historiske ID-er/tid). ORM og PostgreSQL
UPDATE/DELETE-vern bevarer historikken; auditinnsetting er atomisk med kilden.
Agreement-/aksept-/revokasjons-FK bruker PROTECT; audit har historiske ID-snapshots.
`TenantMembership.is_active=True` innføres additivt og brukes bare i ny policy.
Ingen nye medlemskap, avtaler, aksepter eller datamigrering/seed. Ingen nye
Admin-/API-modeller eller funksjonelle shared lesere/skrivere.

[Detaljert kontrakt, constraints, capabilities, rollback og restoregrense](SECURITY_AND_ROLES.md#adr-011-trinn-8--inaktiv-tilgangsgrunnmur-2026-11-07).
Reverse av0037 avvises ved enhver ny historikkrad eller deaktivert medlemskap.
Legacydata og historisk image-/safety-state er uendret. Kun lokal syntetisk
validering i denne leveransen; ingen staging/schema-apply eller aktivering.


## Notatkopiering – schema0036 stagingverifisert 2026-11-07

PR #99-kode `48ac5976bb6cf396b12335e8a108370f3b57af8d` er teknisk
stagingverifisert API-only. Bare0036 er anvendt uten post_migrate/seed, med
tom sluttplan, validert PK/unikhet/positiv operator-ID-check og0 batchrader.
Begge overlaytabeller er fortsatt tomme; effektiv/varig gate er av.
Én read-only-plan er READY med 13 kandidater (7 tekst/6 tomme), 272 NULL utelatt,
ingen writes eller konflikter. Planen er ikke godkjent for apply. Eksisterende
DB-/auth-/sessiondata, miljø, media/static, frontend/DB og safety er bevart;
arkivbundne pre/post-restorekontroller er grønne. Se
[faktisk evidens og driftsforløp](../operations/TENANT_NOTE_OVERLAYS.md#stagingverifisering-2026-11-07--schema0036-gate-av).
Ingen notatkopiering, autoritetsovergang eller fullført ADR-011 trinn 7/6A.

## Operatørstyrt notatkopiering – kodeleveranse 2026-11-07

`TenantNoteCopyBatch` og additiv0036 registrerer miljø-/databasebundet unik
batchidentitet, request-/plandigest, operatør/kodebaseline, privat manifeststi
og PREPARED/COMMITTED_VERIFIED-kvittering. Ingen profil-/assignmentendring,
seed, adminregistrering eller datakopiering skjer ved migrering. Reverse avvises
ved enhver batchrad. Dette er operatørbevis, ikke bruker-/agreementautorisasjon.

`copy_legacy_tenant_notes` kopierer bare ikke-NULL note, tapsfritt og insert-only,
til egen eksisterende legacyassignment. Konsistent privat plan, låst omberegning,
samlet bevaringskontroll og atomisk DB-kvittering beskytter mot stale/konflikt og
tapte svar. Read-back skiller historisk commit fra dagens tilstand. Se
[full kontrakt og mandat](../operations/TENANT_NOTE_OVERLAYS.md#operatørstyrt-legacykopiering--kodeleveranse-2026-11-07).
Det opprinnelige kodemandatet omfattet ingen staging-/data-apply; separat
schema-/stagingstatus står ovenfor. Ingen notatlagring er aktivert. Legacy note er fortsatt
autoritet; overlays får ingen ny funksjonell reader/writer. Senere notataudit,
revision/tilgang og samlet autoritetsovergang er ikke implementert.

## Tenantprivate notater – inaktiv grunnmur stagingverifisert 2026-10-24

[Kode-PR #85](https://github.com/fredrik-stack/kreative-norge-crm/pull/85) er separat
reviewet og ordinært merget på `5c39ec51b3f5a7af20f05f2367d51afa0075e952`;
main-CI `40035930772` er SUCCESS, 6/6. Eksakt kode/image er deployet API-only,
og bare additiv0035 er anvendt. Begge overlaytabeller er tomme, FK/unikhet/PK og
identitetsvern er verifisert; `TENANT_NOTE_OVERLAYS_ENABLED` er effektivt/varig av.
Eksisterende CRM-innhold, miljø, media/static, safety og teknisk API/admin/PUBLIC
består; arkivbundne pre/post-backup-/restorekontroller er grønne og timere aktive.
Ett read-only inventar viser 273 NULL-, 6 tomme og 6 tekstnotater på 285 profiler,
med korrekt egen assignment og ingen observerte scopeavvik. 60 legacytags,
97 koblinger, 13 ubrukte; ingen klassifisering eller flytting.
[Sanitert stagingevidens](../status/STAGING_PHASE_6A_NOTE_OVERLAYS_2026-10-24.md)
og [mandat/rutematrise](../operations/TENANT_NOTE_OVERLAYS.md) beskriver grunnlag
og senere beslutningsbehov. Legacy note/tags er autoritative; ingen overlaylesing,
shared tilgang, private tags eller fullført trinn 7/6A. Evidenspublisering følger
GitHub; dokumentasjonsmerge utløser ingen deploy.


**Datert 6A.2-backfillstatus 2026-10-17:** Eiergodkjent eksakt plan er anvendt i staging: ett domain, sju tenantbindinger, 285 profilbindinger og 285 egne legacyassignments. Batch `phase6a2-staging-20261017-01` er COMMITTED_VERIFIED med matchende frisk read-back og separat no-op-plan uten restendringer. Bevaring og arkivbundet post-restore av faktisk backfill er verifisert. Samme API kjører og driftsvinduet er avsluttet med timere gjenopprettet; prosjekteier har bekreftet eksisterende Editor-/admin-/PUBLIC-lesing uten feil. STAGING VERIFIED / OWNER-CONFIRMED innen avtalt backfill-/bevarings-/lesescope, se [datert evidens](../status/STAGING_PHASE_6A2_BACKFILL_2026-10-17.md). Ingen shared-aktivering eller ferdigmelding av hele 6A. Midlertidig slettebegrensning består; senere catch-up/apply krever separat godkjenning. Skrivebeskyttet review av de åtte dokumentfilene er fullført uten kritiske eller viktige funn. Dokumentasjonen er publisert og PR-reviewet uten blokkerende funn i [PR #80](https://github.com/fredrik-stack/kreative-norge-crm/pull/80). Kontrollert dokumentasjonsmerge er bestilt 2026-10-17; faktisk merge/head og CI følger GitHub og SESSION WRAP-UP. Ingen ny drift eller applygodkjenning inngår. Eldre daterte avsnitt nedenfor beskriver historisk grunnlag.

**Status:** første kodebaserte oversikt

## Implementert tenantmodell og godkjent målarkitektur

Aktiv kode bruker fortsatt direkte tenant-eierskap: `Organization`, `Person`,
`OrganizationPerson`, `PersonContact`, `Tag`, import og bildeobjekter peker på én
`Tenant`, flere relasjoner bruker `CASCADE`, og det finnes ingen
aktiverte sharing-domain-/assignmentlesere eller -skrivere. Direkte tenant-eierskap er fortsatt autoritativt. 6A.1-leveransen nedenfor legger bare til skjema.

[ADR-011](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md)
er godkjent målarkitektur; full shared runtime er **ikke implementert**. Målmodellen beholder
eksisterende Organization-/Person-PK-er som canonical identitet innen ett
eksplisitt SharingDomain og legger tenantassignments additivt til. Canonical core
har ingen redaksjonell home tenant; tenantprivate notater, internal tags,
arbeidsstatus og lokale vurderinger flyttes til overlays. Dagens direkte tenant-
felt beholdes som legacy/home-scope gjennom en kontrollert overgang.

6A.1-skjemaetappen legger til parent-slettevern gjennom assignmentenes `PROTECT`. Før multiassignment aktiveres, må også autorisert assignmentfjerning og øvrige livssyklus-/skriveporter være verifisert. Shared editorial tags
og private internal tags skal være separate; dagens tenantbundne `Tag`-rader
klassifiseres ikke automatisk. Hver canonical Organization skal ha nøyaktig én
aktiv image-home-assignment i samme SharingDomain. Den bestemmer bare framtidige
private image writes; opprettelse og transfer skal aldri reassosiere historiske
assets, selections, releases eller ledgerstate.

## 6A.1 – implementert skjemagrunnmur 2026-10-13

**Leveransehistorikk:** gjennomgått leveranse gjennom [PR #75](https://github.com/fredrik-stack/kreative-norge-crm/pull/75) på `feat/phase6a1-domain-assignment-foundation`, fra `72ac4545fa7e54d3aafb249ec075a4fd01e168cf`. Skrivebeskyttet review av `e2231c16d8c1c43947b417a7337030b30b6c356a` ble gjennomført uten blokkerende funn; kontrollert merge ble bestilt 2026-10-13 og PR-en er merget på `b2d4725e8547f49c39256db188107f2ed29ed93c`, med main-CI `38419948624` success. 0033 ble anvendt i første stagingutføring; API-deploy ble da avbrutt av Compose ContainerConfig og gammel API tilbakeført. Senere recovery/nåstatus følger nedenfor og [datert evidens](../status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md). Shared funksjoner er ikke aktivert.

- `SharingDomain`: ordinær PK, navn, unik slug og opprettelsestid; ingen seed eller default-domain.
- Nullable `sharing_domain` på Tenant, Organization og Person, med `PROTECT` og FK-indekser. Alle eksisterende bindinger forblir NULL; PK-er og obligatoriske legacytenant-felt er uendret.
- `OrganizationTenantAssignment` og `PersonTenantAssignment`: obligatoriske profil-/tenant-FK-er med `PROTECT`, opprettelses-/oppdateringstid og unikhet per profil/tenant. Ingen redundant domain-kolonne, aktiveringsstatus eller ekstra indeks.
- Migrasjon `0033_domain_assignment_foundation` følger `0032_phone_identity_fields`: domain/tenant-binding → profilbindinger → assignmenttabeller. Bare skjemaoperasjoner, ingen backfill eller endring av eksisterende verdier.

**Historisk status etter recovery 2026-10-13, 17:41:33 UTC / 19:41:33 CEST:** PR #75 er merget på `b2d4725e8547f49c39256db188107f2ed29ed93c`. Etter den historiske recreatefeilen ovenfor kjører eksakt målimage i staging. 0033 er beholdt uten ny apply/reverse; schema, constraints, tre tomme nye tabeller, NULL-bindinger og alle 31 legacytabellers fingerprints er uendret gjennom recoveryen. Full 6A.1-stagingverifikasjon er fortsatt ikke erklært: autorisert Editor-/admin-HTTP mangler og ekstern HTTPS møter challenge. Runtime-adminskjemaene skjuler domain, og nye modeller er ikke registrert. Ingen shared writer, backfill, PUBLIC-cutover eller image-home er aktivert. Se [recoveryevidens](../status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md#kontrollert-api-recovery-2026-10-13).

**Gjeldende 6A.1-status, eierbekreftelse mottatt 2026-10-13:** STAGING VERIFIED / OWNER-CONFIRMED for den additive skjemagrunnmuren og API-runtime. Eksisterende tekniske bevis og skrivebeskyttet recoveryreview er supplert med prosjekteiers fullførte session-/Editor-/admin-/PUBLIC-lesing gjennom vanlig HTTPS. Dette er ikke nye automatiske tester eller ny schema-/runtimeendring. Ingen backfill eller shared-aktivering; full ADR-011 og hele 6A er ikke ferdige. [Eierbekreftelse](../status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md#prosjekteiers-lesebekreftelse-mottatt-2026-10-13). Dokumentasjonspublisering/merge rapporteres separat.

Database-FK-er, NOT NULL og unikhet beskytter referanser og duplikater. Assignmentenes `full_clean()` avviser manglende/ulik domain og manglende targets. `save()`, `QuerySet.update` og bulkoperasjoner kaller ikke denne valideringen automatisk; cross-domain-likhet er ikke en databasegaranti. Det finnes ingen støttet application-writer, API, adminregistrering eller kommando for de nye modellene/feltene. Nye felt er utelukket fra eksisterende adminskjemaer og serializers.

Assignmentenes `PROTECT` stanser direkte profil-/tenant-sletting og legacytenantens CASCADE mot en assigned profil, også ved assignment bare til annen tenant. Model-, QuerySet- og adminveier bruker Django Collector; dette er ikke SQL `ON DELETE PROTECT`. PostgreSQL-FK-er verner også direkte parent-DELETE. Legacydata uten assignments beholder dagens CASCADE. Eksplisitt assignmentfjerning og siste-assignment-/canonical-sletting er fortsatt senere autoriserte livssyklusleveranser.

**Historisk lokal verifikasjon før staging:** Docker med isolert PostgreSQL: CRM-suiten 582 tester bestått, safety-ledger 64 tester bestått og siste målrettede kjøring 12/12 bestått. `makemigrations --check --dry-run` fant ingen endringer. Testene inkluderer adminlagring, API-/tenantavgrensning, direkte SQL-FK-vern og forward/reverse/forward før semantiske writes. Ingen migrasjon var da kjørt mot eksisterende lokal CRM- eller stagingdatabase; senere staging-apply/recovery er beskrevet separat ovenfor. CI på eksakt publisert head følges i GitHub og leveranserapporten; baseline-CI erstatter ikke denne kontrollen.

Før senere backfill/write kreves nytt relevant inventar og støttede transaksjonelle tjenester som håndhever domain-endringer, alle bypassveier, autorisasjon, samtidighet, audit/revisjoner og øvrige ADR-011-porter. Ingen deling, PUBLIC-cutover eller image-home er aktivert. Historisk bilde-/release-/event-/ledgerstate reassosieres ikke.

Bare de nye migrasjonene kan reverseres når domain-bindingene og nye tabeller er tomme og ingen semantisk state tapes. Dette er testet med isolerte legacyfixtures; ikke en garanti for destruktiv rollback etter nye writes. Før senere staging-schema-apply kreves separat bestilling, eksakt commit, verifisert backup/gjenopprettingsgrunnlag og pre/poststate. Historisk 5A er ikke fersk databaseline.

## 6A.2 – lokal backfillmekanisme og integritetsvern

**Gjeldende stagingstatus 2026-10-14:** 0034 er anvendt og eksakt API-målcommit
`63743441a173d2c1b4c71d9f9011b93fbadd2ca4` kjører. Fem triggere/batchschema og
bevart legacyinnhold er teknisk verifisert. Alle domains/bindinger/assignments og
batchregister er fortsatt tomme/NULL; dry-run ga 578 forslag og null writes.
Ingen reell backfill eller shared-aktivering. STAGING VERIFIED / OWNER-CONFIRMED
innen API-/schema-/lesescope etter tekniske bevis og eiers lesekontroll;
se [datert evidens](../status/STAGING_PHASE_6A2_SCHEMA_DRY_RUN_2026-10-14.md).

**Historisk leveransestatus før staging:** Godkjent lokal implementering 2026-10-13; review uten blokkerende funn 2026-10-14.
Kode er publisert gjennom PR #77; kontrollert kode-merge uten deploy er bestilt
2026-10-14. Faktisk siste head, merge og CI følger GitHub og SESSION WRAP-UP. Ikke staginganvendt eller aktivert.
Ny 0034 legger til unik miljø/database/batchregistrering og fem PostgreSQL-triggere;
0033 er uendret, uten seed eller RunPython-backfill. `backfill_legacy_domain` har
read-only snapshot som default og separat eksplisitt apply. PK, legacytenant,
alle profil-/relasjons-/kontakt-/publication-/bildeverdier og tidsstempler bevares.
Bare godkjent domainopprettelse/binding og én egen legacyassignment skrives.

ORM-grensen verner domainfelt og assignmentmodeller. Triggerne bruker konflikterende
FOR SHARE-radlåser for targetvalidering; etablerte bindinger er immutable, bound
legacytenant kan ikke byttes og assignments kan ikke reassosieres/fjernes.
Apply låser konkret CRM-/operatørgrunnlag før fresh READ COMMITTED-plan, stale-check,
atomiske endringer og DB-kvittering. PREPARED er ikke COMMITTED_VERIFIED; en ny path
omgår ikke batchregisteret. [Runbookens låser og kvitteringskontrakt](../operations/LEGACY_DOMAIN_BACKFILL.md).

Vanlig legacyredigering består. Ny legacyoppretting gir fortsatt NULL/ingen assignment,
med eksplisitt catch-up før senere shadow. PROTECT gir prosjekteiergodkjent midlertidig
slettebegrensning også for én egen legacyassignment; API gir kontrollert 409, admin
låser bound tenantfelt og bruker protected-delete-visning. Ingen assignment-delete-omvei.
Global rollefallback/shared capabilities, overlays, image-home og PUBLIC er ikke omlagt.
Reverse av 0034 krever tom semantisk/auditstate; etter backfill bevares state og rettes
fremover. Isolerte lokale tester/restore er ikke reell data-apply eller stagingbevis.

## Operatørbasert PK-shadow – kodeleveranse 2026-10-23

En separat sammenligningstjeneste/managementkommando sammenholder legacytenant-
og assignmentbaserte Organization-/Person-PK-sett innen eksakt Musikkontoret-
domain og de sju dokumenterte tenantene. Ingen modell, migrasjon, aktiv leser,
writer eller automatisk assignment er endret. Gaten er default-off.
NULL-profiler rapporteres som eksplisitt deldekning uten catch-up; de hindrer
full dekningspåstand, men ikke lesende sammenligning av konsistent bundet scope.
Feil ikke-NULL domain eller assignments er avvik. Dette presiserer eldre
formulering om catch-up før enhver shadow; senere cutover/data-apply har egne porter.
Se [målekontrakt og mandat](../operations/DOMAIN_READ_SHADOW.md). Kode levert,
review/merge, deploy og faktisk måling rapporteres separat gjennom PR/evidens.
**Staging 2026-10-24:** PR #83 er merget/deployet etter grønn main-CI. Alle 14
kombinasjoner ga FULL_EQUAL med null NULL-/strukturavvik; operatørgaten er fortsatt
av. [Datert evidens](../status/STAGING_PHASE_6A_READ_SHADOW_2026-10-24.md).
Ingen shared reader eller full ADR-011-implementering følger av dette.

## Godkjent stedmålmodell – ikke implementert

[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md)
velger global provider-nøytral `Place` som offentlig geografisk referansedata,
med separate `PlaceProviderReference`- og `PlaceCoordinate`-livssykluser.
`OrganizationPlace` og `PersonPlace` blir typed, additive relasjoner med
legacy/proveniens og revision/review. Privacy, publication og SharingDomain-
scope ligger på canonical objekt og relasjon, ikke på Place.

Autorisert tenantbruker/importreviewer kan gjennom en kontrollert server-side
tjeneste velge eksisterende eller opprette source-backed eller brukerbekreftet
canonical Place uten obligatorisk plattform-superadmin-review. Duplicate-/
similarity-kontroll, proveniens, audit og stale-kontroll er påkrevd; globale
merge-, redirect-, deaktiverings- og registerkonflikter forblir
plattformforvaltning. OrganizationPlace peker på canonical Organization og
kopieres ikke per tenantassignment.

Ett Place kan bevare flere historiske eller foreslåtte koordinatrader når
kilde-/providerretensjonen tillater det, men har maksimalt én aktivt godkjent
kartkoordinat om gangen. Bytte er atomisk og auditert; uten entydig aktiv
koordinat projiseres ingen markør. Varige, lovlig retinerbare koordinater kan
følge standardbackupen. Tidsbegrensede rå providerkoordinater krever separat
backup-/purge-/restorekontrakt og kan aldri reaktiveres gjennom restore.

`OrganizationPlace` kan senere være eksplisitt offentlig og inngå i actor-only
kart. `PersonPlace` er strukturert data for profil, matching, filtrering og
tenantforslag, men kan ikke utløse skjulte providerkall eller inngå i koordinat-,
markør- eller kartprojection. Eksplisitt Place-oppslag bruker bare stedsverdi og
geografisk kontekst, aldri personidentitet eller annen CRM-kontekst. Versjonerte
`GeographicTenantRuleSet` bruker bare systemvaliderte administrative koder,
produserer forklarte forslag og kan aldri opprette assignment eller gi
autorisasjon.

Dagens `Organization.municipalities` og `Person.municipality` består som
implementert friteksttilstand gjennom en additiv shadow-/reviewovergang. Ingen
av målmodellene finnes i kode eller migrasjoner ennå.

## CRM-kjerne

- `Tenant`
- `Organization`
- `Person`
- `OrganizationPerson`
- `PersonContact`
- `Category`
- `Subcategory`
- `Tag`

## Tilgang

- `TenantMembership`

Roller:

- superadmin
- gruppeadmin
- redigerer
- leser

## Import

- `ImportJob`
- `ImportRow`
- `ImportDecision`
- `ImportCommitLog`

## Eksport

- `ExportJob`

## Implementert kontaktregel

`Person.email` og `Person.phone` beholdes foreløpig som interne kompatibilitetsfelt.

Synkroniseringsregelen er:

- når en person lagres med `Person.email`, skal det finnes en primær `PersonContact` med `type=EMAIL`, samme verdi, `is_primary=True` og privat standard ved ny oppretting
- når en person lagres med `Person.phone`, gjelder tilsvarende for `type=PHONE`
- når en eksisterende primær kontakt oppdateres, speiles verdien tilbake til `Person.email` eller `Person.phone`
- eksisterende `PersonContact.is_public` bevares ved vanlig oppdatering med mindre bruker eller import eksplisitt endrer publiseringsvalget
- ingen eksisterende kontakt slettes automatisk av denne synkroniseringen

`repair_person_contacts` kan kjøres som dry-run eller med `--apply` for å opprette manglende private primære kontakter fra kompatibilitetsfeltene:

- standard uten `--contact-type` er fortsatt `EMAIL`, slik at eksisterende bruk er bakoverkompatibel
- `--contact-type PHONE` skanner `Person.phone`
- `--tenant <id-eller-slug>` avgrenser kjøringen til én tenant
- nye kontakter opprettes med `is_primary=True` og `is_public=False`
- kandidater og konflikter rapporteres med interne person-/tenant-ID-er, men uten rå kontaktverdier
- verdiavvik, matchende ikke-primær kontakt og flere primærkontakter endres ikke automatisk
- kommandoen endrer ikke eksisterende kontaktposter eller publiseringsflagg

Dry-run er standard. `--apply` skal først brukes etter kontroll av en entydig dry-run og nødvendig backup i miljøet det gjelder.

## Kontaktarkitektur – aktiv legacy og inaktiv6B-target

`ADR-005` er godkjent målarkitektur. Aktiv legacy bruker fortsatt global `PersonContact.is_public`. Relasjonsspesifikk target er teknisk implementert gjennom 0049–0051 og PR #140–143, men mapping/cutover er ikke utført.

Besluttet målretning (fysisk feltdropp og full eksport gjenstår):

- `PersonContact` blir eneste autoritative kilde for personers e-post og telefon
- direkte `Person.email` og `Person.phone` fases ut
- primærkontakt er et internt valg og medfører ikke publisering
- konkrete kontaktkanaler publiseres per `OrganizationPerson` gjennom en ny relasjonsmodell
- overgangen gjennomføres additivt med backfill, review og rollback

Før cutover synkroniserer legacyruter primære kompatibilitetsfelt og PersonContact. Inaktiv targetwriter endrer aldri direktefeltene eller global is_public; etter senere cutover er gamle skriveruter kontrollert sperret.

### Fase 4D – additiv telefonidentitet

Migrasjon `0032_phone_identity_fields` etablerer nullable, additive felt for
telefonidentitet uten backfill: `Tenant.default_phone_region`,
`Organization.phone_normalized`, `Organization.phone_normalization_region`,
`PersonContact.normalized_value` og `PersonContact.normalization_region`.
Ingen felt har Norge- eller annen database-/modell-default, og `Person.phone`
forblir uten normalisert felt.

Canonical E.164 og uppercase regionkodeform håndheves med databaseconstraints,
mens modellvalidering kontrollerer regionen mot libphonenumber. Region kan ikke
lagres uten normalisert verdi. PersonContact-identiteten er unik bare innen
tenant + person + kontakttype; telefon er ikke globalt unik mellom personer
eller organisasjoner. 4D-migrasjonen utførte ingen incidental normalisering.
4G har senere satt eksplisitt `NO` på tre stagingtenants og kontrollert
backfillet canonical identitet på 2 Organization- og 56 PHONE-kontaktrader;
råverdi og publisering er uendret, og 4H-restorekopien bekrefter samme state.

## Additiv bildedomenemodell og planlagt bildearkitektur

[ADR-007](../decisions/ADR-007-IMAGE_ASSET_ARCHITECTURE.md) er godkjent som arkitekturgrunnlag. Den additive schema-grunnmuren er implementert i `crm` med vanlige heltallsnøkler:

- `ImageAsset` eies av én tenant og lagrer en provider-nøytral privat storage key, SHA-256, faktisk JPEG-/PNG-/WebP-format og MIME-type, dimensjoner, filstørrelse og valideringsversjon
- `ImageRenditionSet` eies av én tenant, beskytter referansen til ett asset og lagrer cover/contain, normalisert fokuspunkt, Foto-zoom, prosesseringsversjon og render-config-hash
- `ImageRendition` eies av én tenant, beskytter referansen til ett rendition-sett og lagrer square/landscape/share, outputformat, dimensjoner, filstørrelse, SHA-256 og provider-nøytral artifact key
- `OrganizationImageSelection` representerer én låst historisk revisjon for én organisasjon og peker enten til nøyaktig ett immutable rendition-sett eller til systemfallback
- `ImageReviewEvent` lagrer append-only snapshots av første selection-låsing, eksplisitt replacement, ordinær fjerning til systemfallback eller restore som ny revisjon, med nullable `SET_NULL`-referanser til levende domeneobjekter

Fase 3B.3-A har lagt additivt til den organization-typed public release aggregaten `OrganizationImageRelease` og `OrganizationImageReleaseRendition` uten `GenericForeignKey`. [ADR-009s 3E.1B-presisering](../decisions/ADR-009-PUBLIC_IMAGE_RUNTIME_RELEASE_DELIVERY_AND_RESTORE_SAFE_DENY_STATE.md#5-materialisering-og-release-livssyklus) tillater maksimalt én public release per selection-revisjon; senere autorisert republisering skal derfor gå via en ny selection-revisjon, UUID og nye keys uten å omskrive tidligere selections eller releases. Release-raden fryser mappingen til tenant, Organization, selection og rendition-sett med direkte, beskyttede relasjoner. Hver release-rendition fryser den konkrete rendition-relasjonen samt variant, outputformat, artifact key, artifact-checksum og public key. Senere statusendring på selection eller metadataendring på en rendition endrer derfor ikke de lagrede snapshottene som beskriver hva releasen representerte. `PROTECT` blokkerer sletting av referert historikk, men er ikke alene reassosieringsbeskyttelse; immutable modell- og managerregler blokkerer ordinær update, ForeignKey-reassosiering, bulk update, upsert/update-conflict og delete. Ny instance-save samt default-, base- og reverse-managerens vanlige create/get-or-create/bulk-create avvises også. Bare aggregate-tjenesten bruker den private, fullvaliderende insertprimitiven inne i sin atomiske transaksjon. Dette er applikasjons-/ORM-beskyttelse, ikke database-WORM.

Databasen håndhever globalt unike release-ID-er og public keys, unik variant og rendition per release, gyldige varianter/formater, key-skjema v1 og ikke-tomme snapshots. `create_organization_image_release` er den eneste støttede Django-workflowen og kontrollerer asset-selection, tenant-/Organization-scope, eksakt rendition-sett og fullstendig square/landscape/share. Den host-eide safety-ledgeren genererer UUIDv4 og canonical public keys atomisk gjennom bridge-operasjonen `reserve`; Django kan bare verifisere den returnerte identiteten mot `build_public_release_key(release.release_id, variant, output_format)` og binde det immutable databaseaggregatet til den. Fri caller-key, caller-valgt UUID, feil variant/extension og delvis aggregate er ugyldig. Cross-row equality og fullstendig aggregate håndheves som eksplisitte domenetjeneste-/modellinvarianter fordi de ikke uttrykkes forsvarlig som vanlige PostgreSQL-checkconstraints.

Parent-locking av `ImageRenditionSet` ble vurdert i 3B.3-A-rettingen, men ikke lagt til uten en konkret reproducerbar blocker. Tjenesten låser selection-raden og de tre konkrete rendition-radene den fryser; senere endring av levende parentmetadata kan ikke omskrive release-relasjonene eller snapshottene. En sterkere lås skal først innføres sammen med en konkret samtidig writer og en test som beviser nødvendig integritets- eller sikkerhetsgaranti.

Databaseconstraints håndhever positive dimensjoner og filstørrelser, fokus i intervallet 0–1, zoom i intervallet 0.1–3 etter0040 (default1.0000) og tenant-avgrenset unikhet for storage keys, rendition-sett og varianter. Checksum er bevisst ikke globalt unik. `clean()` avviser tenant-mismatch mellom asset og rendition-sett og mellom rendition-sett og rendition. Den interne fase 3C.7-tjenesten håndhever samme scope, alle metadatafeltene og komplett `square`/`landscape`/`share` før aggregate-et kan committes; vanlige direkte ORM-skriveruter til disse tre grunnmodellene er fortsatt ikke gjort immutable eller eksklusive.

For selection håndhever databasen unik revisjon per tenant/organisasjon, maksimalt én `active`-rad, positiv revisjon og eksklusivt valg mellom asset/rendition-sett og systemfallback. Asset-selection kan ha eksakt tom `alt_text`; verdien får ingen skjult fallback til aktørnavnet. En eksplisitt systemfallback-selection må fortsatt ha ikke-tom tekst gjennom et betinget databaseconstraint og fallbacktjenesten. `locked_by` og `locked_at` er obligatoriske, og bruker samt rendition-sett er beskyttet med `PROTECT`. Selection dupliserer ikke asset, fit, fokus, zoom eller prosesseringsversjon; asset og presentasjonsoppskrift nås gjennom det eksakte rendition-settet.

`clean()` avviser også tenant-mismatch mot organisasjon/rendition-sett og en ikke-tom alttekst eller kreditering som bare består av whitespace. Eksakt tom asset-alttekst er gyldig, mens fallbackkommandoene beholder kravet om meningsbærende tekst. Vanlige ForeignKeys gir fortsatt ikke en komplett cross-tenant-databasegaranti. `lock_organization_image_selection`, `remove_organization_image_to_fallback` og `restore_archived_organization_image_selection` er de godkjente skriverutene: alle er feature-gated, håndhever tenant og capability, låser `Organization` som serialiseringspunkt, kontrollerer `expected_revision`, arkiverer bare statusen på forrige aktive rad og oppretter ny aktiv selection og event i én transaksjon. Bare den spesialiserte remove-kommandoen kan utføre asset → systemfallback; den generiske lock-kommandoen avviser denne overgangen og fallback → fallback. Restore krever en eksplisitt eldre, arkivert asset-selection i samme tenant og organisasjon, revaliderer nøyaktig square/landscape/share og kopierer rendition-sett, alt-tekst og offentlig kreditering til en ny revisjon. Restore-kilden omskrives aldri.

`ImageReviewEvent` bruker snapshots som autoritativ historisk identitet, slik at constraints ikke avhenger av at nullable live-referanser fortsatt finnes. `alt_text_snapshot` kan være eksakt tomt for asset-events; organisasjonsnavn og actor username er fortsatt obligatoriske og ikke-tomme snapshots. Nye asset-locks og replacements lagrer intern, versjonert godkjenningstekst og begrenset proveniens; fallback- og restore-events lagrer ingen falsk ny rettighetsgodkjenning. `selection_removed_to_fallback` krever tidligere selection-ID og revisjon, mens `selection_restored` i tillegg krever restore-kildens selection-ID og revisjon. Migrasjon `0030` legger additivt til `formal_takedown`, lukket `takedown_reason_code` og `release_id_snapshot`; eventet peker på den nye fallbackselectionen, men bevarer forrige asset-selection/revisjon, rendition-sett, asset, originalbyte-checksum, actor og tidspunkt i snapshots. Migrasjonen er reversibel før slike events finnes; etter første formelle takedown er auditkontrakten forward-only og rollback skal være write-gate av eller en fremoverrettet retting. Databasen er audit/workflow, ikke deny-authority. Både standard- og base manager blokkerer ordinær update, delete, bulk-update og upsert på applikasjons-/ORM-nivå. Base manager tillater bare lesing, nye inserts og eksakt nullstilling av nullable live-referanser som Django trenger for `SET_NULL`; tenant-`CASCADE` er bevart. Dette er ikke kryptografisk WORM eller en absolutt databasegaranti.

Schema-migrasjon `0027` er uten datarewrite og kan reverseres så lenge ingen blank asset-alt eller blankt event-alt-snapshot er lagret. Etter første blanke rad er migrasjonen forward-only: de gamle nonempty-constraintene blokkerer reverse. Operativ rollback er da feature-off og en fremoverrettet retting; en pre-deploy-backup må tas og verifiseres før aktivering. Eksisterende verdier skal ikke omskrives, og aktørnavn skal aldri innføres som skjult alttekstfallback. En målrettet PostgreSQL-migrasjonstest verifiserer både at reverse blokkeres og at databasen forblir på `0027` med de blanke radene intakte.

Schema-migrasjon `0028` la til non-null `zoom` med semantisk default `1.0000` og historisk constraint på1–3. `0040` utvider bare constrainten til0.1–3, uten radendring; reverse stoppes etter lagret zoom<1. Render-config-hashen inkluderer zoom, slik at samme asset/fokus/zoom er idempotent mens en endret zoom oppretter et annet immutable rendition-sett og andre artifact keys. Migrasjonen kan reverseres før non-default zoom finnes. En reverse-guard blokkerer feltfjerning etter at non-default zoom er lagret, fordi feltap ellers ville gjort historiske rendition-sett tvetydige; operativ rollback er da feature-off eller fremoverrettet retting etter verifisert backup.

Kilde-URL-snapshots lagres uendret, men bare som HTTP/HTTPS uten URL-brukernavn/passord, fragment eller kjente credentials-, signatur-, token-, AWS-, Google- eller Azure SAS-parametere. `upload` og `brave_image_search` kan ha tom source-URL; andre ikke-tomme source types krever URL. Brave-unntaket er bevisst fordi standardvilkårene begrenser persistent lagring/caching av providerresultater. Valideringen gjør ingen fetch, DNS-oppslag eller annen nettverks-I/O.

De implementerte modellene bruker bare `CharField` for logiske keys og har ingen `FileField`. Fase 3C.7 legger til en intern, feature-gated upload-only tjeneste som bruker de navngitte storagealiasene, men bare når den kalles eksplisitt med feature aktivert. Source checksum beregnes fra eksakte originalbytes og artifact-checksum fra ferdig encodede bytes før write. Tjenesten krever deretter eksakt requested storage key og verifiserer de skrevne bytesene før den oppretter eller gjenbruker et komplett databaseaggregate i én transaksjon. Samme tenant, source og processing-config gjenbruker samme konsistente aggregate; delvis eller avvikende historikk feiler lukket uten implicit reparasjon.

Interne keys er tenant-scopede og deterministiske, men er ikke public release keys. `image_renditions_public` er fortsatt bare artifact-store. Fase 3E.1B kan bak egen gate materialisere bridge-reserverte `releases/<release_uuid>/<variant>.<ext>` til separat `public_image_delivery`, etter unik immutable selection-binding og før ankret activation. Fase 3E.1C-serving, 3E.2-projection og 3E.3 target-API/PUBLIC/head leser det eksisterende aggregatet uten schemaendring og har separate default-off kodegater. Alle er aktivert bare i ignorert stagingkonfigurasjon; legacybildefeltene består for rollback/historikk, men styrer ikke den aktive 3E.3-reisen.

Fase 3D.1 og 3D.2 oppretter ingen `ImageCandidate`-tabell. Offisielle, Brave- og direkte URL-kandidater bæres av en kortlivet signert `candidate_ref` som binder tenant, Organization, bruker, normalisert URL, kilde/proveniens, kjente dimensjoner og discoverytid. Brave-refen kan i tillegg bære eksakt query, querykilder og bare det normaliserte nødvendige delsettet av resultattittel, publisher, thumbnail og kildeside transient; full providerrespons lagres aldri. Etter processing binder en separat signert `approval_ref` proveniensen til asset-checksum, eksakt rendition-sett, Foto/Logo-modus og tekniske warnings. For Brave beholdes query og normaliserte kandidatfelt bare i de signerte referansene; permanent event beholder source type/provider, men tom source- og side-URL. Appen oppretter ingen søkehistorikk. Braves egne standard query-logger kan likevel beholdes i opptil 90 dager; Zero Data Retention er en separat Enterprise-/avtalekontrakt og er ikke egenskapen til vår signed-ref. Upload går direkte til processing og får signert approvalref uten persistent kandidatrad. Først ved eksplisitt approval kopieres tillatt proveniens til eksisterende `ImageReviewEvent` og eksisterende `OrganizationImageSelection` opprettes eller erstattes. Uvalgte kandidater og ephemeral kandidatpreviews etterlater ingen databasemodell eller eget storageobjekt.

Fase 3F-migrasjon `0031` er additiv og oppretter `ImportImageDecision` som en direkte én-til-én-kontrakt mot `ImportRow`; eksisterende jobber, rader og generiske `ImportDecision`-rader backfilles eller omskrives ikke. Modellen har eksakt de tre typene `KEEP_LOCKED_IMAGE`, `SET_APPROVED_IMAGE` og `USE_APPROVED_FALLBACK`, besluttende bruker, valgfri target-Organization, forventet selection/revisjon, valgfritt tenant-eid asset/rendition-sett og immutable approval-, proveniens-, checksum-, versjons- og canonical proposed-actor-snapshots. Databaseconstraints håndhever selection/revision-par og typed asset-/approvalformen; cross-tenant-, aggregate- og stale-state-invariantene håndheves i domenetjenesten. `ImageReviewEvent.import_image_decision` er nullable `OneToOneField(..., on_delete=PROTECT)`, slik at samme beslutning ikke kan anvendes to ganger og auditbindingen ikke kan slettes gjennom beslutningen. Det finnes ingen offentlig eller Editor-API for å opprette beslutningen i 3F; senere Import 2.0-UX skal bruke den godkjente tjenesten.

## Public runtime safety-state – fase 3E.1A–3E.4 ACTIVE/verifisert i staging

[ADR-009](../decisions/ADR-009-PUBLIC_IMAGE_RUNTIME_RELEASE_DELIVERY_AND_RESTORE_SAFE_DENY_STATE.md) skiller public runtimeens sikkerhetstilstand fra PostgreSQL-aggregatet. `image_safety` kan lese den bevarte schema-v1-historikken og har oppgradert aktiv stagingledger transaksjonelt til schema v2 uten å omskrive v1-events, sekvenser, hashes, receipts, ledger-ID eller cursor. V2 bruker en separat append-only eventtabell etter den fryste v1-grensen og rebuildbare read-models for tenant/checksum-deny og tenant/Organization-legacyguard. Før første v2-event var ankerbundle byteidentisk v1; første v2-event ga et versjonert v2-bundle. Staging er nå schema v2 og `READY` på cursor `13`. Controlled serving, projection, target-API og PUBLIC/head leser state gjennom `authorize`; approval/restore/release bruker `check_checksum`, og legacyresolverne bruker `legacy_guard` fail-closed når materialiseringsruntimeen er aktiv.

Ledgerskjemaet skal minst støtte idempotente event-ID-er og:

- `release_reserved`
- `release_activated`
- `release_retired`
- `release_denied`
- senere `tenant_runtime_enrolled` bare dersom tenantvis aktivering blir en faktisk sikkerhetsgrense
- tenant-scopet checksum-deny med `ImageAsset.checksum_sha256` som originalbyte-identitet; samme checksum i annen tenant er separat

Samme SQLite holder avledet `release_state`, permanent keyindeks og read-cursor som bygges deterministisk på nytt fra eventene. `retired` og `denied` er terminalt for release-ID-en; republisering bruker ny UUID/key. Reservationen binder tenant-/Organization-/selection-/revisjon-/rendition-sett-ID-er og de tre artifact key/checksum-snapshottene, mens ledgeren genererer UUID og public keys og Django verifiserer dem mot den samme rene key-builderen. Databaseaggregatet fryser fortsatt historisk mapping, men bestemmer ikke alene om releasen er aktiv eller leverbar. `create_organization_image_release()` utfører den feature-gatede reserve → DB-bind → materialiser → read-back → activate-flyten. Serving og projection kombinerer deretter DB-snapshottene med ledgerens read-only sikkerhetsbeslutning. API-schema og PUBLIC-cutover er separate default-off kodegater og begge er aktivert i ignorert stagingkonfigurasjon etter 3E.3-gaten.

Runtimeflyten blir konseptuelt:

```text
immutable ImageRendition artifacts
    → permanent release_reserved i ledger/off-server anker
    → OrganizationImageRelease-aggregate bundet til reservasjonen
    → create-only/no-clobber kopi til separat public-delivery-root
    → checksum-/dimensjons-/formatverifikasjon
    → release_activated
    → PublicImageProjection og kontrollert serving
```

`image_renditions_public` forblir intern artifact-storage. Feature-gatede `releases/<release_uuid>/<variant>.<ext>` materialiseres create-only til eget `/srv/kreative-norge/media/public-delivery/` med separat cleanup-/purgeeierskap. 3E.1B innfører ingen automatisk releasefilsletting, og delivery-rooten inngår ikke i dagens generiske orphan-cleanup. Idempotency håndheves av deterministisk ledger-event, unik selection-binding, immutable revision-snapshot og eksakt aggregatekontroll; lifecycle-status lagres fortsatt ikke i PostgreSQL.

Konseptuell målmodell:

```text
ImageCandidate
    → tenant-eid ImageAsset
    → typed OrganizationImageSelection
    → ImageRendition
    → én felles public image projection

OrganizationImageSelection
    → append-only ImageReviewEvent for locking/replacement/removal-to-fallback/restore

OrganizationImageSelection
    → OrganizationImageRelease med UUIDv4
    → OrganizationImageReleaseRendition per square/landscape/share
    → canonical relative key releases/<release_uuid>/<variant>.<ext>
```

Første låsing, replacement, ordinær fjerning til fallback, ordinær restore og formell takedown har append-only bildehistorikk. Discovery og søk har ikke egne persistente kandidat-events; retentionevents kommer i en separat leveranse. Assetet eies av tenant og kan finnes før en aktør. Den typed selection-modellen og release aggregate gjelder bare `Organization`, uten `GenericForeignKey`. Selection-revisjon er ikke release identity. Replacement, restore og senere autorisert republisering bruker ny release-UUID og nye keys; etter checksum-deny krever republisering også en annen originalchecksum. Safety-ledgeren er eneste lifecycle-/deny-authority, mens PostgreSQL beholder immutable releasehistorikk og takedownaudit. 3E.1A–3E.4 er aktive/verifiserte i staging; 3E.4-writegaten er fortsatt `False` som kode-/eksempelstandard og `True` bare i ignorert stagingkonfigurasjon.


## Leveranse D2 – inaktiv assignment- og image-home-metadata 2026-11-29

Additiv0046 oppretter tre tomme tabeller: OrganizationImageHome med én unik
Organization/assignment og positiv revisjon; ImageHomeAudit med historiske
identiteter/UUID/revisjon; CanonicalAssignmentAudit for typed ny Organization
og add-to-own-tenant. Ingen eksisterende profiler, assignments eller imageobjekter
endres, ingen seed/backfill. Historikk er immutable også i PostgreSQL.

Hjemmet krever samme Organization og SharingDomain. Initial legacyhome kan bare
etableres av kontrollert operatør med særskilt referanse/kodebaseline, eksplisitt
editor-medlemskap, gjeldende aksept, egen legacyassignment og fersk profil-stamp.
Ingen slik reell operasjon er autorisert eller utført i D2. Ny upublisert
Organization opprettes atomisk med smale navn/beskrivelse/offisiell-e-post-felt,
eksakte assignments og home. Singleassignment gir automatisk eget home; flere
krever eksplisitt valg, ekstra plattformoperatørstatus OG eksplisitt editor-
medlemskap/gjeldende aksept i samtlige valgte tenants. Superuser alene gir ingen
rett. Senere add-to-own-tenant endrer aldri home. Ingen Person-nyopprettelse,
automatisk matching/merge eller kontakt-/stedsomlegging.

Transfer følger eierbeslutningen: alle aktive eksplisitte redaktørroller kan
bruke separat TRANSFER_IMAGE_HOME fra eget gyldige assignment i samme domain.
Mottakeren må være et eksisterende gyldig assignment til samme Organization.
Det kreves ikke superadmin eller medlemskap i mottakende tenant. Bare framtidig
image-write-ansvar flyttes. Ingen Org.tenant, core-stamp, assets, originals,
renditions, selections, review events, releases, keys eller ledger omskrives.
SQL krever current authorization og atomisk matching audit/home-revisjon.
Stale/ABA og tapt commit-svar håndteres med expected revision og UUID-read-back,
aldri blind retry. Fjerning/deaktivering av assignments er fortsatt sperret.

Inaktive actorbundne private API-ruter har no-store og bruker eksisterende
managed gates og authority. Matching gir bare canonical ID/navn/org.nr./stamp
innen eksakt domain, ikke private data eller assignmentinventar. Minimal Editor-
kontroll viser home og eksplisitt bekreftet transfer til eksisterende kontor;
profilutkast/pending writes blokkerer parallell transfer. Det er ingen
forvaltningsplattform eller ny funksjonsgate.

D2 etablerer metadata og støttede operasjoner, ikke private image-lagringsruter.
Den videre image-home-bridgen skal gjenbruke eksisterende bilde-/PUBLIC-projeksjon
og bevare historisk tenant-scope. Samlet notat/home/assignment-cutoververn og
reelle eksterne avtale-/medlemskaps-/restoreporter må fortsatt være oppfylt før
aktivering. Ingen gater, reelle homes/assignments eller transfers er aktivert.

## Leveranse D3 – inaktiv privat image-home-bro 2026-11-29

0047 legger til en tom `ManagedImageWriteAudit`, nullable `creation_operation_id`
på rendition sets/selections, nullable `creation_transaction_id` på rendition
sets og én aktiv selection per canonical Organization.
Eksisterende felt, tenantidentiteter og bildehistorikk omskrives ikke. Nye
proveniensfelt er NULL for gamle rader. Renditions kan bare legges til når
settet ble opprettet i samme toptransaksjon; en gammel prosesserings-UUID kan
ikke utvide et eksisterende sett. Constraints, immutable/deferred SQL-vern
og operasjons-UUID binder selection/review/release til samme autoriserte audit
og transaksjon, også gjennom interne savepoints. GUC binder proveniens; den gir
ingen rettighet. Eksakt aktiv bruker, assignment, medlemskap, avtale, capability
og home kontrolleres på nytt under domain-/profil-/home-lås i READ COMMITTED.

Den private HTTP-broen gjenbruker eksisterende kandidater, transient Brave,
opplasting, behandling, godkjenning, release, fallback og image projection.
Den krever full managed profilautoritet og eksisterende fem write-gater; ingen
ny runtime-gate eller parallell resolver. Bare current home får private
kandidater, originals/preview og nye bildevalg. Andre assignments får den samme
PUBLIC-projeksjonen, aldri gamle private URL-er eller provenance. Historiske
bilder valideres gjennom én SQL-predikat for legacytenant eller auditert home
ved opprettelsestid; ingen historisk reassosiering. Listeprojeksjon bruker
batchede prefetch-/safetyoppslag. Managed Brave utelater personer og private tags/
notater; eierbegrensning og provideravtale består.

Editor gjenbruker samme kompakte bildepanel og én bekreftelse. For publisert
aktør følger samme godkjente bilde PUBLIC; upublisert bilde forblir privat til
aktøren publiseres. Ingen separat publish/restore-HTTP-handling åpnes. Profildata,
tags og home kan ikke lagres parallelt med pågående bildekommando i formen.
Muterende beslutninger har klientvalgt UUID; tapt svar leses med eksakt,
actorbundet read-back uten blind retry. Kvittering inneholder bare egne IDs/
revisjon og commitstatus, ingen private bildeverdier fra andre tenants.

Formell safety-fjerning beholder historisk tenantmyndighet: eksplisitt aktiv
SUPERADMIN/GRUPPEADMIN i selectionens egen tenant, assignment og gjeldende
avtaleaksept. Home-transfer gir ikke mottaker rett til en annen tenants
checksum-deny/originalsletting. Avgiverens autoriserte administrator kan fortsatt
fjerne sitt aktive historiske bilde etter transfer. Framtidige bildevalg og
slik historisk safety-handling auditeres hver for seg. PUBLIC/ledger er fortsatt
autoritativ for serving og permanent deny; ingen gjenoppliving ved kode-rollback.

Skjema-rollback er ikke operativ strategi: behold additiv 0047 og gamle data ved
API-rollback. Før eventuell apply kreves fersk baseline, null aktive canonical
selectionkollisjoner, pre/post-backup, fullverify og isolert PG16-restore.
Sammenlign gamle felt uten de tre nye metadatafeltene, kontroller disse separat
som NULL, og verifiser partial unique-index i `pg_index`. Ingen reelle bildevalg,
homes, overføringer eller providerkall inngår i stagingverifikasjonen.

## D3 – teknisk stagingverifisert privat bildebro 2026-11-29

[PR #136](https://github.com/fredrik-stack/kreative-norge-crm/pull/136) er ordinært
merget til `0eb7675f9fbfb90396f081f1904a69d0b1865233`, med tom tre-diff mot separat
reviewet head `ef3aa91203e4a8a1221fa4279a9e9668c062e392` fra base
`28a22defc35318c029479cc98fc9993a6900b4e5`.
[PR-CI46213412371](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46213412371)
og [main-CI46214051234](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46214051234)
er SUCCESS6/6. Siste PR-CI har893 backendtester OK, ett opt-in-browser-skip.
Lokalt72 relevante regresjoner, siste11 managed-sikkerhets-/commit-/safetytester,
frontend91/TypeScript/build,23 faktiske Chromium desktop/mobil-reiser og siste6
med pending/UUID-read-back er grønne. To konkrete SQL-reviewfunn ble rettet og
re-reviewet: gammel processing-UUID kan ikke utvide et eksisterende/incomplete
rendition-sett, og en release-mapping kan ikke flyttes ut av managed historikk.

API/frontend er kilde-/bundleverifisert fra samme merge. API-image
`sha256:7f300e5fc928070402cca82d8e4aa6fbe214e44a3ccfd362f5d95a43edd02851`, web-image
`sha256:87d99b5e3d86ad0c03527e35ae6e373585c4e26e0e10b2ff9f24dc8709317ff7`. Samme DB-container, miljø/mounts, dependencies,
Docker/Compose, media/static, Caddy og driftsfiler består. Direkte Gunicorn;
ingen automatisk migrate/collectstatic/installasjon eller dependencyoppgradering.
Gamle frontendassets beholdes med ny bundle.

Kun `0047_managed_image_home_bridge` er anvendt én gang med eksplisitt
MigrationExecutor, READ COMMITTED/2s lock_timeout/30s statement_timeout.
68→69 tabeller; ManagedImageWriteAudit er tom. Sju nye funksjonskropper,
elleve triggere,21 constraints inklusive eksisterende tabeller og valid/ready
partial unique-index for én aktiv canonical selection er kildebundet kontrollert.
Tre nye nullable metadatafelt på gamle rendition sets/selections er alle NULL.
Fingerprints av disse to tabellene sammenligner samtlige gamle felt separat fra
ny metadata. Alle68 gamle tabellers rader, relasjoner, tidsstempler, canonical
stamps og migrasjonshistorikk består; bare én migrasjonsrad er ny. Andre målte
kolonner/constraints/indekser/triggere/CRM-funksjoner er uendret. Ingen historisk
reassosiering, aktive bildevalg eller sikkerhetsendring.

Preflight brukte gammel0046-kode til funksjonelle lesinger; target gjorde bare
READ ONLY-migrasjonsplan før schema47. Etter apply ble target funksjonelt
verifisert før promotering. Dette unngår nye kolonner/funksjoner mot gammelt
schema. Reviewet operatørmanifest:
`2472c82f75c4f2de91da10f277b9a183535edc5461ddb68f36ed118b57a98d43`.
HTTPS-hjelperens lokale sti og skillet mellom aktiv bundle og historisk beholdte
assets ble rettet/re-reviewet før utføring. Ingen avbrutt migrering eller rollback
var nødvendig i D3-vinduet;0047 ble aldri reversert eller gjentatt.

Pre-arkiv `kreative-norge-staging-20261129T021645Z` og post-arkiv
`kreative-norge-staging-20261129T021803Z` har arkiv-ID-/dumpchecksum-bundet
fullverify og isolert PostgreSQL16-restore, med ekstra schema-/funksjons-/
privat-/taggkontroller. Egne restorevolumer er fjernet. Ingen live restore,
prune, compact eller historisk datarydding. Uavhengig ny read-back bekrefter
runtime, tom restplan, tre aktive/enablede timere og inaktive backup-/verify-
services. Det avgrensede vinduet er avsluttet med normal drift; eierens pause
under samlet A–D-mandat består til endelig sluttvarsel.

Sju gater er effektivt og varigFalse. Nye ruter gir404 uten writes; auditmodellen
er ikke registrert i Admin. Ingen authority, homes, transfers, assignments,
medlemskap, avtaler, aksepter, fullmakter, private overlays eller notatkopibatcher
er opprettet.128 aktører/157 personer,62 Tags,8 InternalTags/104 aktør-/131
personkoblinger og A-kopi58/77/26/62/1 består.122 publiserte Editor-previews matcher
PUBLIC (28 asset/94 fallback). Private bytepreview/foreign-tenant-avvisning,
API/session/Admin og skrivebeskyttet membership-Admin for superuser består.
Brave er fortsatt eierbegrenset;0 faktiske providerkall. Hele ledgerbytes og
READY75, releases/keys/deny, media og historiske bildeverdier er bevart.

[Sanitert maskinlesbart bevis](../status/evidence/phase6a-image-bridge-0047-2026-11-29/checks.json).
Beviset publiserer aggregater/porter, ikke private notater, bilder, URL-er,
profiler eller individuelle hashes. Schema-målingen dekker ikke alle sequences,
owners, grants eller views; restore bruker etablert kontrakt og ekstra checks,
ikke full fingerprint av hver gjenopprettet rad. Dette er teknisk inaktiv bro,
ikke shared-aktivering. Samlet D4-cutoververn og reelle eksterne porter gjenstår.
Dokumentasjonsmerge utløser ingen deploy.

## D4 – samlet engangs-cutoverkontroll 2026-11-29

0048 legger bare til `crm_profile_cutover_ready(domain)` og erstatter body i
eksisterende `crm_authority_insert_guard` med taggkontroll **og** profilkontroll
etter samme RC/epoch-lås. Ingen modell, raddata, ny runtime-gate eller reader
endres. SQL-readiness er read-only og krever eksakte egne assignments, initial
auditert legacyhome, tapsfrie egne ikke-NULL-overlays med varig kopibatchproveniens,
fravær av NULL-/foreign-/endrede overlays og riktig private-tag-scope.
Authority-insert er fortsatt en eksplisitt operatørhandling; ingen HTTP/Admin/
startup-kall er lagt til. Reverse krever READ COMMITTED, korte timeouts og
ACCESS EXCLUSIVE-lås på authorityregisteret før fersk kontroll; etter autoritet
avvises reverse også ved samtidighet.

Den faktiske note-copy-kontrakten gjenbrukes i syntetiske testfixtures, før
senere ekstra assignments. Testhjelperen er ingen runtime-/operatorimplementasjon.
[Operativ rekkefølge, rollback og eksterne porter](../operations/TENANT_NOTE_OVERLAYS.md#d4--samlet-initial-autoritetsovergang-fortsatt-inaktiv-2026-11-29).

## D4 – teknisk stagingverifisert og samlet 6A-leveranse 2026-11-29

[PR #137](https://github.com/fredrik-stack/kreative-norge-crm/pull/137) er ordinært
merget til `d010cc6549593ef0e2b2f5b9a12769e536c930e4`. Faktisk base er
`d208a2239935d8eee3ad8c57a7d8369edfed8658`, siste separat reviewede head er
`e6f13843eedb52fcb97f3cb877bc7b4e266d2ab3`; merge har identisk tre.
[PR-CI 46215593871](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46215593871)
og [main-CI 46216326483](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46216326483)
er SUCCESS, 6/6. Siste PR-CI: 907 backendtester OK, ett forventet opt-in-skip.
14 målrettede lokale PG16-tester dekker tapsfri tekst/NULL, manglende/foreign
assignment/overlay/home, private tags, commitproveniens, queued legacy-write,
tombstone/flagrollback og reverse ved stale RR/samtidig authority-commit.
Eksisterende regresjoner og faktisk canonical PUBLIC Chromium desktop/mobil
består. Kode-/test-/dokumentasjonsreview og relevante re-reviews er uten blokkere.

API-image `sha256:b1140d5d63383f4413e197701f59c35a4a4f039aeda442ca23c5c1648225fe68` er kildeverifisert fra samme merge.
Frontend er fortsatt PR #136 / `0eb7675f9fbfb90396f081f1904a69d0b1865233`, samme
container-ID, StartedAt, image, bundle og historiske assets. Bare nødvendig
Nginx-konfigurasjonsreload følger API-promoteringen. Samme DB-container, miljø,
dependencies, Docker/Compose, Caddy, media/static og driftsfiler består.
Direkte Gunicorn, ingen automatisk migrate/collectstatic/seed/installasjon.

Kun `0048_managed_cutover_readiness` er anvendt én gang med eksplisitt
MigrationExecutor, READ COMMITTED, 2s lock_timeout og 30s statement_timeout.
Ingen nye tabeller/kolonner/constraints/indekser/triggere. Én ny funksjon og
ny body i eksisterende authority insert-guard er kildebundet kontrollert.
Alle 69 tidligere tabellers rader, private verdier, relasjoner, tidsstempler,
canonical stamps, migrasjonshistorikk og øvrig målt schema er bevart; bare én
migrasjonsrad er ny. 0047s nullable metadata er fortsatt NULL på alle gamle
bilder, og ny bildeaudit/home-/assignmenthistorikk er tom. Ingen data-apply.

Initial readiness er eksplisitt lest som False i READ ONLY-transaksjonen, uten
kandidatmanifest eller nytt notatinventar. Authority, reelle memberships,
avtaler/aksepter/fullmakter, canonical-/tagg-/notat-/imageaudits, commitbevis,
private overlays og notatkopibatcher er fortsatt 0. Alle sju gater er effektivt
og varig False. Ingen senere aktivering eller reell tilgang utledes av teknisk
schema-/kodeverifisering.

Første schema-vindu anvendte 0048 én gang, men etterkontrollen avbrøt
API-promoteringen fordi kort container-ID ble sammenlignet med full ID.
Automatisk kode-only rollback beholdt 0048. Uavhengig read-back bekreftet
normal gammel API, faktisk identisk frontend/StartedAt/bundle, alle gamle data
og ledger bevart og normale timere. Ingen schema-reverse eller datareparasjon.
Første pre-arkiv `kreative-norge-staging-20261129T024750Z` er
fullverify-/isolertrestore-verifisert før schemaendringen.

ID-kontrollen ble rettet til full inspect-ID og separat re-reviewet. Endelig
vindu var kode-only med allerede anvendt 0048 og tom plan: ny 69-tabellbaseline,
alle rader inklusive migrasjonshistorikk og hele målte schema uendret, ingen
migrasjonskjøring eller gjentakelse. Samme kildeverifiserte image ble gjenbrukt.
Reviewet operatørmanifest for den endelige kode-only-etappen er
`338ecbe1b119833c8382b8e28c380dcb5104ac66476258b9b0e52d43ded22eca`.
Fersk baseline og pre-arkiv `kreative-norge-staging-20261129T025432Z` /
post-arkiv `kreative-norge-staging-20261129T025549Z` har arkiv-ID-/
dumpchecksum-bundet fullverify og isolert PostgreSQL16-restore. Egne
restorevolumer er fjernet. Ingen live restore, prune, compact, schema-reverse
eller historisk cleanup. Uavhengig HTTPS/runtime/read-back bekrefter normal
drift, tre aktive/enablede timere og inaktive backup-/verify-services.

128 aktører, 157 personer, 62 legacy Tags, 8 InternalTags med 104 aktør- og
131 personkoblinger, notater/kontaktrelasjoner og alle bildeidentiteter består.
Taggkopien 58/77/26/62/1 er bevart. 122 publiserte Editor-previews matcher PUBLIC
(28 asset/94 fallback); canonical-ID/alias/HTML og seks representative
bildevarianter er uendret. Legacy Editor/API/session/Admin, membership-Admin
skrivebeskyttet også for superuser, Brave kun for eier og 0 providerkall består.
Hele ledgerbytes, READY75, releases/keys/deny og media/static er bevart.

[Sanitert maskinevidens](../status/evidence/phase6a-cutover-0048-2026-11-29/checks.json).
Beviset publiserer aggregater/porter, ikke private verdier, URL-er, individuelle
fingeravtrykk eller manifestdetaljer. Målt schema dekker kolonner/constraints/
indekser/triggere/CRM-funksjoner, ikke alle sequences/owners/grants/views.
Restore følger etablert kontrakt og ekstra checks, ikke full rowfingerprint
av hver gjenopprettet rad. Dokumentasjonsmerge utløser ingen deploy.

### Samlet sluttstatus og neste avgrensning

A er faktisk eiergodkjent datakopi. B/C/D1–D4 er teknisk implementert og
stagingverifisert, med inaktiv typed-tag-/profil-/PUBLIC-/privatnotat-/image-home-
grunnmur. Nye corefelter er bevisst avgrenset; øvrige eksisterende profilverdier
bevares og redigeres fortsatt gjennom den autoritative legacyreisen. Ingen
ny kontakt-/relasjons-/steds-/importetappe er startet.

Før reell overgang gjenstår godkjent juridisk avtale, særskilt sporbar utpeking
av forvaltere og faktiske eksplisitte memberships/aksepter, verifiserte entydige
legacyhomes og separat fersk eiergodkjent notatmapping/plan/apply/read-back.
Nyere private slettinger må ha restore-sikkert avstemmingsgrunnlag før privat
lagring åpnes. Fersk tagg-/profilkonsistens, drenerte legacywrites og samlet
autoritetsovergang kreves; historiske planer/shadows er ikke senere applygrunnlag.
Eksisterende notekopi og image-home-tjenester gjenbrukes, uten blind retry eller
overskriving. Ingen av disse reelle operasjonene inngår i denne leveransen.

Teknisk 6A-grunnmur gir grunnlag for en separat, avgrenset 6B-implementering
etter ADR-011. Det er ikke full 6A-aktivering eller flerbrukerdeling. Eksisterende
Editor kan brukes til levende redaksjonelt vedlikehold etter sluttvarselet;
senere dataoperasjoner må baseres på fersk tilstand og varslet kort skrivepause.

## Bevarte historiske stagingavvik funnet i 6B-preflight

READ ONLY-preflight2026-11-29 fant tre eldre Organization-URL-felt med lengde500
(`auto_thumbnail_url`, `og_image_url`, `thumbnail_image_url`) mot200 i en fresh
migrasjonsdatabase, samt to ekstra InternalTag-indekser på tenant/name og
tenant/slug. Funksjoner, triggere og constraints stemte.6B endrer ingen av disse
fem definisjonene; den eksakte gamle katalogtilstanden inngår eksplisitt i før-
/etter-/restorekontrakten. Dette er bevaring, ikke schemareparasjon eller ny gate.

## Arkivhistorikk, 0065

`OrganizationArchiveEvent` registrerer aktør, musikkontor, utførende
bruker, unik operasjons-ID, tidspunkt, grunnlagsfingeravtrykk, arkivstatus
og eventuell avpublisering. Siste hendelse per aktør og kontor avgjør
arbeidslistens status. Ingen hendelse betyr ordinær aktør.
Databasen verner hendelsene mot endring og sletting. Hendelser kan bare
føres for aktørens opprinnelige eller eksplisitt tilknyttede kontor.
Eksisterende tilknytninger, personer og bildeansvar er uendret.
Migrasjonen oppretter tom tabell, indeks og vern, uten dataflytting.
Etter første hendelse kreves retting fremover. Ved tom tabell kan 0065
reverseres til 0064. Før staging kreves kontrollert sikkerhetskopi,
gjenopprettingsprøve og uendret grunnlag etter migrasjon.

## 0066 og manuell fornying

ImportImageRenewal registrerer en autorisert fornying med unik operasjon
per analyse og et avgrenset forsøksnummer per kandidat. Resultatdata
forblir i den private, kortlivede cachen. Se
[fornying av forslag](../operations/IMAGE_DISCOVERY.md#utløpte-forslag-i-åpen-importjobb).
