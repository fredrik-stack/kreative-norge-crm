# Tenantprivate notater – inaktiv lagringsgrunnmur

## Leveranse D1 – teknisk stagingverifisert, fortsatt inaktiv 2026-11-29

[PR #132](https://github.com/fredrik-stack/kreative-norge-crm/pull/132) er ordinært
merget til `bca898e04529cfdb1701928ca7a9ac416071a76f`. Separat review/re-review
på base `dd38487f54bc611ac853b5812efd8dbfc128d1d8` → endelig head
`bc90b7301a7fecf6efe49276847e4d36accc1e4d` har ingen blokkere.
[PR-CI46205590481](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46205590481)
og [main-CI46206171946](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46206171946)
er SUCCESS6/6. Siste PR-head kjørte869 backendtester, ett opt-in-browser-skip.
Lokalt består91 frontendtester, TypeScript/bygg,22 faktiske Chromium desktop-/
mobilregresjoner og målrettet PostgreSQL scope-/legacy-/concurrency-/COMMIT-testing.
Eldre fullregresjon861 er ikke framstilt som siste-head-bevis.

API og frontend er kilde-/bundleverifisert fra samme merge. API-image er
`sha256:5c4f03691df1198ecdf69c2755f8841fec15b93693ecf1edaeddaa67f38182d4`,
web-image `sha256:ae0d7b2263f20b1a6ee0d0ec9d5b5baa1b6e44989292c61d3095cfbff63acfb2`.
Byggene arver eksisterende images med samme dependencies, miljø/mounts og direkte
Gunicorn; ingen dependencyinstallasjon, automatisk migrate eller collectstatic.
DB-container, Docker/Compose, driftskonfigurasjon, media/static og Caddy består.
Gamle frontendassets beholdes sammen med den nye kildebundne JS/CSS-bundlen.

Kun `0045_managed_profile_writes` ble anvendt én gang med eksplisitt
MigrationExecutor, READ COMMITTED,2s lock_timeout og30s statement_timeout.
63→65 tabeller: de to nye PrivateNoteAudit/ManagedProfileCommit er tomme.
Ni kildebundne funksjonskropper og17 nye triggere er verifisert. Kolonner og
constraints på CanonicalWriteAudit og begge notatoverlays er kontrollert mot
eksakte før-/etterkataloger; de fire nye constraint-trigger-radene kontrolleres
separat. Restplanen er tom. Alle gamle CRM-rader, relasjoner, timestamps, UUID-
stamps og tidligere migrasjonsrader er bevart. Bare én migrasjonsrad er ny.

Første schema-vindu stoppet etter commit fordi operatørens normalisering ikke
tok høyde for at organization_canonical_managed/person_canonical_managed også
registreres som constraints. Skrivebeskyttet diagnose fant bare disse to
kildebundne katalogradene, ingen endrede gamle raddata. Gammel API/web ble
normalisert med0045 beholdt; ingen schema-reverse eller migrasjonsreplay.
Rettet kontroll fikk separat review på manifest
`98354591d7c6359d8d27ad21e196de835e1582268283eb6e42b819a3d787b4b1`.
Endelig kode-only-vindu brukte fersk65-tabellbaseline og nye pre/post-porter.

Pre-arkiv `kreative-norge-staging-20261129T003802Z` og post-arkiv
`kreative-norge-staging-20261129T003924Z` har arkiv-ID-/dumpchecksum-bundet
fullverify og isolert PostgreSQL16-restore. Restore kontrollerer også0045-
funksjoner/triggere og tom ny historikk. Egne restorevolumer er fjernet;
ingen live restore, prune, compact eller historisk datarydding.
Uavhengig slutt-readback bekrefter normal API/web, tom restplan og tre aktive/
enablede timere; backup-/verify-services er inaktive.

Alle sju gater er effektivt og varigFalse. Authority, canonical/tagg-/privatnotat-
audit og commitbevis, medlemskap, avtaler/aksepter/tilbakekallinger, fullmakter,
notatoverlays og notatkopibatcher er0. Ingen reell notatkopi/-plan, rettighet,
profiltestwrite, ny publisering eller aktivering. Eksisterende legacyreiser
forblir autoritative; det managed D1-grunnlaget er testet med syntetiske data.

128 aktører/157 personer,62 Tags,8 InternalTags/104 aktør-/131 personkoblinger
og A-kopi58/77/26/62/1 er bevart. Autentisert API/session/Admin og eksisterende
private notater/tags leses uendret; membership-Admin er fortsatt skrivebeskyttet
også for superuser.122 publiserte Editor-previews matcher PUBLIC (28 asset/
94 fallback), feil-tenant/privat preview og Brave-eiergrense består,0 providerkall.
HTTPS bevarer relevante PUBLIC-payloads, canonical-ID/alias/HTML/301 og seks
bildevarianter; ny JS/CSS-bundle og MIME er verifisert. Hele media-/ledgerbytes
og denyhistorikk er uendret, safety READY75→75.

D1-vinduet er avsluttet med normal drift. Eiers ingen-redigering-avtale for hele
samlet A–D-økt består mens D fortsetter. D2s home-/assignment-metadata og
operasjoner er nå stagingverifisert inaktivt. Privat image-bridge og samlet
aktiveringsport gjenstår; ingen full6A-aktivering eller flerbrukerdeling påstås.
Dokumentasjonsmerge deployes ikke.

[Sanitert maskinevidens](../status/evidence/phase6a-managed-profiles-0045-2026-11-29/checks.json).
Live schemabevis dekker kolonner, constraints, triggere og crm-funksjonskropper,
ikke alle indekser/sekvenser/eiere/grants/views. Restore følger etablert prosedyre
med ekstra schema-/tagg-/privatnotattellinger, ikke alle restaurerte radfingeravtrykk.


## Leveranse D1 – inaktiv samlet profil-/notatwriter 2026-11-29

**Implementert og nå teknisk stagingverifisert som dokumentert ovenfor; fortsatt inaktiv.**
Eksisterende legacy Editor/API/Admin/import/PUBLIC er autoritative uten
SharingDomainAuthority. Ingen reell notatkopi, medlemskap, aksept eller markør
opprettes. D1 er én avgrenset del av samlet D. D2s home-/assignment-metadata
og operasjoner er levert; privat image-bridge og samlet overgangsport følger
videre i D. Ingen 6B-kontakt-/relasjons- eller 6C-stedsomlegging.

### Felt og atomisk lagring

`managed_profiles` gjenbruker eksisterende canonical patch/revision og typed-tag-
writer i én READ COMMITTED-transaksjon, med etablert låserekkefølge og2s/30s-
timeouts. Org-kontrakten er navn, beskrivelse, offisiell e-post og is_published;
Person-kontrakten er full_name. Ingen generell modellskrivemotor. Telefon/URL-er,
klassifisering, kontakter/relasjoner/sted og øvrige eksisterende verdier er bevart,
men har ingen ny managed writer i D1. Globale kategori-/underkategoriwrites krever READ COMMITTED, delt domaintabell-
lås (også mot nye domains) og domainradlås; gamle
RR-snapshots kan ikke passere authority. Canonical audit bruker samme epochfence.
Gamle tilknyttede writes sperres etter
markør, også M2M/directSQL; de må senere ha egne typed operasjoner før åpning.

Core, egne eksakte notater og shared/interne tags kan lagres samlet, eller som
utelatte patches. Aktiv bruker, eksplisitt medlemskap/rolle, samme domain,
gjeldende aksept, handlingsspesifikk capability og eget eksakte assignment
kontrolleres på nytt under samme låser. Ingen Django-gruppe-/staff-/superuser-
bypass. Utgått/tilbakekalt aksept eller auditfeil ruller hele saven tilbake.

Publisering krever separat PUBLISH; endringer i allerede publisert core krever
EDIT_PUBLISHED_CORE, også ved samtidig avpublisering. Publisering eller endring
av publisert core/shared tags krever eksplisitt bekreftelse av den globale PUBLIC-
effekten. Interne tags og private notater publiseres ikke. Offisiell aktøre-post
følger eksisterende ADR-011/PUBLIC-kontrakt uten nytt publish_email-flagg.
Den gamle tre-felts servicekontrakten forblir frakoblet legacyruter og deler
patchimplementasjon, ikke en parallell resolver/writer.

Expected revision binder canonical counter/DB-stamp, coreverdier, shared/egne
interne tags og egen notattilstand. Fremmed tenants private notatendring blir
ikke egen notatrevisjon. SQL-stamp utvides til offisiell e-post; counteren teller
fortsatt bare auditerte canonical writes. Den er ikke revisjonshistorikk for alle
gamle writes/andre felter. Ingen legacy verdi/timestamp/stamp endres av schemaet.

`ManagedProfileCommit` er immutable atomisk commitbevis med UUID, actor/tenant/
assignment/domain/agreement/objekt, tidspunkt og opaque før-/ettertoken.
CanonicalWriteAudit og PrivateNoteAudit er handlingsbevis i samme transaksjon;
ingen notattekst, rå kontaktverdi eller separat notatverdi-hash lagres i audit.
SQL-guard krever fersk autorisasjon/revisjon og nåværende transaksjonsbevis.
Ved tapt svar leses eget, eksakt UUID og før-token tilbake på frisk forbindelse:
committed/current må være sanne. Aldri verdilikhet, blind retry eller andres
kvittering. Stale/replay/ukjent commit beholder utkastet og stopper nye writes.

### Private tilstander og søkerom

Overlay har additive revision, is_deleted og updated_at. Kopierte rader starter
med revision0/ikke slettet; ny managed write går til1. Ingen rad er absent;
NULL er null; eksakt tom streng, whitespace/CRLF og tekst er text uten trimming.
Utelatt patch bevarer tilstanden. Typed set(NULL) er forskjellig fra set("") og
fra delete. Delete beholder en tom tombstone/revisjon; fysisk sletting og
identitetsflytting av managed overlay avvises i DB. Fravær/tom/NULL/slettet gir
aldri fallback til Organization.note/Person.note etter markør.

Managed leser/listing henter bare assigned canonical core og det aktive
Musikkontorets overlay/interne tags, med batch-prefetch. Den leser ikke private
notater fra andre assignments. Søk bruker bare samme autoriserte DTO og egne
notater/interne tags. PUBLIC, shared matching og providers får ingen overlays.
Unødvendige legacy-notatfelt i eksisterende image-prefetch er deferred; samme
imageprojection/release/fallback/deny resolver består.

Gamle HTTP-/Admin-/operatørinnganger er sperret av authority også ved flaggrollback.
Direkte legacy import-/matching-/AI-innganger stopper før managed data/provider;
gammel note→description-logikk blir ikke en ny overlayrute. Før reell markør må
alle gamle requests/jobs/providers stoppes og dreneres; en før-vurdering er aldri
et varig grant. Ingen Import2.0-implementering eller ny provideravtale inngår.

### HTTP/Editor og inaktive gater

Nye private no-store GET-liste/detalj og PUT ligger under
`/api/tenants/{tenant}/managed-profiles/{organization|person}/`; detaljen har
egen POST read-back med operation_id/before_revision. Payload har bare revision,
operation_id, values, note_patch, tag_patch og confirmed_public. Actor/domain/
assignment kommer fra autentisering og serveroppslag, aldri klientpayload.
GET-kontekst får profile_journey bare når authority og alle nødvendige eksisterende
STRICT/SHARING/CANONICAL/NOTE/TAG-porter er oppfylt. Ingen ny runtimegate.
Den gamle tag-only PUT er da lukket; samlet profilservice deler dens interne
implementasjon. Felles katalogopprettelse er fortsatt en eksplisitt egen handling.

Editor gjenbruker shell, tenantvalg, Field, typed tags, grønn/#C8FA00, thumbnails
og eksisterende navigasjons-/lagringsvern. Managed aktør/person har navn, avgrenset
core, egen notattekst, typed taggvalg og én atomisk Lagre profil. Egen oversikt
søker/filtrerer felles og egne interne tags/notater. Manglende tilstand/403/404
åpner ingen legacyfallback. NULL/absent vises blankt, men urørt felt sendes ikke;
tømming sender eksakt tom tekst, og Fjern privat notat lager eksplisitt tombstone.
D1 viser foreløpig bare den autoritative PUBLIC-image projection; upublisert
privat bilde og egen image-home-preview krever D2s bridge, som fortsatt er stengt.
Andre legacyfelt er bevart og holdes utenfor dette skjemaet. Den aktive eierens
legacyreise og bilde-/Bravearbeidsflyt beholdes med gater av.

### Kopiering, rollback og reelle aktiveringsporter

Eksisterende copy_legacy_tenant_notes forblir insert-only: bare egen eksisterende
legacyassignment, NULL-profiler uten ny rad, ingen overwrite eller blind retry.
Ny metadata endrer ikke notatverdiene. Ny kode krever alltid fersk, eiergodkjent
privat plan/digest, backup/restore og egen data-applyfullmakt. **Ingen faktisk
kopiering eller ny kopiplan er utført i D1.** Daterte READY-planer kan ikke brukes.
Etter legacyredigering må kilde/mål avstemmes uten å overskrive nye notater.

0045 legger bare til to tomme historikktabeller, små audit-/overlaymetadatafelt,
constraints og autorisasjons-/legacy-/revisjonstriggere. Gamle notatfelter/data
beholdes. Reverse stopper ved authority, canonical/private audit, commitbevis
eller én eneste overlayrad, også NULL/tom. Ingen schema-reverse er autorisert.
Før semantic writes kan kode rulles tilbake med additivt schema beholdt. Etter
privat autoritet kreves minst kode som kjenner hele managed-/tombstonekontrakten;
flagg av stenger nye lesere, og gammel notatfallback må aldri åpnes igjen.

**Restoreport er fortsatt ekstern før aktivering:** en gammel DB-backup kan ha
mistet nyere slettinger, tilbakekallinger og authority. Ikke start legacy/managed
CRM etter live restore før uavhengig autoritets-/slettings-/revisjonsavstemming og
nyere tilgangsdeny-state er bevist. Eksisterende image-ledger beskytter bilder,
ikke private notater. D1 innfører ingen påstått null-RPO-notatjournal. Reell
notataktivering må derfor vente på konkret restore-sikker operatørprosedyre og
evidens, samt fersk separat godkjent kopimapping. Ingen live restore inngår her.
Image-ledger/nyere deny-state og alle historiske bildeidentiteter bevares separat.

Lokal PG16 fullregresjon861 OK (ett opt-in-browser-skip); siste direkte
legacy-/provider-/scope-/HTTP-/concurrency-/COMMIT-regresjon89 OK og siste
17 D1-tester og samlet reviewregresjon71 OK. Frontend91,
TypeScript/build og11 nye faktiske Chromium desktop-/mobilregresjoner samt7
eksisterende typed-tag-regresjoner er verifisert. Full siste-head-CI og separat
review kreves før merge; staging/evidens følger egne ferske driftsporter.

## Stagingverifisering 2026-11-07 – schema0036, gate av

**TEKNISK STAGINGVERIFISERT / INGEN NOTATKOPIERING.** Prosjekteier bestilte
API-only deploy av PR #99, bare 0036, preflight/backup/fullverify/isolert restore,
etablerte tekniske lesekontroller, høyst én read-only kopiplan og dokumentasjon
gjennom separat review/PR/ordinær merge/CI. Ingen kopikommando med `--apply`,
batchregistrering, overlayinsert, flaggaktivering, shared tilgang eller produksjon.
Opprinnelig kodeleveranse nedenfor er historikk; dette er dens separat bestilte
stagingvidereføring. Dokumentasjonsmergen skal ikke deployes.

### Kode, schema og kontrollert drift

- [PR #99](https://github.com/fredrik-stack/kreative-norge-crm/pull/99) er ordinært
  merget på `48ac5976bb6cf396b12335e8a108370f3b57af8d` etter separat fullreview/
  re-review. [Main-CI 42414848725](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/42414848725)
  var SUCCESS, 6/6 og ble kontrollert før staging. GitHub-head var identisk.
- Stagingrepoets førversjon var `a49b9d109e2c00f4cb000c31ed21c2a97db9d640`.
  Gammel API ble kontrollert mot alle relevante runtimefiler fra denne versjonen.
  Levert API er byteverifisert mot 158 Git-filer fra eksakt målcommit.
  [Sanitert maskinevidens](../status/evidence/tenant-note-copy-staging-2026-11-07/checks.json)
  binder gammel/ny image og de statisk reviewede operatørhelperne til resultatet.
- Ordinært rebuild ble avvist før schema/runtimeendring fordi 13 dependencies
  ville blitt oppgradert. Levert image bruker derfor den konkrete immutable
  gamle API-imagen som base og kopierer bare eksakt Git-kilde oppå. Dockerfile og
  requirements er uendret, og ingen runtimefiler er slettet mellom versjonene.
  Full dependency-fingerprint er identisk før/etter. Ingen dependency- eller
  infrastrukturoppgradering inngår.
- Målimage hadde nøyaktig én forward-migrasjon: 0036. Den ble kjørt én gang med
  eksplisitt MigrationExecutor, lock timeout 2 s / statement timeout 30 s, uten
  post_migrate, contenttype-/permissionopprettelse, seed eller datakopiering.
  Sluttplanen er tom. Batchtabellen har validert PK, unik
  `(environment,database_identity,batch_id)` og Djangos positive operator-ID-check.
  Begge overlayidentity-triggere er fortsatt aktiverte.
- Bare API ble recreatet med direkte Gunicorn, uten migrate/collectstatic-start.
  Gammelt image og privat rollbackgrunnlag er bevart. Web/frontend og DB beholdt
  containeridentitet, image, starttid, restartteller, konfigurasjon og mounts.
  Bare nødvendig nginx test/reload ble utført for ny API-upstream. Eksisterende
  Docker 29.1.3/Compose 1.29.2 og kommandoavgrenset API 1.44 ble beholdt.

Operatørreviewet var faktisk separat og statisk, uten reviewer-SSH/DB/nettverk
eller kjøring av helpers. To skrivebeskyttede preflightfeil (manglende import og
antakelse om `id` i sessiontabellen) ble rettet før muterende drift.
Etter korrekt schema-apply stoppet en feilaktig forventning om to constraints
kontrollen; automatisk API-rollback gjenopprettet gammel runtime og timere, mens
additiv 0036 ble beholdt. Frisk read-only-kontroll bekreftet tre korrekte
constraints og uendrede data. En separat reviewet fortsettelse byttet deretter
bare API; schema ble ikke gjentatt. Sluttkontrollen stoppet også på tilfeldig
rekkefølge i Dockers mountliste. Tolv read-only-prøver bekreftet to rekkefølger,
men identiske mount-egenskaper/Config/HostConfig. Sammenligningen ble sortert med
alle egenskaper bevart og separat reviewet; sluttføringen gjentok verken deploy,
migrasjon eller kopiplan. Ingen uavklart drift eller schemaavvik står igjen.

### Lesekontroller og bevaring

Før-/etterkontrollene brukte den verifiserte stagingdatabasen og eksakt
Musikkontoret-scope nedenfor. En eksisterende, aktiv staff/plattform-superuser
fra den tidligere eiergodkjente legacybackfillen ble gjenbrukt; ingen ny konto,
rettighet, login, last_login- eller sessionskriving.

Autorisert teknisk backendlesing kjørte innen egne REPEATABLE READ READ ONLY-
transaksjoner: 14 tenant-/modellister, 6 tilgjengelige detaljer med uendret legacy
note, autentisert session og begge Admin-lister/notatskjemaer bestod. Ingen
overlay-/batchmodell er eksponert i admin. Editor-frontendsiden, session-HTTP,
PUBLIC API/HTML, anonym adminredirect og avvist anonym tenant-API bestod.
Frontendfiler/bundle og PUBLIC API samt asset/fallback-bytes er uendret.
Dette er avgrensede tekniske lesebevis, ikke ny browser-/innloggings-/UX-runde
eller ny manuell eieraksept.

Eksisterende rader i alle 47 DB-tabeller, inklusive M2M og auth/session, beholdt
eksakt innhold, PK-er og tidsstempler. Eneste DB-delta er batchschemaet og én
migrasjonsregistrering. Batchregisteret og begge overlaytabeller er tomme.
Effektiv `TENANT_NOTE_OVERLAYS_ENABLED=False`; ordinært miljø og samtlige gamle
flaggs effekt er bevart. Miljøfil, mounts, media/private, renditions, delivery og
static er uendret; imports/exports var kontrollert fraværende før og etter stopp.
Safety er READY med samme ledgeridentitet og cursor 13; ledgerbytes og historisk
image-/release-/deny-state er bevart. Ingen ledger-/deny-write eller reassosiering.

### Arkivbundne checkpoints og én kopiplan

Fersk prebackup før 0036 og postbackup etter API-/lese-/plankontroll bestod full
Borg-data-/arkivverifikasjon og isolert PostgreSQL-restore. Hver restore var
bundet til eksakt arkiv-ID og dumpchecksum; begge arkiv-ID-er ble lest tilbake
etter siste checkpoint. Postrestore verifiserte også 0036 og tomme batch-/
overlaytabeller. Private kopier av etablerte skript utelot prune/compact og
fjernet bare sin egen restorecontainer med tilhørende anonymt volum.
Installerte backupskript er uendret; ingen restorecontainer/nytt volum er
etterlatt. Backup-/verify-/safety-timere er active/enabled, og backup-/verify-
services er inaktive ved sluttkontroll. Detaljerte kvitteringer beholdes privat.

Nøyaktig én `copy_legacy_tenant_notes` dry-run bestod med **READY, writes0,
blockers0**, gate av og ingen batch-/overlaywrite. Komplett privat plan og
mapping ligger i operatøreid 0700-område utenfor Git, planfil 0600. Bare
aggregater/status er publisert; ikke rå notater, profil-ID-er, individuelle
profilhashverdier eller plandigest.

| Modell | Profiler | NULL | Eksakt tom | Whitespace | Tekst | Kandidater |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Organization | 128 | 126 | 0 | 0 | 2 | 2 |
| Person | 157 | 146 | 6 | 0 | 5 | 11 |
| Totalt | 285 | 272 | 6 | 0 | 7 | 13 |

Ingen utsatte NULL-domainprofiler eller struktur-/målkonflikter ble funnet i
planen. Det daterte inventaret fra 24.10 hadde 12 kandidater; dagens plan har 13.
Dette er to ulike datatidspunkter, ikke en endring utført av denne deployen;
eksakte før-/etterfingerprints viser bevaring innen dagens driftsvindu.

**Klarhet for senere apply:** Schema/mekanisme er teknisk stagingverifisert,
og denne tekniske planen er READY. Den er **ikke eiergodkjent applygrunnlag**.
Senere kopiering krever separat mandat, fersk plan/digest/godkjenning og gyldige
drifts-/backupporter. Kopiering og samlet autoritetsovergang er fortsatt ikke
utført; legacy note/tags forblir autoritative og hele trinn 7/6A er ikke lukket.
Ingen taggklassifisering eller PUBLIC-endring inngår.

## Operatørstyrt legacykopiering – kodeleveranse 2026-11-07

**Mandat:** Prosjekteier har godkjent lokal implementering/test, dokumentasjon,
commit/push/draft PR, faktisk separat skrivebeskyttet base/head-review,
retting, ordinær merge og kontroll av main-CI. Baseline er
`a8b4798e141103e56dd2967815aa4059eb97895d`; ADR-011 trinn 7 gir arkitekturen.
GitHub viser faktisk PR/head, review, merge og CI. **Ingen stagingdeploy,
schema-apply, ny stagingmåling, reell kopiering eller aktivering inngår.**

Koden har én operatørkommando `copy_legacy_tenant_notes` og et separat
`TenantNoteCopyBatch`-register. Additiv 0036 oppretter bare registeret med unik
`(environment, database_identity, batch_id)`; ingen seed eller datakopiering.
Reverse låser registeret og avvises også ved bare PREPARED-bevis. 0035 og
eksisterende lagrings-/assignmentvern består. Nye modeller er ikke registrert
i admin. Legacy note er fortsatt autoritativ i API, Editor, Admin og import;
PUBLIC, tags og image-/safetyflyt er ikke lagt om.

### Eksakt scope og verdier

Mapping bruker samme eksplisitte `{domain, tenants}`-format som
[6A.2](LEGACY_DOMAIN_BACKFILL.md), men domain må allerede finnes med eksakt
ID/slug/navn. Valgte tenants må finnes med eksakt ID/slug/navn og samme domain.
Begge profilmodeller inngår alltid; intet default-domain eller tenantutvalg.
Databasens PostgreSQL system identifier og databasenavn må oppgis og stemme.
Kodebaseline er 40 heksadesimale tegn; faktisk image/kode må verifiseres eksternt
i en eventuell senere applyordre, ikke bare ved å stole på argumentet.

Bare `assignment.profile_id == profile.id` og
`assignment.tenant_id == profile.tenant_id` kan være mål. Eksakt samme ikke-NULL
domain kreves på profil og tenant. Første kopikontrakt krever én assignment
totalt per bundet profil. Ekstra assignments, feil endpoints/domain, manglende
egen assignment og enhver eksisterende overlayrad i berørt scope gir BLOCKED.
Dette gjelder også en NULL-rad eller en rad med identisk verdi. Innkommende
assignments leses uten å filtrere bort ugyldige endpoints. Ingen annen tenants
notat blir mål; ingen assignment eller binding opprettes/repareres.

`note IS NULL` gir ingen ny overlayrad. Eksakt `''`, whitespace og tekst kopieres
uten trimming, Unicode-normalisering eller konvertering av linjeskift.
En NULL-domainprofil uten assignments er eksplisitt utsatt og beholdes i
legacyflyten uansett notatverdi; den inngår i plan og telling. En slik profil med
assignment er et strukturavvik. NULL-note med ugyldig assignment er heller ikke
en vei rundt strukturkontrollen. Fraværende overlay, NULL og tom streng består
som forskjellige tilstander. Med **inventaret fra 2026-10-24** ville planen gi
12 inserts (6 tekst + 6 tomme) og utelate 273 NULL-notater; tallene er ikke en
ny måling eller et fast applyutvalg.

### Plan, apply og read-back

Kommandoen er bare operatørstyrt, uten startup-, signal-, API- eller importkall.
Alle moduser krever eksplisitt miljø/database og aktiv staff/plattform-superuser.
Operatør-ID er auditkontekst; faktisk CLI-/servertilgang er autentiseringen og
må være autorisert separat. Dette gir ingen framtidige brukerrettigheter.
Kommandoen godtar ikke forkortede argumentnavn eller blandede modusargumenter.

**Plan er standard.** Én egen PostgreSQL-transaksjon settes til REPEATABLE READ
READ ONLY før første datalesing. Ingen DB-write eller batchregistrering.
Miljø, database, operatør, kodebaseline, komplett scope, typed kildefingerprints,
assignment-ID-er, kandidatsett, utelatte profiler, konflikter og samlet
CRM-bevaringsgrunnlag bindes i deterministisk plandigest. Klokkeslett inngår ikke
i digesten. Planens tilstand er READY eller BLOCKED; READY med utsatte profiler
betyr ikke full migreringsdekning eller tillatelse til autoritetsovergang.

Full plan krever en privat `--plan-path`. Normal stdout har bare aggregater,
årsaker/antall og plandigest, aldri rå tekst, individuelle profil-ID-er/hashverdier
eller full kvittering. Plan, PREPARED-manifest og eventuell read-back-fil bruker
eksisterende phone-backfill-verns operatøreide private parent, path-/symlinkvern,
0600, fsync og no-clobber. Private filer skal være utenfor Git og sikres som
operatørbevis; ingen rå notattekst lagres i dem. DB-/driverfeil undertrykkes i
CLI-et, også ved `--traceback`, fordi feildetaljer kan inneholde private verdier.

Eksempel på en **senere separat bestilt** plan; plassholderne er ikke kjøreklare:

```text
python manage.py copy_legacy_tenant_notes
  --mapping /private/operator/mapping.json
  --environment staging --expected-database <postgresql:cluster:database>
  --operator-id <id> --code-baseline <verified-40-character-sha>
  --plan-path /private/operator/note-plan.json
```

**Apply er separat.** Bruk samme mapping/kontekst og legg til `--apply`,
`--expected-digest`, unik `--batch-id` og privat `--manifest-path`; ingen
`--plan-path`. Kommandoen setter aldri gaten selv. Den eksisterende
`TENANT_NOTE_OVERLAYS_ENABLED` må være True bare i den isolerte operatørprosessen
ved senere godkjent apply; ordinær runtime/varig konfigurasjon skal være av.

PREPARED registreres separat før den semantiske transaksjonen. Deretter brukes
én ytre `atomic(durable=True)`, READ COMMITTED, sorterte SHARE ROW EXCLUSIVE-låser
på alle CRM-tabeller inklusive M2M, begge batchregistre og auth-user. Det er en
kort plattformvid CRM-skrivelås, ikke en tenant-radlås; lesere kan fortsette.
Lock timeout er 5 s og statement timeout 30 s. Ekstern transaksjon eller avslått
autocommit avvises. Scope/operatør og hele planen beregnes på nytt etter låsene;
endret digest eller blocker stopper før inserts. Ingen delvis apply, upsert,
ignore-conflicts, target-update eller automatisk reparasjon.

Inserts bruker kildeverdier fra den låste tilstanden. Før commit kontrolleres
eksakt nye overlayidentiteter/verdier, uendrede eksisterende overlays og uendret
innhold i alle andre CRM-tabeller, også PK/tidsstempler/assignments/tags/import/
publication/imagehistorikk. Bare det nye batchregisteret unntas fra
bevaringsfingerprinten. Alle inserts og COMMITTED_VERIFIED med faktisk kvittering
committes i samme transaksjon. Separat `.verified.json` er filack etter commit;
filsystem og DB er ikke én transaksjon.

**Read-back:** `--read-batch --environment ... --expected-database ...
--operator-id ... --batch-id ...`, eventuelt `--receipt-path <private-new-path>`.
Ingen mapping/kodebaseline/applyargumenter i denne modusen. Read-back bruker et
nytt konsistent READ ONLY-snapshot og oppgir historisk state samt separat
`source_matches_plan`, `targets_match_receipt`, `current_state_matches_receipt`.
Disse er konservative fulltabellsammenligninger: også en senere legitim endring
utenfor det valgte profilsettet kan gi false. Historisk commit forblir sann.

Identisk batch/request gjør bare read-back, også med lagringsgaten av. Annen
mapping/digest/operatør/kodebaseline/manifeststi kan ikke overta batchen. Ny sti
omgår ikke registeret. Ny batch møter eksisterende rader som konflikt.
Ved feil etter registrering, tapt COMMIT-svar eller manglende filack: avklar den
gamle forbindelsen og les batchen tilbake på frisk forbindelse. PREPARED er
hverken commitbevis eller retryfullmakt; ingen automatisk gjenkjøring. Feil før
semantic commit gir ingen delvise overlays, men PREPARED-bevis kan bestå.

### Senere drift, rollback og autoritet

Reell apply krever eget mandat, reviewet/grønn eksakt kode, fersk privat plan
med eksplisitt godkjent digest, kontrollert driftsvindu og arkivbundet
backup/verify/isolert restore etter eksisterende runbooks. Ingen ny generell
PK-shadow-/duplikat-/tagginventarrunde inngår i denne kodeleveransen.

Etter kopiering kan legacyredigering gjøre kopien utdatert. Dette gir ingen
rett til å oppdatere eksisterende mål; siste avstemming og samlet omlegging av
API/Editor/Admin/import/direkte writes/søk er en egen senere bestilling.
Membership/agreement/capability, notataudit/revisjon og sperring av gamle writes
må være klare før aktivering. API-tekstfelt trimmer i dag også whitespace gjennom
DRF-default; importens raw/normalized JSON-søk og note→description-/AI-input må
inngå i omleggingen. Ingen av disse rutene er endret her.

Normal rollback etter kopiering bevarer overlays og batchbevis, holder gates av
og retter fremover. Ingen automatisk schema-reverse eller databasesletting.
Etter senere privatnotatwrites må tom/NULL/fravær aldri gjenopplive gammel tekst.
Restore-sikker slettings-/revisjonsavstemming er en nødvendig senere garanti;
image-safety-ledgeren beskytter ikke notater. Den eksisterende bildesafetyen,
nyere deny-state og historisk imageidentitet skal bevares ved all rollback og
restore; ingen ledger-/deny-/image-write inngår i kopieringen.

### Lokal validering

22 målrettede syntetiske PostgreSQL 16-tester dekker eksakte verdier/NULL-fravær,
strukturavvik, målkonflikter, private filer/sanitert CLI, gate, replay/read-back,
reell samtidighet/stale/timeout, atomisk feil, tapt COMMIT-svar med og uten faktisk
commit, filack etter commit og additiv forward/tom reverse/bevisvern.
Alle 181 tester i samlet utvalg bestod (22 nye + 159 eksisterende overlay-,
6A.1/6A.2-/shadow-, legacyimport-, PUBLIC-projection-, takedown-, telefon- og
Editor-revisjonstester). 64 separate image-safety-tester bestod; modell-/
migrasjonssamsvar og diffcheck er grønne. PostgreSQL var 16.14 i en isolert,
midlertidig lokal container. Eksakt base/head og CI rapporteres i PR-en.
Ingen test mot reelle stagingdata eller autoritetsovergang.

## Historisk staginggrunnmur 2026-10-24

**Staging 2026-10-24:** PR #85 er separat reviewet/ordinært merget og deployet
på `5c39ec51b3f5a7af20f05f2367d51afa0075e952` etter grønn main-CI, 6/6.
0035 er anvendt; nye tabeller er tomme og gaten effektivt/varig av. Ett notat-/
taginventar og teknisk bevaring er fullført. [Faktisk evidens, tellinger og
beslutningsbehov](../status/STAGING_PHASE_6A_NOTE_OVERLAYS_2026-10-24.md).
Dette er inaktiv grunnmur, ikke notatflytting, runtimeomlegging eller fullført trinn 7.

## Mandat 2026-10-24 og leveransegrense

Prosjekteiers bestilling av ADR-011 migreringstrinn 7 autoriserer additiv
notatgrunnmur → lokal PostgreSQL-test → faktisk separat, skrivebeskyttet review
bundet til base/head → ordinær merge/CI → avgrenset API-deploy og reviewet
schema-apply i staging → ett konsistent read-only notat-/taginventar → separat
reviewet og merget sanitert evidens. Baseline er `2181ceee598965ab4083226443dcce885d44db51`.
Ingen ny generell plan-/ADR-/UX-runde. Dette er ikke fullført trinn 7.

Ingen eksisterende CRM-data flyttes, klassifiseres eller endres. Ingen nye
assignments, domenebindinger, catch-up, deduplisering eller telefonretting.
Ingen brukerinngang, API-felt, adminregistrering, importkobling, signal,
dual-write, overlaylesing/fallback, shared-aktivering eller produksjonssetting.
UX v6 rev. 4/O-24, godkjent 5E og Google Maps-aktørkart i Editor/PUBLIC består.

## Lagringskontrakt

`OrganizationNoteOverlay` og `PersonNoteOverlay` har bare PK, `assignment` og
nullable `note` (TextField). OneToOne/unik FK til tilsvarende eksisterende
TenantAssignment gir ett notat per profil/tenant. Ingen parallelle tenant-,
profil- eller domainfelt. Assignmentenes eksisterende PostgreSQL-vern krever
samme eksplisitte, ikke-NULL domain på begge endpoints og forbyr ombinding og
fjerning. Overlay-FK bruker PROTECT; eksisterende parent-slettevern består.

Migrasjon 0035 oppretter bare de to tabellene, FK-/unikhetsindekser og to
identity-triggere/felles funksjon som avviser endring av overlay-PK/assignment.
Ingen seed eller datakopiering. Forward RunPython er bare noop; reversevakten
avviser tabellfjerning ved én eneste overlayrad, også NULL/tom note. Tom reverse
og fremovermigrering er lokalt testet. Staging skal ikke reverseres destruktivt.
Normal rollback er gate av og eventuelt forrige API-image; behold additive tabeller.

`TENANT_NOTE_OVERLAYS_ENABLED=False` er fail-closed kode-/eksempelstandard via
samme bool-parser som øvrige writegater. Gaten gjelder ordinære ORM-writes på
begge modeller: save/save_base/raw fixtures, create/get_or_create når insert,
update_or_create, update, bulk_create/bulk_update og delete/_raw_delete, også
base manager. Upsert/conflictmoduser avvises. Gate på tillater bare teknisk
lagring, ikke brukerrettigheter. Ingen kobling til backfillens private fullmakt.
Raw SQL/eksplisitt konstruert generisk QuerySet og DB-administrasjon er ikke
featuregate-grenser; FK, unikhet, assignmentvern og identity-triggere består.

NULL, `''` og tekst/whitespace lagres nøyaktig uten trimming/default/fallback.
En fraværende overlayrad er en annen tilstand enn en eksisterende rad med NULL
eller tom streng. Ingen nåværende leser bruker overlay. Senere skal tom/NULL
verdi aldri trigge gjenoppliving av gammel tekst via sannhetsverdi-fallback.

## Faktiske ruter og senere omlegging

Alle radnumre følger versjonen i Git; funksjonsnavnene er varige søkepunkter.

| Kildefelt / autoritet nå | Aktiv lesing/skriving og tenantkontekst | Nødvendig senere omlegging |
| --- | --- | --- |
| Organization.note / Person.note, profilraden | `crm/serializers.py`: OrganizationSerializer/PersonSerializer, `crm/views.py`: tenantfiltrerte get_queryset/perform_create. API PATCH skiller utelatt felt (behold), NULL og tom streng; DELETE er profilens eksisterende slettelivssyklus | Én samlet autoritetsovergang for alle writes; eget tenant-/assignmentoppslag og autorisasjon. Ingen generell shared serializer for overlay |
| Samme legacyfelter, Editor | `frontend/src/hooks/useEditorData.ts`, `OrganizationsPage.tsx`, `PeoplePage.tsx`: editorutkast normaliserer NULL til tom streng; payload bruker nullableString. Klientsøk bruker også notat/taggtekst. Aktørkort viser description eller note | Skill presentasjon/normalisering fra tapsfri lagring. Tomt overlay må være autoritativt; søk/kort må bruke tillatt privat scope |
| Legacy note/tags, admin | `OrganizationAdmin`/`PersonAdmin` autogenererte forms og save_model; filter_horizontal for tags. TagAdmin endrer tenantbundne tags. Ingen overlaymodell registrert | Admin må følge samme writer og privat autorisasjon før cutover; dagens globale rollefallback er ikke tilstrekkelig bevis |
| Legacy note/tags, import | `normalizers.normalize_import_row` trimmer note og kollapser manglende/NULL/tom til `''`; `commit.commit_import_job` bruker `note or None` på create/update. `_get_or_create_tags` og `.tags.set()` erstatter taggsett i jobbens tenant | Typed behold/sett/tøm/slett-kontrakt, samlet writeromlegging og stale-/auditkontroll. Nåværende import kan ikke brukes som tapsfri kopieringsmotor |
| Tags: tenantbundet Tag + Organization.tags/Person.tags M2M | API `tag_ids`/tags, tenantvalidering i serializer, TagViewSet, admin, import. Direkte M2M add/set/remove/clear og through-modell bulk/SQL er tekniske omveier; gjennom-tabeller har ikke generell cross-tenant domainpolicy | Eksplisitt mapping av hver legacytagg og kobling. Sperr/legg om alle gamle M2M-writes før shared bruk. Category/Subcategory er separat taxonomy |
| Matching og AI-adaptere | `import/matchers.py`: legacytenant, kontakt-/navn-/orgnr.-signaler; kandidatprojeksjon id/label uten note/tags. `ai_suggestions.py`: lokale tekst/taggforslag bruker importnotater; `_suggest_description` kan foreslå noteutdrag. Providergrunnlag bruker normalized_payload og tenantens eksisterende taggnavn | Privat importgrunnlag/AI krever eksplisitt policy; ikke mat nye overlays inn i provider eller shared matchprojeksjon. Review av note→description må inngå før privat cutover |
| PUBLIC | `serializers_public.PublicActorSerializer` bruker legacy Organization.tags; notat er ikke serialisert. PUBLIC HTML bruker samme aktuelle aktørgrunnlag, ikke overlays | Bare eksplisitt shared editorial-mapping kan bli framtidig PUBLIC-taxonomy; dagens publisering klassifiserer ikke legacytags |
| Eksport | ExportJob/ExportJobSerializer/ExportJobViewSet: opprett/list/detail og filmetadata. Ingen implementert generell CRM CSV/XLSX-generator funnet. Import-reporting skriver importresultatrapporter | Senere eksport må velge privat/shared/public scope eksplisitt; ikke omtale planlagt eksport som eksisterende notatleser |
| Direkte lagring | Model.save, QuerySet.update/bulk og M2M-through kan skrive legacyfelter uten API; ingen automatisk overlaykopiering | Avvikle eller beskytte alle aktive skriveruter samlet. SQL-/operatørpolicy må spesifiseres ved senere dataflytting |

`Organization.description` er separat beskrivelsesfelt; `OrganizationPerson.status`
er relasjonsstatus. Ingen av dem flyttes/klassifiseres som private arbeidsfelt her.

## Bestilt staginginventar og bevis

Forventet database er `postgresql:7621672066239828005:crm_db`. Ett snapshot på
samme forbindelse, REPEATABLE READ READ ONLY før første datalesing, statement
30 s/lock 2 s. Revalider domain 1/musikkontoret/Musikkontoret og eksakt tenantsett:
1/musikkontoretnord, 2/musikkontoretmxst, 3/musikkontoretbrak,
6/musikkontoretoks, 7/musikkontoretsorf, 8/musikkontoretstar, 9/musikkontorettempo.
Ingen gjentakelse av duplikatinventar eller shadowmåling.

Rapporter per modell/tenant NULL-, eksakt tom-, whitespace-only- og tekstdekning;
NULL-domain, feil domain, manglende/ekstra/feil assignments og kandidater med
én egen korrekt assignment som forutsetning for senere flytting. Les assignment-
og M2M-koblinger uten å filtrere bort ugyldige endpoints. Rapporter aggregert
taggrad-/koblingsdekning, tenant-/domainavvik, ubrukte/multibrukte legacytags og
PUBLIC-eksponerte aktørtagkoblinger uten taggnavn, profilidentiteter eller tekst.
Historiske tellinger er bare referanser. Ingen automatisk klassifisering.

Før staging: eksakt merget/grønn kode/image, kun 0035 forward i migrasjonsplanen,
backup/verify/isolert restore, bevart miljø/media/static/safety og konkret gammel
API/image-rollback. Bevar imports/exports før recreate dersom de finnes. API-only;
ingen infra-/Compose-oppgradering, prune, live restore eller schema-reverse.
Schema-apply utføres eksplisitt; standard migrate/collectstatic-start brukes ikke
som preflight. Etterpå: tabeller tomme, constraints/triggere til stede, plan tom,
effektiv/varig gate av, legacydata og teknisk API/admin/PUBLIC-lesing bevart.
Publiser faktisk sanitert evidens separat etter kode-merge/main-CI. Ingen rå
notat-/taggtekst, profil-PK/hash, credentials eller rå exceptiontekst i Git/logg.

## Anbefaling – ikke bestilt dataflytting

Senere flytting bør være en separat operatørstyrt, planbundet og auditiert
kopiering til profilens egen eksisterende legacyassignment, uten konvertering av
NULL/tom/tekst. Friskt inventar og eksakt kilde-/målkontroll før apply; preeksisterende
overlayrad skal gi eksplisitt konflikt, aldri blind overskriving. NULL-profiler og
manglende assignments forblir legacy til separat godkjent løsning. Ikke kopier
notatet til andre tenants selv om flere assignments finnes. Ingen sletting av
legacyfelt i første flytting. Autoritetsovergang må bestilles separat med samtlige
aktive writes, private lesere/søk, membership/avtale/capability/audit og rollback.

Legacytags krever eierbeslutning om mappingprosess: (A) eksplisitt redaksjonell
mapping per legacytagg/kobling til shared editorial eller private internal, eller
(B) hold alle legacytags utenfor shared/PUBLIC-cutover inntil mapping er godkjent.
B er en anbefalt sikker overgang, ikke automatisk privatklassifisering. Samme
tekst/tenant/publisering er ikke klassifiseringsbevis; delvise/motstridende
koblinger må kunne deles eller avvises eksplisitt. Ingen privat-tagmodell er bygd.

Inventarkoden ligger i `ops/staging/inventory-tenant-notes.py`, uten ny API eller
managementkommando. Den krever forventet database og eksternt verifisert SHA som
argumenter; kjør som eksplisitt Python-prosess i reviewet API-image med repo-root
som arbeidskatalog/PYTHONPATH. Den importerer bare shadowens scopekonstanter og
identitetsvalidator, aldri målefunksjonen. Notatkategorier beregnes i SQL, slik at
selv operatørprosessen ikke laster rå notattekst. Feil gir bare INCOMPLETE og exit 4;
ingen retry/reparasjon. Manglende assignment på en NULL-profil rapporteres som
forutsetning, ikke automatisk korrupsjon eller tillatelse til opprettelse.

## Lokal validering før PR

18 målrettede tester på isolert Docker/PostgreSQL 16 bestod, inklusive additiv
forward/tom reverse/forward, reverseavvisning ved semantisk state, ORM-omveier,
FK/unikhet/identitetsvern, tapfri notatlagring, legacy API/admin/import/M2M/AI og
inventarets dekning/sanitering/scope/read-only-avvisning. En samlet kjøring med de
første 14 av disse og 165 eksisterende 6A-, shadow-, tenant-, kontakt-/relasjons-,
PUBLIC-, legacyimport-/telefon-/bildekontrakttester bestod (179 totalt). De fire
nye inventartestene bestod deretter sammen med de 14. `makemigrations --check
--dry-run` fant ingen manglende migrasjoner. Eksisterende reverse-test i 6A.2 er
isolert i en ytre transaksjon, slik at dens forventede 0034-avvisning ikke
etterlater nyere tomme tabeller reversert. Ingen backfillruntime er endret.

D3 API/frontend/kun0047 er teknisk stagingverifisert med tom bildeaudit og
alle sju gater av. Ingen private notater er kopiert; noteoverlays/batcher og
reelle tilgangsregistreringer er fortsatt0. Samlet cutoververn følger som D4;
[driftsbevis](../architecture/DATA_MODEL.md#d3--teknisk-stagingverifisert-privat-bildebro-2026-11-29).

## D4 – samlet initial autoritetsovergang, fortsatt inaktiv 2026-11-29

0048 styrker den eksisterende engangsmarkøren `SharingDomainAuthority`; den
oppretter ingen ny gate, administratorflate eller automatisk cutover. Samme
READ COMMITTED-, operatør-, avtale-, domain-epoch- og taggfreshnesskontrakt består.
En ny read-only SQL-predikat krever i tillegg følgende i samme transaksjon:

- Alle legacyprofiler i domainets tenants er eksplisitt bundet til riktig domain
  og har sitt eget legacyassignment. Alle øvrige assignments har samme domain.
- Hver Organization har opprinnelig home på eget legacyassignment, revisjon1,
  med uendret, auditert `establish`-proveniens. Ingen tvetydig backfill/transfer.
- `note=NULL` har ingen overlay. Hver ikke-NULL-verdi har nøyaktig lik tekst på
  eget assignment, revision0 og ikke slettet. Tom streng og whitespace beholdes
  eksakt. Ingen overlay på en annen tenants assignment tillates ved overgangen.
- Hver kopiert rad har eksakt modell-/rad-/assignment-/profilidentitet i en
  varig `COMMITTED_VERIFIED` TenantNoteCopyBatch for samme domain/tenants. Bare
  like verdier eller en privat planfil er ikke tilstrekkelig commitbevis.
- Ingen managed note/core/image/profile-handlingsaudit finnes før den første
  overgangen. Private InternalTag-koblinger har riktig opprinnelig tenantscope.

Kontrollen kjøres etter domainets eksisterende epoch-/låsegrense i en egen
SPI-lesing. En ventende overgang ser legacy-notatendringen som faktisk ble
committet, og avviser stale kopier uten reparasjon. Etter markøren består
SQL-/API-/Admin-/import-/provider-fencene uavhengig av flaggrollback.

Rekkefølgen før en senere separat godkjent aktivering er: godkjenn juridisk
avtale og reelle eksplisitte roller/aksepter; avstem backup/restore og nyere
private slettinger; kontroller/drener alle legacywrites og bakgrunnsjobber;
ta fersk kilde-/databasebaseline og nødvendig backup/restore; etabler bare
entydige legacyhomes under eget mandat; bruk eksisterende notatkommando med
egen fersk eiergodkjent mapping/plan/apply/read-back; kontroller tagg- og
profilfreshness; utfør engangsautoritet under samme kontrollerte skrivefrys;
verifiser nye ruter før aktivering. Notatkommandoens nåværende plan krever kun
eget legacyassignment; senere syntetiske multiassignments etableres etter
kopieringen og før overgang. Uventede eksisterende assignments er en blocker,
ikke grunnlag for automatisk endret kopiscope.

Dette samlede A–D-mandatet autoriserer **ingen reell notatkopiering, hjemetablering,
rolletildeling, avtale eller aktivering**. 0048 er bare schema/funksjonsgrunnlag.
Ingen ny stagingnotatplan/inventar er nødvendig i denne kodeleveransen.

Rollback beholder additivt schema og engangsmarkør. Kode under minste
autoritetsbevisste versjon er ikke en sikker rollback etter cutover. Et slettet
overlay forblir en varig tombstone; flaggrollback gir aldri legacyfallback.
Full database-restore kan også gjenopprette eldre audit/tombstones. Derfor
forblir privat tilgang av etter restore til nyere private endringer/slettinger
er avstemt med et separat verifisert bevaringsgrunnlag. Image safety-ledger
dekker bilder, ikke notater; denne leveransen lover ingen falsk null-RPO for
notatsletting. Ingen live restore eller schema-reverse inngår.

D4 / PR #137 / API-only 0048 er nå teknisk stagingverifisert. Readiness er
READ ONLY-verifisert som False; alle sju gater av, overlays/kopibatcher 0.
Ingen ny reell notatplan/apply eller home-etablering. Fersk eiergodkjent mapping
og restore-sikker avstemming kreves fortsatt før faktisk privat overgang.
[Samlet sluttbevis](../architecture/DATA_MODEL.md#d4--teknisk-stagingverifisert-og-samlet-6a-leveranse-2026-11-29).
