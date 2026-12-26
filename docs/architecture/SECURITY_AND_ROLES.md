# Security and Roles

## 7B – analyse, tilgang og private bildevalg

Analyse og resultater følger jobbens eksakte SharingDomain og den private
oppretter-/reviewerkontrakten. Den opprinnelige bestillerens tilgang og
gjeldende reviewer sjekkes på nytt under arbeid og før resultatcommit.
Matching på tvers av tenants krever eksplisitt `SHARED_MATCH`, medlemskap og
gyldig avtale. Delt projeksjon bruker minimerte signaler. Private bildevalg
krever gjeldende reviewer, godkjent image-home, ferskt kandidatgrunnlag og
aktuell safety-/deny-kontroll. Provideravtaler og reell import styres av egne beslutninger. [Tilgang, providergrenser og fail-closed-gater](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7B-A – vedvarende arbeidsgrunnlag

7B-A kontrollerer den opprinnelige bestillerens og gjeldende reviewers tilgang gjennom 7As private jobb- og domenekontrakt. Analyseporten er default OFF.
[Kontrakt og verifikasjon](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7A – aktiverings- og retensjonsgrense, 2026-11-29

Privat lagring og reviderte utkast er merget. `IMPORT_V2_ENABLED` og de15
forutgående6A/6B/6C-gatene forblir OFF i levende staging. Ingen nysharedtilgang via
superuser/grupper/legacyfallback. [Godkjent retensjonsretning](../operations/IMPORT_V2_RETENTION.md)
er ikke implementert samlet retensjon; reell upload er HOLD. Se den gjeldende
7B-statusen ovenfor.


## Privat importutkast – kodeleveranse 2026-11-29

MANAGE_IMPORT_DRAFT krever eksplisitt aktivt editormedlemskap, nøyaktig SharingDomain og gjeldende avtale/aksept. Oppretter/nåværende reviewer avgrenser private jobber. Import v2 er defaultOFF og krever eksisterende strict/sharingporter; ingen superuser-/legacyfallback. Ingen gateaktivering inngår. [Kontrakt](../operations/IMPORT_V2_START.md).

## 6C – stedssikkerhet og aktiveringsgrenser – 2026-11-29

Nye READ_PLACES/CREATE_PLACE/PROPOSE_PLACE_CORRECTION/MANAGE_GLOBAL_PLACE bygger
på eksplisitt aktivt medlemskap/capability og gjeldende bruker/domain-avtale.
Akseptens opprinnelige tenant er proveniens, jf.ADR-011§8. Handlingstenant må
fortsatt være gyldig; objektwrites krever eksakt egen assignment og canonical
domain. Verken Django-superuser, gammel gruppefallback eller tenant-SUPERADMIN
er en global registerfullmakt. Global mutasjon trenger også uttrykkelig gyldig
GlobalPlaceGrant; normale entydige create/reuse trenger ingen slik grant.

MANAGE_GEOGRAPHIC_RULES krever eksplisitt gruppeadmin-/superadmin-medlemskap i
handlingstenanten og samme avtalegrunnlag. Standardregler opprettes ikke i staging.
Offentlig stedsendring krever eksplisitt bekreftelse; berørte publiserte aktører
krever egen assignment og PUBLISH. Personsted følger faktisk publish_person-kant.
Global revisjon, stale, atomisk receipt/audit og immutable historikk har SQL-vern.

PLACE_READ_ENABLED, PLACE_WRITE_ENABLED, PLACE_PROVIDER_LOOKUP_ENABLED,
PLACE_SHADOW_ENABLED, GEOGRAPHIC_SUGGESTIONS_ENABLED og
STRUCTURED_PLACE_PUBLIC_ENABLED er separate defaultOFF-gater. De ni gamle
6A/6B-gatene gir ingen ny bypass. Ingen reell rettighet, avtale, grant eller
stedsrelasjon opprettes ved schema-/kodedelivering. Aktivert legacybruk er ikke
grunnlag for å åpne ny shared funksjonalitet.

Eksplisitt SSR-oppslag sender bare sted/kontrollert kommune; ingen personidentitet,
kontakter, CRM-relasjoner eller Google-koordinater. Manuelle USER-steder får ingen
administrativ sannhet/geografisk regelmatch. PUBLIC utelater privat sted, råtekst
og proveniens; etter marker gir flaggrollback kontrollert utilgjengelighet også
i kontaktpreview. [Kontrakt, personvern og faktiske kontroller](../operations/STRUCTURED_PLACES.md).

## 6B – kontaktvern, fortsatt ingen reell aktivering

Kontaktwriter krever eksplisitt aktivt medlemskap, gjeldende domeneavtale/
aksept, eksakt egen personassignment og capabilities. Aktøreffekt krever egen
aktørassignment og riktig capability; kanalpublisering krever separat PUBLISH.
Ny-person-oppretting har egen CREATE_SHARED_PERSON-capability og gir bare én
uttrykkelig egen assignment. SQL krever samtidige receipts og faktisk aktørdekning;
gamle API/Admin/Import-skriveruter er fortsatt sperret etter senere authority.

Nye kanaler er private. Globalt is_public og Person.title er legacydata og styrer
ikke target. Enveis kontaktmarker kan ikke omgås ved flaggrollback. API/HTML/
preview deler targetresolver; intern primær medfører ikke publisering. Ni gater
forblir av og nye kontaktmarker/receipts tomme. Ingen reelle medlemskap, aksepter,
fullmakter eller delingsavtaler er etablert. [Kontrakt/bevis](../operations/CONTACT_RELATIONS.md).

## Samlet 6A-grunnmur stagingverifisert, tilgang fortsatt av – 2026-11-29

PR #137 / kun 0048 er API-only stagingverifisert. Alle sju gater er effektivt
og varig av; initial cutover-readiness er READ ONLY-verifisert som False.
Ingen reelle memberships, avtaler/aksepter/fullmakter, homes, authority eller
notatkopi er opprettet. Dagens legacyrollefallback gjelder fortsatt bare dagens
Editor-reise; den gir ingen rett til de nye shared-/forvaltningshandlingene.
Juridisk godkjenning, eksplisitte reelle tilganger, entydige legacyhomes, fersk
godkjent notatkopi og restore-sikker avstemming består som aktiveringsporter.
[Sluttbevis og presise grenser](DATA_MODEL.md#d4--teknisk-stagingverifisert-og-samlet-6a-leveranse-2026-11-29).

## D3 – teknisk stagingverifisert, fortsatt fail-closed 2026-11-29

PR #136 / kun0047 er stagingverifisert; ny bildeaudit og alle homes/tilganger er
tomme. Sju gater effektivt/varig av. Ingen private bilde- eller sharedreiser er
aktivert. Historisk scope, ledger READY75, legacy Editor/PUBLIC/Brave og data
består. Samlet D4-cutoververn og reelle eksterne porter følger separat.
[Presise bevis og begrensninger](DATA_MODEL.md#d3--teknisk-stagingverifisert-privat-bildebro-2026-11-29).

## Leveranse D1 – samlet inaktiv profil-/privatnotatkontrakt 2026-11-29

Ny managed profilservice gjenbruker eksplisitt aktiv bruker/medlemskap/domain/
current agreement/capability og eget assignment under én låst transaksjon.
Publisering er PUBLISH; publisert core har EDIT_PUBLISHED_CORE og uttrykkelig
global PUBLIC-bekreftelse. Ingen superuser-/gruppefallback. Notater og interne
tags blir bare egne private lesere/søk, aldri providers/PUBLIC/shared match.
Tombstone, stale-kontroll og atomisk UUID-commitbevis hindrer blind retry og
legacygjenoppliving ved flaggrollback. Gamle import-/AI-/matchinginnganger stenges
etter authority, også direkte servicekall. Alle eksisterende runtimegater er av.
Ingen ny reell tilgang eller markør opprettes.

D1 er teknisk API/frontend/kun0045 stagingverifisert på PR #132-merge.
Sju gater effektivt/varig av; canonical-/tagg-/privatnotataudit, authority, overlays og
tilgangsregistreringer er tomme. Legacylesing/Brave-eiergrense og image-safety
består. Ingen reelle testwrites eller rettigheter.
[Sanitert driftsevidens](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-29).
Restore-sikker notatavstemming og D2 image-home-/assignment-grense er fortsatt
krav før faktisk aktivering.
[Detaljert sikkerhets- og beviskontrakt](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--inaktiv-samlet-profil-notatwriter-2026-11-29).

**Ny eierbeslutning, bridge fortsatt ikke implementert i D1:** alle autoriserte
redaktørroller skal kunne få TRANSFER_IMAGE_HOME, ikke bare SUPERADMIN. Framtidig
brukeravtale skal regulere ansvaret. Eksplisitt medlemskap, current agreement,
eget assignment og riktig domain består; ingen privat historikk overføres eller
reell capability/overføring aktiveres. Se ADR-011 §11.

## Leveranse C – inaktiv PUBLIC-targetgrense 2026-11-29

Ny default-av `CANONICAL_PUBLIC_PROJECTION_ENABLED` gir ingen brukerfullmakt.
Target HTTP rendres atomisk i READ ONLY/REPEATABLE READ og krever authority og
gyldig assignment/domain for publiserte aktører. Markør med gate av gir503;
ingen legacy/private fallback. SQL0044 hindrer authority fra stale taggkopi,
inkludert samtidig legacywrite. Private notater/InternalTag/assignments eller
rå personkontakt inngår ikke i PUBLIC/søk. Eksisterende kontakt-/imagepolicy består.
Shadow er eksplisitt scopet operatørlesing, aldri et shared grant/applymandat.
Ingen virkelige medlemskap/avtaler/opprettelser eller aktivering er utført.
C er nå API-only/kun0044 stagingverifisert med sju gater effektivt/varig av,
tomme authority-/audit-/tilgangstabeller og privat SHADOW_MATCH/writes 0.
[Datert driftsevidens](../features/PUBLIC.md#leveranse-c--teknisk-stagingverifisert-target-fortsatt-av-2026-11-29).
[Presis sikkerhets-, vedlikeholds- og rollbackgrense](../features/PUBLIC.md#leveranse-c--inaktiv-canonical-målprojeksjon-2026-11-29).

## Leveranse B – typeskilt taggreise, fortsatt inaktiv 2026-11-28

Nye taggruter bruker kun eksplisitt medlemskap/aksept/capability/exakt assignment,
uten global rollefallback. Private forslag er tenantbundne. Publiserte aktørers
felles tags krever EDIT_PUBLISHED_CORE. Ny immutable domainmarkør hindrer gammel
API/Admin/ORM/SQL i å omgå senere autoritet, selv ved flaggrollback; ingen reell
markør eller rettighet opprettes. Ordinær legacy-Editor er bevart. C/D må levere
resterende managed-lesere/skrivere før overgang.
[Full garanti, nødvendige porter og begrensninger](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--inaktiv-editor-reise-og-autoritetsgrense-2026-11-28).


**Faktisk staging:** PR #128 / `ed6a155b1da81814dc0582f2611552198a43faef`, API og
frontend, kun0043/tom restplan er verifisert etter grønne PR/main-CI og separat
review. Authority/audit tomme, seks gater av; alle gamle data og bilde-/safety-
kontrakter bevart. Ingen aktivering. [Sanitert evidens og bevisgrenser](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-28).

## Taggkopi A – stagingutført, ingen aktivering 2026-11-28

Godkjent 62→58-mapping er nå atomisk kopiert og uavhengig read-back-verifisert:
58 begreper,77 aktør-/26 personkoblinger,62 proveniensrader,én batch. Legacy/private
rader og koblinger er bevart; ingen nye capabilities eller PUBLIC-reader er
aktivert. Seks gater er av. [Faktisk bevis og autoritetsgrense](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-a--godkjent-mapping-utført-2026-11-28).


## Shared editorial tags – inaktiv autorisasjon 2026-11-28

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

## Canonical PUBLIC-identitet før cutover – 2026-11-15

ADR-011 §10s identitetsleveranse gir offentlig read-only canonical_id=Organization.pk,
uten tenant/assignment/domain/revision/private-overlay-felt eller nye writes.
ID- og org.nr.-detaljer krever samme is_published som dagens liste. Tvetydige
publiserte org.nr.-aliaser får 404 uten ID-er, telling eller kandidater; interne
duplikater påvirker ikke svaret. Ingen automatisk sammenslåing/publisering eller
shared-autorisasjon. Legacytags og kontaktregler er fortsatt kompatibilitetsdata;
full targetprojection og eiergodkjent shared/private-mapping gjenstår. Image-
projection/release/safety/Brave og de fem avslåtte gatene er urørt. [Kontrakt og
faktisk leveransestatus](../features/PUBLIC.md#canonical-public-identitet-før-cutover--2026-11-15).
Identitetsdelen er nå teknisk API-only stagingverifisert fra PR #123 /
`c602e229…`, uten schema-/data-apply. Alle fem gater er effektivt og varig av,
historikk/audit/medlemskap/overlays fortsatt tomme. PRIVATE-feltavvisning og
upubliserte ID-er er kontrollert uten nye stagingprofiler. Editor/bilder/Brave,
hele ledgerbytes/deny og READY 73→73 er bevart. Pre/post-backup/fullverify/isolert
restore og normale timere er bekreftet; eierredigering er frigitt. [Sanitert
evidens og presise bevisgrenser](../features/PUBLIC.md#canonical-public-identitet--teknisk-stagingverifisert-2026-11-15).
Dokumentasjonsmerge deployes ikke.


## Editor-bilder og historiske interne tags – 2026-11-15

**Mandat og eieravklaring:** Fjern normalvarselet `untagged_assumed_srgb`, vis
aktørnavn i Editor-thumbnail ved fallback og reduser unødig venting ved
bildebekreftelse. Gjeninnfør historiske interne tags for aktør/person med
`#C8FA00` og svart tekst. Eier har uttrykkelig valgt samme tenantavgrensede
legacy-Editor-tilgang som dagens interne notater. Gammel global rollefallback
består; dette er ikke shared tilgang eller ny medlemskaps-/agreementaktivering.
[Beslutningen](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md)
overstyrer tidligere utsettelse bare for de separat lagrede historiske interne
tagsene; vanlige legacy `Tag`-rader klassifiseres ikke.

### Implementert avgrensning

- Normal antakelse om sRGB vises ikke som rødt teknisk varsel i Editor.
  Proveniens, fargeromshåndtering og validering beholdes; øvrige varsler og
  faktiske feil skjules ikke.
- Ny read-only `preview_image_kind` fra samme autoritative projector/cache
  følger `preview_image_url`. Systemfallback eller mislykket bildefetch viser
  aktørnavnet i thumbnail, med full tekst tilgjengelig. Asset/legacy/private
  preview bevares. Ingen ny resolver, per-kort DB-/safety-N+1 eller PUBLIC-bytes.
  Bare avledet bildestate oppdateres; ulagrede profilfelt/interne tags bevares.
- Aktive bilders tre fullformatpreviews hentes først når detaljpanelet åpnes,
  og blokkerer ikke lenger bekreftelsen. Publiserte aktørers state gjenbruker
  samme requestlokale PUBLIC-projeksjon for Editor: én trevariantskontroll i
  stedet for to. Ny request reautoriseres; intet gjenbrukbart safetygrant.
- «Bekreft og bruk» består fortsatt av approval og complete med separate
  varige commitgrenser. Reserve og activate ankres off-server før suksess.
  Dette nettverksarbeidet kan forklare flere sekunders venting. Eiers observerte
  cirka15 sekunder er ikke målt som produksjonsbenchmark her. Tre skjulte
  previewrequests og én duplisert projeksjon fjernes, men ingen bestemt ny
  svartid loves, og sikkerhets-/backupgarantier svekkes ikke.
- `InternalTag` og de to historiske M2M-tabellene brukes igjen med samme keys,
  navn, slugs og timestamps. Et datert read-only oppslag fant8 tags/104 aktør-
  og131 personkoblinger; dette er diagnosegrunnlag, ikke autoritet for apply.
  Ny input under kategorisering lagres atomisk med profilen som eksplisitte
  `internal_tag_names`. Utelatt felt bevarer; `[]` fjerner bare egne koblinger,
  aldri taggrader. Nye navn opprettes bare i profilens tenant. Feil ruller tilbake
  profil og taggoperasjon. Ingen femtagsgrense for interne tags; navn maks64 tegn.
- Egne interne tags leses fra samme eksakte tenant. Manipulerte tagg-ID-er
  avvises; feil tenant, anonym, inaktiv bruker/medlemskap og utilstrekkelig rolle
  får ingen interne rettigheter. Også en ugyldig historisk cross-tenant-join
  filtreres bort ved lesing. Prefetch/requestlokal scopevurdering er avgrenset,
  uten per-profil taggoppslag. Profilsvar og tagglister er private/no-store.
- Ny GET-only `/api/tenants/{id}/internal-tags/` gir Editor-forslag. Interne
  felter er ikke med i PUBLIC, nested public-person-projeksjon, vanlig `Tag`,
  import/matching/AI eller Brave-querygrunnlag. Usopet Django Admin ekskluderer
  den gjeninnførte relasjonen; ingen ny intern-tag-Admin eller forvaltningsflate.

**Eierbestilt søk 2026-11-15:** Interne tags skal også kunne velges i Editorens
«Søk tag». Eksisterende tenantautoriserte private GET og allerede autoriserte
profilverdier brukes i et lokalt type+ID-filter; ingen ny tilgang, shared matching,
PUBLIC, providerquery eller data-apply. Tenantbundet katalog og avvisning av
forsinkede svar bevarer scope. Katalogens403 er et lokalt avslag, uten å
feilaktig utløpe en gyldig legacy-Editor-session eller kaste utkast. Den
avgrensede API-client-kontrakten beholder ApiError/403, reell401 og auth-flyt
for øvrige lesende403; servertilgang endres ikke. Se [UI-kontrakten](../features/UI_6_FELLES_SPEC.md#interne-tags-i-søk-tag--2026-11-15)
og prosjektstatus for faktisk levering. Gammel eiergodkjent rollefallback består.

### Migrasjon og bevaring

Kun 0041 `restore_legacy_internal_tags` kommer etter0040. Den frosne state gir
`InternalTag` og Organization/Person.internal_tags. I en ren database opprettes
tre tomme tabeller. Hvis alle tre finnes, valideres kolonneegenskaper, PK/unique/
FK, faktisk full unikhet (ikke delvis indeks), constraintvalidering, fravær av
uventede triggere, faktisk ID-default/identity, neste sekvensverdi og gyldige
same-tenant-relasjoner under transaksjonslås. Delvis/inkompatibelt schema,
orphans/cross-tenant, feil ID-generator eller en neste sekvensverdi som kan
kollidere/overskride maksimum stopper. Kontrollene kaller aldri nextval/setval. Ingen automatisk
reparasjon, flytting, omklassifisering eller reset. Eksisterende kompatible
tabeller adopteres uten schema-/raddataendring. Revers er kun Django-state og
migrasjonsmetadata; tabeller, koblinger og sekvenser droppes aldri. Vanlig
rollback bytter kode og beholder schema/data/nyere safety- og deny-state.

Staging krever fersk baseline etter varslet eierpause, verifisert database,
eksakt én pending 0041, READ COMMITTED, 2s lock timeout/30s statement timeout,
pre/post-backup/fullverify/isolert PostgreSQL16-restore og read-back. Alle gamle
rader/relasjoner/timestamps/stamps, tags/interne koblinger, bilder, media/static,
PUBLIC og ledger skal bevares. Bare ny migrasjonsrad er tillatt når de historiske
tabellene allerede er kompatible. Ingen reelle profil-/bilde-/taggtestwrites,
medlemmer/aksepter, notatkopiering eller aktivering av fem avslåtte gater.

### Tester og faktisk leveransestatus

Lokal isolert PostgreSQL16-regresjon 791 bestod før siste avgrensede indeksretting;
alle 13 private-tag-/migrasjonstester bestod på endelig head. CI kjørte alle 792
backendtester, og frontend 87/TS/bygg samt ni lokale syntetiske Chromium-E2E er
grønne. Regressjoner dekker varsel/navn/lazy-preview, ulagrede utkast, begge
private profiltyper og migrasjonens feiltilstander: partial schema, cross-scope,
full unikhet mot partial/ekstra indeks og faktisk neste ID/default. En eksisterende
avtaletests effektive «nå» bruker nå samme DB-klokke som uendret policy.

[PR #117](https://github.com/fredrik-stack/kreative-norge-crm/pull/117) er ordinært
merget til `b63b7e486c8c2d39c053d5eecd7606f1814204da` etter separat review/re-review uten
blokkere på base `59e81222d9fbcfacc1046a3ba8508baa560de7bd` / head `59b1f635c672ca19d0fe4a2fdf10cd56d27f2957`.
[PR-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43709952772)
og [main-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43710521203)
er SUCCESS 6/6. Separat statisk operatørreview med eksakte helperSHAer er lagret i
PR-en. API og frontend er deployet fra faktisk merge, med verifisert kilde/tree,
bundlemanifest/revisjon og HTTPS-JS/CSS-bytes/MIME. Dependencies, DB-container,
miljø, hostbridge, operative filer, media/static og eksisterende PUBLIC-bytes er
uendret. Ingen automatisk migrate/collectstatic eller ny dependencyinstallasjon.

### Faktisk stagingevidens og bevisgrenser

Fersk baseline ble tatt etter varslet eierpause. Eksakt én pending 0041 ble
anvendt eksplisitt under READ COMMITTED, 2s lock/30s statement timeout. Alle tre
historiske tabeller fantes og ble låst/validert/adoptert uten DDL, reparasjon,
sekvensforbruk eller endring av taggdata. Alle gamle 56 tabellers rader er
bevart; eneste metadataendring er én ny 0041-rad. Gamle migrasjonsrader, alle
profilverdier/relasjoner/notater/tags/timestamps og canonical UUID-stamps er
identiske. Tom restplan. Interne tags/aktørkoblinger/personkoblinger er
8/104/131, lest via egne tenant-GETs uten å publisere navn eller radfingeravtrykk.

Registrerte kolonneegenskaper (type/null/default/tegnlengde), constraintdefinisjoner
og validering, triggerdefinisjoner/aktivitet og `crm_%`-funksjonskropper er
sammenlignet uendret. Dette er ikke et komplett fingeravtrykk av alle PostgreSQL-
egenskaper. Radbevis og det verifiserte fraværet av DDL gjelder adopsjonsløpet.

Autentisert API/session/Admin og write-disabled MembershipAdmin er leseverifisert.
Private taggsvar er no-store; anonym og bruker uten rolle avvises. PUBLIC har
ingen interne felter. 122 publiserte Editor-previews matcher PUBLIC
(22 asset/100 fallback), og 1 eksisterende privat preview er kontrollert med
anonym avvisning. Syv aktørlister bruker 5 safety-batcher, ingen single-/legacykall
per kort; maks 24 elementer per batch. Frisk exact-scope-avvisning og Brave-
eierbinding er bevart, uten providerquery. Historisk bilde-/deny-state og hele
ledgerfilen er identisk, READY63→63. Fem gater avslått; medlemskap/avtaler/aksepter/
forvaltningsaudit/canonicalaudit/notatoverlays/kopibatcher fortsatt tomme.

Begge checkpointenes Borg-arkivID og dumpSHA er bundet til fullverify og isolert
PostgreSQL16-restore, inkludert de tre historiske taggtabellene og post-0041.
Ingen restore til live, prune/compact, etterlatte restorevolumer eller endring av
installerte backupmoduler. Backup-/verify-/safetytimere er normale. Ingen reelle
profil-/bilde-/taggtestwrites, medlemskap/aksepter, notatkopiering eller aktivering.
Skrivepausen er opphevet; rollback er kode-only og beholder0041/data/deny-state.

[Sanitert teknisk evidens](../status/evidence/editor-images-internal-tags-2026-11-15/staging-evidence.json)
og [faktisk HTTPS-bundle](../status/evidence/editor-images-internal-tags-2026-11-15/https.json).
Private manifester/logg/radfingeravtrykk beholdes utenfor Git. De tre syntetiske
kontrollbildene viser [aktør](../status/evidence/editor-images-internal-tags-2026-11-15/organizations-private-tags.png),
[person](../status/evidence/editor-images-internal-tags-2026-11-15/persons-private-tags.png)
og [navnefallback](../status/evidence/editor-images-internal-tags-2026-11-15/named-thumbnail.png).
Dette er teknisk stagingverifikasjon, ikke ny visuell eieraksept eller måling av
ny lagringstid. Ankret reserve/activate består. Dokumentasjonsmerge deployes ikke.

## Bilderedigering etter desktoptest – 2026-11-14

Eiermandatet gjelder fire konkrete rettinger og levering helt til staging.
[ADR-007](../decisions/ADR-007-IMAGE_ASSET_ARCHITECTURE.md) lagrer den oppdaterte
kvalitets-/søkeretningen før implementering. Ingen ny rettighets- eller datamodell.

- Gyldige JPEG/PNG/WebP avvises ikke for lav kildeoppløsning eller et lite crop.
  De faste512²/800×450/1200×630-outputene resamples med eksisterende LANCZOS.
  Små logoer fyller samme84 % containramme. Ny oppskalering bruker
  `phase3c-pillow-online-v3`; øvrige oppskrifter beholder v1/white-frame-v2.
  Originalbytes og gamle immutable artifacts/regler/historikk endres ikke.
  Redaktøren vurderer de ferdige forhåndsvisningene før eksplisitt rettighetsvalg.
- Fil-/pixelgrenser, MIME/sniff, dekoding, ICC/sRGB/metadata, secure fetch,
  tenantautorisasjon, expected revision, releases og frisk safety/deny består.
- Alle fire bildekilder er direkte tilgjengelige ved første åpning og bildebytte.
  Aktivt bilde har kompakt, utvidbar status. Søkevalg er samlet i en detaljseksjon;
  søkefelt/handlinger står før resultater. Nytt søk fokuserer første bilderad;
  «Vis flere» fokuserer første nye rad, uten nytt providerkall eller skjulte previews.
- Egen aktørs tenanttags kan velges eksplisitt. Kun synlige navn legges til eksakt
  redigerbar query med alle strukturerte IDs/kommune null. Ingen tags/notater
  sendes automatisk eller som skjulte rangeringssignaler. Annen aktørs/tenants
  tags tilbys ikke; legacytags klassifiseres ikke. Standardforslaget er uendret.
- De to ønskede informasjonsavsnittene fjernes fra bildeflaten; retensjon, tidligere
  avtalegrunnlag, rettighetspåminnelse og Brave-begrensning til eierkonto består.
- Upload bruker samme filvalg-/drop-handler, lokalt blobpreview og ingen opplasting
  før eksplisitt processing. Ett JPEG/PNG/WebP opptil15MiB; ugyldige/flere filer
  beholder gjeldende valg. Drop under arbeid ignoreres. Filvelger/tastatur består.

Ingen schemaendring, reell profil-/bildewrite, notatkopi eller tilgangsaktivering
inngår. Fem default-off gater bevares. Staging krever grønn main-CI, frisk baseline
etter varslet eierpause, pre/post-backup/fullverify/isolert restore og eksakt
bevaring av alle rader, schema, timestamps, stamps, media/static og ledger.
Rollback erstatter bare API/web og beholder0040, historikk og nyere deny-state.
81 frontendtester/TS/produksjonsbygg og seks syntetiske Chromium-bildereiser er
grønne. De dekker alle fire kilder uten discovery, valgt bilde→erstatning med
revisjon8→9, filvelger/drop, privat originalpreview, crop/processing, eksplisitt
rights approval, upublisert/publisert aktør og første resultat i faktisk viewport.
[Komprimert søkeflate](../status/evidence/image-usability-2026-11-14/search-form.png),
[første treff](../status/evidence/image-usability-2026-11-14/brave-results.png) og
[bildebytte/drop](../status/evidence/image-usability-2026-11-14/replace-drop.png)
bruker bare syntetisk aktør og egen bildefixture; ingen ny visuell eieraksept.
Full isolert PostgreSQL16-regresjon777 er grønn, inkludert legacy/PUBLIC/image/
safety. Én ny separat online-v3-idempotenstest og migrasjonskontroll inngår
også før levering. Review-/PR-/stagingstatus følger prosjektstatus. Eldre beskrivelser
nedenfor er daterte bevis der denne presiseringen overstyrer no-upscale/tag-never.



### Faktisk stagingevidens 2026-11-14

PR #115 er ordinært merget som `67a95ada57344932a667d6f58b612e66c7fc2a5f`.
Separat kode-review gjaldt base `34870e0965a56a404a5092fecc8d5d889aaf4cbc` og
head `b9539fe69b72898a67f60796927eecd4e92b9859`, uten blokkere.
[Review](https://github.com/fredrik-stack/kreative-norge-crm/pull/115#issuecomment-6884970982),
[PR-CI43646526081](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43646526081)
og [main-CI43647054872](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43647054872)
er grønne,6/6. Full CI-backend har778 tester; lokalt777 +1 separat ny test,
81 frontend/TS/bygg og seks syntetiske bilde-E2E. Ingen migrasjonsdelta.

[Sanitert måling](../status/evidence/image-usability-2026-11-14/checks.json) er
registrert2026-11-14T22:24:59Z, med ekstern HTTPS-kontroll rett etter.
Kjørende API og frontend er begge fra eksakt merge, bygget på tidligere
immutable runtimeimages uten dependencyinstallasjon. API-image er
`sha256:93d307431bad85a9eeccdfc81be9293a36888b70442764fa096ee5c5c027e85d`;
web-image `sha256:52e06706da70c77a4406331d679b5364b67fd891b8871b89e2ddf9dc40eaa7b3`.
DB-container/image, miljø, mounts, operative konfigurasjoner, Docker/Compose,
Nginx, hostbridge og installerte backup-/safetymoduler er bevart. Ingen
migrate/collectstatic, seed eller ny infrastruktur. Bundlefiler bruker
merge-suffiks67a95ad; faktiske HTTPS JS/CSS-bytes/MIME og indexreferanser består.
Hel HTML-hash sammenlignes ikke over CDN som kan injisere markup.

Fersk baseline ble tatt etter varslet skrivepause; tidligere snapshots ble
ikke brukt som autoritet. Alle56 tabellers rader/felt/relasjoner/tidsstempler/
stamps og alle migrasjonsrader er sammenlignet eksakt før/etter. Registrerte
kolonneegenskaper (type/null/default/tekstlengde), constraintdefinisjoner/-validering,
triggerdefinisjoner/-status og `crm_%`-funksjonskropper er også eksakt sammenlignet.
Dette er ikke en full sammenligning av alle indekser, sekvensegenskaper, views,
eiere, grants eller øvrig kolonne-/funksjonsmetadata. Ingen schema-DDL er kjørt.
128 Organizations/157 Persons og26 image review events før/etter. Schema er
fortsatt0040, tom migrasjonsplan og ingen delta i de målte schemakatalogene. Medlemskap0, avtale-/
forvaltnings-/canonical-audit-/overlay-/kopibatchtabeller fortsatt tomme.
Fem tilgangs-/writer-/notatgater er effektivt og varig av; øvrige flagg,
Brave-nøkkel og eksakt eierbinding er uendret. Ingen providerkall eller reelle
profil-/bildewrites, ny approval/complete, notatplan/-kopi eller aktivering.

Lesekontroller omfatter14 tenant-API-lister, seks detaljer, to Admin-lister/
notatskjema og autentisert sessionrespons uten å opprette session. Alle122
publiserte Editor-previews er like PUBLIC:11 asset/111 fallback. Én eksisterende
upublisert privat preview er lesbar for operatøren/no-store og avvist anonymt.
Syv aktørlister bruker tre safety-batcher, maks21 elementer, og ingen single-/
legacykall per kort. Eksakt release-scope tillates og feil tenant avvises.
Eierens search-context inneholder bare aktørens egne tenanttags; syntetisk
nonowner avvises før provider. PUBLIC-katalog og representative eksisterende
asset-/fallbackbytes i alle tre varianter er identiske før/etter.

Eksisterende private originaler, artifacts, historiske releases, media/static og
hele safety-ledgerens bytes/denyhistorikk bevares; READY/cursor37→37 og null nye
hendelser. Pre-backup `kreative-norge-staging-20261114T222239Z` og post-backup
`kreative-norge-staging-20261114T222342Z` har hver full repositoryverifisering og
isolert PostgreSQL16-restore av samme arkiv-ID/dumpchecksum, med0040/constraints/
historikk kontrollert. Ingen live restore, prune/compact eller etterlatte
restorevolumer. Alle tre relevante timere er tilbake aktive/enabled.

Operatørskriptene fikk separat skrivebeskyttet review på SHA-ene i evidensen.
Én falsk stopprisiko ble rettet før bruk: komplette DB-mountdicts sammenlignes
etter sortering, uten å utelate egenskaper. Ingen andre kode-/schemaendringer.
Rollbackbehov oppstod ikke. Eventuell senere API/web-rollback beholder0040,
alle registrerte verdier, historiske bilder og nyere ledger/deny-state.

Skrivepausen er opphevet. Positive bildehandlinger, taggquery og desktoplayout
er bevist med syntetiske lokale tester/CI; stagingkontrollene er lesebaserte og
bruker eksisterende operatør. Ingen ny visuell eieraksept, Bådin-/4/4-bildewrite,
generell UX-/inventarrunde eller produksjonssetting påstås. Private manifests,
operatør-/miljøfiler og logger ligger utenfor Git. Dokumentasjonspublisering
følger egen review/PR/merge/CI og utløser ingen ny deploy.

## Samlet bildebekreftelse og zoom ut – 2026-11-08

**Eierbeslutning:** Hvit bakgrunn når foto zoomes ut; ett bekreftet bilde brukes
for aktøren og følger senere bekreftet offentlig visning. Beslutningen presiserer
eldre krav om to separate UI-avgjørelser. Den endrer ikke aktørens publiserings-
flagg, rettighetskrav, historikk, safety/deny eller krav til frisk autorisasjon.

### Implementert avgrensning

- Fotozoom er10–300 %, standard/reset fortsatt100 %. Klient/server bruker samme
  heltallsgeometri; ved plass utenfor kilden plasseres bildet på hvit flate.
  Komposisjonen skjer ved endelig renditionstørrelse, uten en potensielt enorm
  kildecanvas. Ingen oppskalering. Logo/contain og foto≥100 % beholder tidligere
  oppskrift. Bare foto<100 % bruker `phase3c-pillow-white-frame-v2`; zoom, profil
  og output identifiserer nye immutable nøkler. Eksisterende bytes omskrives ikke.
- Additiv schema0040 utvider kun `image_rset_zoom_range` til0.1–3.0. Default,
  kolonner, relasjoner og alle rader beholdes. Reverse avvises før schemaendring
  hvis en zoom<1 finnes; behold0040 ved API/frontendrollback og bruk fortrinnsvis
  fremoverrettet retting. Ingen automatisk data-apply eller regenerering.
- Editor fjerner «Ta bildet i bruk på PUBLIC» og «Bruk standardbilde i stedet».
  Rettighetscheckbox og kreditering beholdes før «Bekreft og bruk bildet» /
  «Bekreft og erstatt bildet». Ny `image-approval-v2-actor-image` lagres i
  eksisterende immutable ImageReviewEvent. V1-events endres ikke. En eksisterende gyldig release kan vises privat i Editor;
  dette omskriver ikke den gamle godkjenningen.
- Én brukerhandling består av to varige servertrinn: eksisterende POST
  `images/approve/`, deretter POST `images/complete/` med eksakt expected_revision
  og confirmed=true. Første HTTP-request er ferdigcommittet før releasearbeid;
  dette gjelder også streng tenantmodus og bevarer reserverte selection-ID-er
  ved feil i ekstern ledger/filesystem. Ingen ny batchplattform eller bakgrunnsjobb.
- Complete gjenbruker eksisterende låste bruker-/medlemskaps-/tenant-/Organization-
  og selectiongrense, reautorisering og expected revision. Bare eksakt aktiv
  asset-selection med v2-snapshot kan fullføres. Gamle v1-approvals, fallback,
  feil tenant, inaktivt medlemskap og stale revisjon avvises. Global tilgang
  følger eksisterende imagekontrakt; shared/canonical/notatgater aktiveres ikke.
- Samme reserve→immutable binding→materialisering→read-back→activate gjenbrukes.
  Release kan klargjøres selv om aktøren er upublisert. Bare autentisert
  klargjøring og Editor-forhåndsvisning bruker `validated_release_mappings(require_published=False)`;
  ordinær projection og byte-serving bruker fortsatt defaultTrue. Ukjent URL
  gir ikke tilgang. Senere is_published=True gjør samme godkjente release synlig
  uten ny bildeskriving; False sperrer igjen. Ingen profilskriver-hook/signaler.
- Samme eksisterende projector/catalog har en eksplisitt serverstyrt Editor-
  kontekst. For publiserte aktører brukes uendrede PUBLIC-URL-er; upubliserte
  aktører får URL til tenant-/aktør-/revisjonsavgrenset GET `images/active-preview/`.
  Dette lar kort, modal og hero vise bekreftet bilde før offentliggjøring, uten
  en parallell resolver eller per-kort DB-/bridgekall. `editor_preview_image_url`
  i autentisert state oppdaterer kortet straks. PUBLIC-state inneholder aldri
  disse private URL-ene.
- Ny preview-GET krever eksisterende bilderuntime, aktiv DB-bruker og aktivt
  medlemskap med leserett i eksakt tenant (eller eksisterende legacy image-
  superuserunntak), aktiv eksakt selectionrevisjon, samme validerte release og
  frisk safety-/filkontroll. Den er private/no-store og aksepterer aldri en fri
  release-ID, key eller requeststyrt publication-bypass. Anonym, feil tenant,
  inaktiv bruker/medlemskap, gammel revisjon, replacement og deny avvises.
  PUBLIC-serving beholder default published=True, også ved manipulerte queryer.
- Read-only `image_use` er advisory pending/ready, med samme mappingvalidering,
  frisk bridgeautorisasjon for alle tre varianter og filintegritet. Den gir
  aldri et varig grant. Ved delvis/ukjent svar leses frisk state, og brukeren
  kan eksplisitt «Fullfør bildebekreftelsen». Approval eller skriverute replayes
  aldri automatisk. Suksess meldes først etter klargjøring; tidligere godkjenning
  er bevart hvis dette trinnet feiler. Ingen tomt svar tolkes som ready.

Gamle publish/fallback-endepunkter beholdes som kompatibilitetsinnganger, med
uendret autorisasjon og sikkerhetsgrenser; de brukes ikke av ny Editor. Eldre
upubliserte/v1-valg oppgraderes ikke automatisk. Systemfallback ved manglende/
avvist bilde og formell takedown/deny består; fjerning av UI-valget sletter
ikke et bilde, en release eller historikk. Ingen reelle aktørbilder endres.

### Verifisering og bevisgrenser

Målrettet PostgreSQL16-kjøring65 tester (modeller/processing/API) og full
frontend78/TS/bygg samt seks syntetiske bilde-E2E er grønne. Full isolert PostgreSQL16-regresjon776 er nå grønn. Første kjøring hadde én
utdatert zoomassert, som er rettet. Separat review fant at upubliserte Editor-
kort fortsatt viste fallback; privat, scoped forhåndsvisning retter funnet.
Begge brukerreiser består i de seks bilde-E2E. Re-review uten blokkere og grønn
PR-/main-CI, 6/6, er verifisert på endelig head/merge. [Lokal schema-bevaring](../status/evidence/image-confirmation-2026-11-08/local-migration.json)
bekrefter0039→0040, uendrede historiske rader/tidsstempler/nøkler/bytes,
idempotent nytt zoom-ut-sett og blokkert reverse etter bruk.

Syntetisk frontend med mock-API, ikke reelle stagingprofiler:
[hvit50 %-preview](../status/evidence/image-confirmation-2026-11-08/00-zoom-out-white.png),
[én bildebekreftelse](../status/evidence/image-confirmation-2026-11-08/01-one-confirmation.png),
[Editor-kort/modal](../status/evidence/image-confirmation-2026-11-08/03-editor-card-detail.png),
[upublisert aktør med privat Editor-bilde](../status/evidence/image-confirmation-2026-11-08/04-unpublished-editor.png).
Backendtesten bruker reell lokal processing/ledger/delivery og verifiserer404
for tre forberedte bilde-URL-er før publisering,200 etter og404 ved avpublisering,
uten ny release/event ved profilendringen. Tapt aktiveringssvar i streng modus
bevarer godkjent selection og fullføres med samme reservasjon. Negative scope-,
consent-, capability-, deny- og stale-kontroller er dekket. Ingen nye reelle
brukere, bilder, aksepter, medlemskap eller juridiske avtaler opprettes.

### Leveranse- og staginggrense

[PR #113](https://github.com/fredrik-stack/kreative-norge-crm/pull/113) er
ordinært merget som `efba875976564cf181fd8177c268bfce4e632e3c`. Separat review
bandt base `a186c9966801a9d2c8b3f958e28dfa4c894ac6f2` til første head `f072c1d`;
funnet om upubliserte Editor-kort ble rettet og re-reviewet uten blokkere på
`4c98a87206a1dbf63ce0495f875f590b5353e30b`. PR-CI42531766177 og main-CI42532217146
er SUCCESS, 6/6. Runtime-mål og dette reviewede headet har identisk Git-tre.

**Stagingverifisert 2026-11-09 (Europe/Oslo):** Etter varslet eierpause ble fersk
baseline tatt på tidligere runtime2a86bb4/schema0039. Pre-backup/fullverify og
arkivbundet isolert PostgreSQL16-restore bestod før eksplisitt kun0040 med
MigrationExecutor, READ COMMITTED,2s lock-/30s statement-timeout. Ingen seed,
post_migrate eller profil-/bilde-/data-apply. Bare én django_migrations-rad og
zoom-constrainten er ny metadata. Gamle migrasjonsrader, inkludert PK-er, og alle
øvrige rader i56 tabeller, felter, relasjoner, tidsstempler og canonical-stamps er
bevart; medlemskap0→0 og forvaltnings-/avtalehistorikk, canonical-audit, overlays
og kopibatch er fortsatt tomme. Sluttplanen er tom.

Eksakt API/frontend er bygget på eksisterende immutable baser, med uendrede
Python-/webavhengigheter, Docker/Compose, mounts, Nginx, peers, units og øvrig
konfigurasjon. Ingen automatisk migrate/collectstatic ved API-start. Hostbridge
og miljø er byteidentiske; fem tilgangs-/writer-/notatgater er effektivt og varig
av, øvrige flagg og Brave-eierbinding uendret. Frontend JS/CSS har de samme bytes
som kildebygget under suffiks `-efba875`, og bare to indexreferanser er endret.
Workerrettigheter0755/0644, origin og faktiske offentlige HTTPS-bytes/MIME samt
indexreferanser bestod; ingen CDN-konfigurasjon eller purge. Edge-HTML-fullhash
brukes ikke fordi mellomleddet kan injisere script.

Read-only operatørkontroll viste122 publiserte Editor-previews lik PUBLIC:
9 asset /113 fallback. Reell detalj stemte; én allerede eksisterende upublisert
privat preview returnerte200/private-no-store med operatør og403 anonymt. Ingen
reell profil ble endret for å lage et positivt testtilfelle. Syv tenantlister
brukte tre authorize_many-batcher med30 variantkontroller, maksimum15 i én,
uten single-/legacykall per kort. Eksakt scope og eier-/ikke-eiergrense er
verifisert; ingen providerkall, v2-bildegodkjenning eller complete-write ble utført.
API-/session-/Admin-lesing og deaktivert forvaltning, inklusive superusers
read-only medlemskaps-Admin, består. Dette er server-side forced authentication
innen READ ONLY; ingen ny virkelig brukerlogin eller visuell eieraksept påstås.

Alle gamle private/public/delivery-/Django-staticbytes og PUBLIC-katalogens tre
asset-/fallbackvarianter er bevart. Ledgerbytes/deny/historisk state og READY-
read-/anchorcursor33 er uendret; null nye hendelser. ImageReviewEvent er24→24.
Dette er den ferske frysebaselinen, ikke tidligere snapshots av eiers arbeid.
Post-backup/fullverify/isolert restore av samme arkiv, inklusive0040 og eksakt
constraint, bestod. Ingen live-restore, prune/compact eller gjenstående restore-
volumer; installerte backupmoduler er uendret og alle tre timere active/enabled.
Skrivefrysen var omtrent tre minutter og er opphevet; normal redigering kan fortsette.

[Sanitert kontrollkvittering](../status/evidence/image-confirmation-2026-11-08/checks.json)
bevarer kilde-/image-/bundle-/helperidentitet, aggregerte kontroller og pre/post-
arkiv-ID/dumpchecksums. Private data-/miljøfingerprints og operatørfiler ligger
utenfor Git. Runtimeverifikasjonen var lesebasert; positive nye bildereiser og
zoom-ut er testet med syntetiske data lokalt/CI, ikke med reelle stagingprofiler.

Ved senere API/frontendrollback beholdes additiv0040 og alle registrerte verdier.
Ingen schema-/data-/media-/ledger-reverse for å tvinge gammel validering. Ukjent
schema-commitstatus leses før videreføring; migrering replayes ikke blindt.
Fremoverrettet retting foretrekkes. [Den varige eierregelen](../development/WORKFLOW.md#levende-redaksjonelle-stagingdata--eierregel-2026-11-08)
gjelder senere planer, inventarer, shadow og6A–6C-mapping. Dokumentasjonsmerge
utløser ingen ny deploy; ingen neste produktetappe starter automatisk.


## Avgrenset bilderetting – 2026-11-08

**Mandat:** Tre konkrete funn fra eiers brukertest, etter PR #109/#110.
Ingen endring av reelle aktørbilder, massekonvertering, nye medlemmer,
shared-/writer-/notataktivering eller produksjonsdeploy. Eksisterende ADR-007/009
styrer; ingen ny bilderesolver, modell/migrasjon eller generell rettighetsplattform.

### Årsak og implementert kontrakt

1. PUBLIC-status/handling lå foran kandidatvalg og behandling. Hele PUBLIC-
   blokken ligger nå etter processing/preview/rights approval; ingen automatisk
   publisering. Aktiv intern status kan fortsatt sees øverst.
2. Editor-serializeren brukte legacy `get_preview_image_url()`, mens PUBLIC brukte
   PublicImageProjection. Når eksisterende PUBLIC-cutover er på, kommer Editors
   avledede preview fra samme projeksjon og square-URL. Uten release, ved
   unpublished/fallback/deny eller utilgjengelig safety vises systemfallback,
   aldri privat artifact eller legacyomvei. Med cutover av beholdes gammel
   legacykontrakt; legacyfelter/kandidater endres ikke.
3. Panelet oppdaterte bare egen state. Frisk serverprojeksjon oppdaterer nå bare
   `preview_image_url` i Editor-listen, slik at kort/modal/detalj endres straks.
   Tenant/org og komponentgenerasjon avgrenser svaret. Skjemasynk ignorerer bare
   denne avledede feltendringen, og bevarer ulagrede profilfelt/tags.
4. Brave hentet30 treff, appendet gjentatte søk og forhåndslastet alle previews.
   Ett nytt søk erstatter nå bare forrige Brave-sett; øvrige kandidatkilder
   beholdes. Count200 er providerens dokumenterte maksimum uten offset.
   Bare12 resultater vises/previewhentes først; «Vis flere bilder» viser neste12
   fra samme sett uten nytt providerkall. Original hentes først ved valg og
   processing først ved eksplisitt handling. Nytt søk og tomt/uttømt sett merkes.

Synlige opt-in-forslag bruker eksakt navn, ordnavn uten rene talltoken,
logo/profilbilde og lagret sosial profil. Query/fragment fra sosial URL fjernes;
ingen notater/tags/kontakter brukes. Forslaget fyller bare tekstfeltet; eier
sender den synlige, redigerbare queryen med en egen handling. Manuell query
beholdes uendret. Anførselstegn/site: er dokumentert for Brave generelt, men
imagekontrakten lover ikke operatorfiltrering; ingen slik garanti gis i UI.
CountryNO/search_langnb/strict/spellcheckfalse, eksakt eierbinding, no-store,
servernøkkel, signerte30-minutters refs og ingen persistent søkeresultathistorikk
består. Resultatsettet finnes transient i panelet og erstattes ved nytt søk/
aktørskifte. Ingen providerbytte, scraping eller Facebook-tilgangsomgåelse.

### Listeytelse og eksisterende safetygrense

Editor bruker eksisterende projection-prefetch samt prefetch av kategorier og
aktive personers offentlige kontakter. Én og åtte aktører med personkontakter
har samme SQL-antall. Ny smal `authorize_many` pakker inntil24 eksisterende
variantforespørsler i hver16KiB-ramme (åtte assetkort per full batch), med ett
READY-/read-fence per batch. Samme scope-, checksum- og terminalkontroll som
single authorize brukes. Antall bridgeforbindelser er ceil(3×assetkort/24),
ikke tre forbindelser per kort; fallback uten release gir ingen authorizekall.
Svar bindes til rekkefølge/tenant/org/release/variant og én cursor per batch.
Første bridgefeil stopper videre batchkall, så timeout ikke multipliseres.

Projeksjonsbeslutninger gjenbrukes bare i samme serializerrequest. Ukjent/gammel
eller utilgjengelig bridge gir fail-closed fallback uten single-call-retry.
Serving reautoriserer fortsatt hver byteforespørsel; batchsvaret er aldri et
varig grant. Writer-preferred locking, socket/peergrense,16KiB-ramme, ledger/
ankre/deny, schema og mutable operasjoner er uendret. Dette er en nødvendig
transportutvidelse for listeytelsen, ikke en parallell bilderesolver.

### Målrettet sammenligning og tester

[Sanitert Brave-sammenligning](../status/evidence/editor-image-fixes-2026-11-08/brave-comparison.json)
omfatter seks eierautoriserte, sekvensielle READ ONLY-spørringer for testaktøren.
Dagens forslag ga20 treff/2 med navneord i tittel eller sidelenke; ordnavn og
Mo i Rana ga10/5 og første navnematch på plass1. Tre strenge/quoted varianter
ga0, og søk med profilens path alene ga200 uten navnematch. Ingen Facebook-
kildetreff ble funnet. Tallene er en enkel tekstheuristikk, ikke redaksjonell
relevans eller bilderett. Ingen rå treff/URL-er, credentials eller individuelle
profilhashverdier lagres i Git. Testaktørens data/bilder ble ikke endret.
[Providerens bildekontrakt](https://api-dashboard.search.brave.com/api-reference/images/image_search)
og [operatordokumentasjon](https://api-dashboard.search.brave.com/documentation/resources/search-operators)
ble kontrollert2026-11-08. Gjentatt query er ikke en ny resultatside.

Full isolert PostgreSQL16-regresjon bestod765 tester; etterfølgende målrettede
kjøringer55/44 dekker count/forslag, kontakt-prefetch, batchgrenser og fail-fast. Frontend76 tester/build og fem
bilde-E2E er grønne; E2E bekrefter umiddelbar oppdatering av kort/modal uten
refresh, egen PUBLIC-handling nederst og bevarte rettighetsporter. Safety65
tester inkluderer batchgrenser, én health-read, exact scope, deny og stale head;
klienttester avviser feil lengde/rekkefølge/scope/cursor og malformed tillatelse.
Ingen migrasjon er oppdaget. Endelig PR-/main-CI bestod 6/6; main kjørte alle
767 backendtester på PostgreSQL16.

Kort **syntetisk** visuelt grunnlag fra ekte frontend med mock-API:
[PUBLIC-handling nederst](../status/evidence/editor-image-fixes-2026-11-08/01-public-action-last.png),
[publisert bilde](../status/evidence/editor-image-fixes-2026-11-08/02-published-image.png),
[oppdatert Editor-modal](../status/evidence/editor-image-fixes-2026-11-08/03-editor-card-detail.png).
Disse er ikke skjermbilder av eiers reelle aktører eller en ny visuell eieraksept.

### Kontrollert staging og rollback

[PR #111](https://github.com/fredrik-stack/kreative-norge-crm/pull/111) er
ordinært merget som `2a86bb4df23d8aa87c31e70568adfa965bd30bc1`. Separat review
bandt base `c027bbeb56857e0b19cab59447a91709d11953ff` til head
`0fced171f6447ebad140e41f88fad1ca635b4cb4` uten blokkere. PR-CI42525060773 og
main-CI42525639102 er SUCCESS, 6/6. Eksakt API/frontend er stagingverifisert
2026-11-08T21:45Z etter varslet eierpause og fersk baseline.

[Sanitert kontrollkvittering](../status/evidence/editor-image-fixes-2026-11-08/checks.json)
bevarer image-/bundle-/helperidentitet og pre/post-arkiv-ID/dumpchecksums.
API/web er bygget på eksisterende immutable baser, uten install/oppgradering,
automatisk migrate/seed/collectstatic eller miljøendring. Bare hostens
`image_safety/bridge.py` er oppdatert og eksisterende bridge restartet; peers,
units, filrettigheter og konfigurasjon er uendret. Positiv single authorize
og batch med korrekt scope / feil tenant / ukjent release bestod før ny API.
Dette er read-only mot allerede eksisterende offentlig autoriserte data.

Samme READ ONLY-snapshot viste 122 publiserte Editor-previews lik PUBLIC:
4 asset / 118 fallback. En faktisk asset-detalj stemte også. Syv tenantlister
brukte tre authorize_many-kall for 12 variantkontroller, maksimalt seks i én
batch, ingen single-/legacykall. Eierens search-context har nye forslag/count200;
en syntetisk ikke-eier, også superuser, fikk403 før provider. Ingen providerkall
ble utført under deploykontrollene; de seks målrettede sammenligningene ovenfor
var tidligere lesebasert teknisk evidens.

Alle rader i 56 tabeller, relasjoner, tidsstempler, canonical-stamps, schema0039/
tom migrasjonsplan, miljø, DB-container og eksisterende media/static er bevart.
Medlemskap er0→0; avtale-/forvaltningshistorikk, tilgangs-/canonical-audit,
overlays og kopibatch er
fortsatt tomme. Fem tilgangs-/writer-/notatgater er effektivt og varig av; øvrige
flagg og Brave-eierbinding er uendret. PUBLIC-katalog og tre asset-/fallback-
varianters bytes er identiske med fersk prebaseline. Ledgerbytes/deny/historikk
og READY/read-/anchorcursor23 er uendret, null hendelser. Forskjellen fra forrige
leveranses cursor17 skyldes eiers ordinære arbeid før frysen, ikke denne deployen.

Pre/post-backup, full repository verify og arkivbundet isolert PostgreSQL16-
restore, inklusive schema0039, bestod. Ingen prune/compact eller live-DB-restore;
installerte backupmoduler er uendret og ingen restorevolumer står igjen. Alle
tre timere er active/enabled. API/Admin/session-lesing og avslåtte management-
ruter er kontrollert. Nginx-worker kan lese bundlen; ekte offentlig HTTPS
bekrefter JS/CSS-bytes og MIME samt nye indexreferanser. JS/CSS har suffiks
`-2a86bb4`, med uendrede bytes fra kildebygget; bare to HTML-referanser endres.
Dermed gjenbrukes ikke tidligere feilcachede asset-URL-er. Ingen CDN-endring
eller purge; HTML-fullhash sammenlignes ikke på edge som kan injisere script.

**Avvik og bevisgrenser:** Første image-readback antok feilaktig at PUBLIC
utleverer intern ID, og stoppet med KeyError etter bestått bevaringskontroll.
En separat reviewet read-only sluttføring bandt samme ordnede PUBLIC-queryset
innen ett snapshot og fullførte lesebevis/post-checkpoint. Ingen deploy eller
write ble replayet; opprinnelig INCOMPLETE-kvittering og positiv final-result
beholdes privat. UI-rekkefølge/umiddelbar oppdatering er demonstrert i fem lokale
syntetiske bilde-E2E og skjermbildene ovenfor; ingen ny positiv bildewrite eller
visuell eieraksept er forsøkt i staging. Skrivefrysen er opphevet.

Ved senere API-rollback til PR #109 kan den positive, bakoverkompatible additive
bridgelesingen beholdes. Hvis transporten ikke kan verifiseres, må bare gammel
bridgekode gjeninnsettes og positiv single authorize bestå før gammel API åpnes.
Ingen schema-/data-/media-/ledger-reverse. Rollback til eldre kode uten eierbinding
krever fortsatt at Brave tømmes effektivt/persistent først. Dokumentasjonsmerge
deployes ikke; ingen neste produktetappe eller shared-/writer-/notataktivering.


## Editor-bildepublisering og en Brave-konto – kodeleveranse 2026-11-08

**Mandat:** Ferdigstill eksisterende bildevalg→PUBLIC etter ADR-007/008/009.
Prosjekteier er eneste reelle bruker frem til solid v1; ingen kollegatilgang,
streng tenant-/shared-/canonical writer-/notataktivering inngår. Ingen ny
bildearkitektur, massekonvertering av gamle URL-er eller endring av reelle
aktørbilder. Bare syntetiske eller dokumenterte, dedikerte testaktører brukes.

### Verifisert diagnose og brukerreise

Én målrettet staginglesing 2026-11-08 brukte REPEATABLE READ READ ONLY, kontrollert
DB-identitet og eksisterende PublicImageProjection:122 publiserte aktører,
1 asset og121 fallback. Årsakene var114 no_active_selection og7 release_missing;
ingen rapporterte safety-/leveringsavvik i disse projeksjonene.105 publiserte
aktører hadde eldre bildefelt. De overføres ikke automatisk. Totalt fantes10
aktive selections og4 public releases. Dette er daterte aggregater, ikke en
individuell bildevurdering eller ny generell inventarfase.

Det konkrete kodegapet var manglende Editor-/API-handling fra internt godkjent
selection til eksisterende release-tjeneste. Ny, separat «Ta bildet i bruk på
PUBLIC» gjenbruker reserve→immutable DB-binding→materialisering→read-back→activate.
Godkjenning viser eksisterende image-approval-v1-tekst og krever eksplisitt
rettighetsbekreftelse. Eventuell påkrevd kreditering fylles ut før godkjenning.
Søk, processing og approval publiserer aldri bildet som skjult sideeffekt.

Editor viser internt godkjent bilde separat fra PUBLIC-resultatet. Offentlig
preview bruker samme PublicImageProjection som offentlig API/HTML og de tre
square/landscape/share-URL-ene. «Bruk standardbilde i stedet» gjenbruker eksisterende
removal-to-fallback med ny selectionrevisjon og reviewevent. Det er ordinært
bildevalg, ikke formell takedown eller sletting av historikk.

### Serverkontrakt og bevaring

- `POST .../images/approve/` krever JSON `rights_confirmed=true` i tillegg til
  eksisterende signed approval_ref, expected_revision, alt_text og public_credit.
- `POST .../images/publish/` og `POST .../images/fallback/` mottar **bare**
  expected_revision (eksakt ikke-negativt heltall) og confirmed (eksakt true).
  Caller velger aldri selection-ID, release-UUID, checksum eller storagekey.
- Eksakt tenant/Organization, aktiv DB-bruker og tillatt bilderolle kontrolleres.
  I eksisterende modus beholdes plattform-superusers bilderett; ellers kreves
  aktivt eksplisitt writer-medlemskap. Streng modus bruker sin allerede låste
  tenantoperasjon uten global fallback. Ingen nye shared capabilities innføres.
- Bruker/medlemskap holdes FOR SHARE, Organization og aktiv selection låses før
  kontroll av expected_revision.2s lock-/30s statement-timeout; ny vurdering etter
  venting. Upublisert aktør og systemfallback kan ikke asset-publiseres.
- Ny revisjon gir ny immutable release-identitet; retry på samme revisjon bruker
  samme permanente UUID/keys. Stale eller usikkert svar gir kontrollert feil,
  ny statuslesing og manuell retry, aldri automatisk replay eller overskriving.
- Gamle selections, reviewevents, release-aggregater, reservations og media
  beholdes. Gammel selection blir inaktiv ved erstatning; serving/projection
  avviser den. Ordinær fallback utgir seg ikke for permanent ledger-deny.
  Formell release-/checksum-deny og restorevern består uendret og vinner alltid.
- Eksisterende ImageReviewEvent bevarer rights-/krediterings- og approval-actor-
  snapshots. Immutable release og ledger bevarer lifecycle. Publiseringsforsøk
  logger bare actor-/tenant-/objekt-/selection-/revisjon-/releaseidentiteter;
  ingen søk, kilde-URL, notater eller credentials. Ingen ny auditmodell påstås.
- Ingen migrasjon eller endring i profilfelter, publiseringsvalg, tags, kontakter,
  relasjoner, canonical-stamps, assignments eller andre aktive brukerreiser.
  Bilde-API-svar har private/no-store; private bytes får fortsatt ingen publickey.

### Begrenset Brave og manuelt avtalegrunnlag

Eier har2026-11-08 bekreftet personlig API-kundeforhold, egen tidligere
kundeavtaleaksept og ingen særvilkår. Den uttrykkelig navngitte CRM-kontoen er
kontrollert aktiv med eksisterende bilderettigheter; identiteten bindes privat.
Eksisterende nøkkel ble lagt inn via privat kanal; et avgrenset livekall ga
HTTP200/30 kandidater. Dette er teknisk tilgangs-/abonnementsbevis, ikke en ny
juridisk godkjenning. Før innleggingen var nøkkelen tom i runtime og18 kjente
private kopier. Den er nå kun server-side med eksakt eierbinding. Ingen nøkkel,
resultatinnhold eller kontoid publiseres i Git. Ingen CRM-avtaleaksept er opprettet.

[Brave Terms,1. september2026](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service)
definerer End Users som tredjeparter (§1); §4(c) gjelder disse. Med eier som
kunde og eneste bruker anvendes ikke separat tredjepartsavtale med seg selv.
Kundens §3(b)-plikter gjelder fortsatt, inklusive transient behandling av
søkeresultater. Originalbilder krever selvstendige redaksjonelle rettigheter.
[Privacy Notice,3. november2026](https://api-dashboard.search.brave.com/documentation/resources/privacy-notice)
beskriver standard query-retensjon opptil90 dager. Senere kollegatilgang krever
skriftlige brukeravtaler/privacyavklaring og vurdering av juridisk kundeforhold.
Ingen generell samtykke-/avtalemotor bygges nå.

`BRAVE_IMAGE_SEARCH_USER_ID` er ett eksakt positivt DB-user-ID i privat
serverkonfigurasjon; default tom gir ingen tilgang. Ugyldig verdi stopper oppstart.
Bare denne aktive kontoen kan få søkekontekst, kontakte provider og bruke
kortlivede Brave-refs. Ingen gruppe-, staff- eller superuserfallback. API-key
alene gir ingen søketilgang. Tjeneste/API håndhever dette server-side, og Editor
viser serverens tilgjengelighet. Deaktivering eller ny binding avviser gamle
Brave-refs før ny fetch/processing/approval. Rene transporttester bruker den
private provideradapteren; denne er ikke en bruker-/API-inngang.

Parametere NO/nb/strict/spellcheck=false/count30, synlig og redigerbar eksakt query,
opt-in refinements og eksisterende privacy-/rettighetscopy er bevart. Signed refs
har30 minutters TTL. Ingen persistent kandidat-/søkehistorikk eller providerdump;
Brave-eventer lagrer fortsatt ingen providerbilde-/side-URL. Nøkkel blir bare i
godkjent privat serverkonfigurasjon, aldri Git/frontend/logger/chat.

### Tester og kontrollert drift

Syntetisk PostgreSQL16-test følger virkelig API-upload→crop/zoom→rights approval→
reserve/materialisering/anker/activate→PUBLIC API/HTML og alle tre serving-URL-er.
Erstatning, fallback, historie, replay, tapt aktiveringssvar, DB-feil, samtidighet,
bruker-deaktivering, stale/feil scope/rolle og uautorisert Brave er dekket.
Full lokal regresjon bestod759 tester; etterfølgende målrettet kjøring60 tester
og siste utvidede publiseringsintegrasjon11 tester.
Frontend73 tester/build og fem etablerte bilde-E2E-reiser er grønne. Endelig
review/PR/CI-status er verifisert nedenfor. Main-CI bestod763 backendtester.

Staging krever grønn main-CI, pre/post-backup, fullverify og isolert restore,
eksakt API/frontendbundle, bevaring av reelle CRM-rader, media og safety,
og bare uttrykkelig dokumenterte deltas på dedikert testaktør. PUBLIC-releaser
og ledger er irreversible historikk; testaktøren avsluttes upublisert, ikke med
sletting av historikk. Alle fem tilgangs-/writer-/notatgater holdes av. Ved
Brave-credential-/abonnementsavvik stanses bare Brave-aktivering; resten av
bildereisen kan leveres. Ingen produksjonssetting eller automatisk neste fase.


### Faktisk stagingevidens 2026-11-08

PR [#109](https://github.com/fredrik-stack/kreative-norge-crm/pull/109), eksakt
API/frontend-kilde `4c2ca2b88dd51d982956935248445e0a104ed0b5`, er levert.
Separat review/re-review på base `8fb6c7c` → head `bfbb911` hadde ingen blokkere.
PR-CI [42514192844](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/42514192844)
og main-CI [42514894245](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/42514894245)
er SUCCESS6/6. Pinned Playwright1.58.2 bruker nå Ubuntu24.04 i bare E2E-jobben;
ingen dependencyoppgradering eller staginginfrastrukturendring.
[Sanitert evidens](../status/evidence/editor-image-staging-2026-11-08/checks.json)
er målt 2026-11-08T19:45:27Z. Private profiler/fingerprints, manifests,
credentials og rå søkeresultater er ikke publisert.

API-image er `sha256:6e41f92835c6b883b602aeda7d0ad640758126ecd85354bc5f1d30ded40bc867`,
web-image `sha256:fec7d924299688e11402cb29d109697bc4cfea4aea0e47696145b5c9a100bc74`.
API-kilde og frontendbundle er identitetskontrollert; eksisterende immutable
baser bevarer alle dependencies/Nginx. API starter direkte Gunicorn uten
migrate/seed/collectstatic. DB-container,0039 og tom migrasjonsplan er uendret.
Bare Brave-key og eksakt eierbinding er endret i privat persistent miljø.
Fem tenant-/forvaltnings-/shared-/writer-/notatgater er effektivt/varig av.
Brave ga HTTP200/30 kandidater; syntetisk annen superuser ble avvist før provider.
Faktisk runtime-kontekst og eierbinding ble også kontrollert READ ONLY.
Ingen ny real-user-session eller reelle brukere/medlemskap/avtaler er opprettet.

Den eksisterende, eksakt avgrensede syntetiske testaktøren ble midlertidig
publisert og deretter returnert til upublisert tilstand med aktivt standardbilde.
To eide syntetiske PNG-er fulgte ekte upload/crop/zoom/private previews/approval/
release/anker/aktivering, PUBLIC API/HTML og alle tre bytekontrollerte Nginx-URL-er.
Manglende bekreftelse/stale ble avvist; samme revisjon gjenbrukte release-UUID;
erstatning avviste gammel serving-URL. Historikken ble beholdt:2 assets/2 sett/
6 renditions/3 selections/3 reviewevents/2 releaser/6 release-renditions og
14 nye filer. Bare testprofilens timestamp/UUID-stamp og gamle selections status
endres som tilsiktet metadata/historikk; profilens øvrige felt og PUBLIC-valg
ble bevart. Alle øvrige gamle rader i56 tabeller, realprofiler/revisjoner/
notater/tags/relasjoner, gamle media/static og PUBLIC-katalog/eksisterende
bildebytes er bevart. Medlemskap0; avtale-/forvaltnings-/canonical audit,
notatoverlays og kopibatch fortsatt0.

Safety er READY13→17: bare to reserve/activate-par på testreleasene. Eldre
ledgerprefix/states/keys/ankere, checksum-deny og legacyguard er bevart.
Første etterkontroll leste feilaktig bare ledger_events(V1). Bildereisen var
allerede kvittert PASS og ble aldri gjentatt. Separat reviewet V1/V2-readback
bandt avledet prefix til opprinnelig bevart anchor13 og verifisert kjede;
original privat baseline er urørt. Ingen data-/media-/schema-/ledger-reverse.

En ekstra HTTPS-kontroll fant at deploymentarkivets implicit assets-mappe var
0700. Nginx returnerte derfor appskallet for JS/CSS, og feilresponsene ble
cachet eksternt. Separat reviewet **web-only** retting satte mapper0755/filer0644
og ga de to identiske JS/CSS-filene revisionsuffiks; bare to indexreferanser
endres. Faktisk offentlig index peker nå på byte- og Content-Type-verifiserte
HTTPS-filer. Serveradressens HTML-probe fikk Cloudflare403; den faktiske
HTTPS-index-/assetkontrollen ble derfor utført fra eiermaskinen, uten bypass.
Ingen CDN-konfigurasjon/purge, API-/DB-/miljøendring eller ny
bildeprøve. Frontend-E2E/test/build og ekte backendreise er bevisene; Chrome-
interaksjon ble avbrutt av brukeraktivitet, og ny visuell eieraksept påstås ikke.

Pre-backup `kreative-norge-staging-20261108T193053Z` og post-backup
`kreative-norge-staging-20261108T193546Z` bestod fullverify og arkiv-ID-/
dump-checksumbundet isolert PostgreSQL16-restore. Post-restore kontrollerte0039,
tomme tilgangs-/notatregistre og stamps. Ingen prune/compact/live restore;
restorevolumer er ryddet og installerte moduler uendret. Den ferske postporten
ble gjenbrukt før webrettingen, med bevis for helt identiske DB-rader/config/
media/ledger etter rettingen. Alle tre timere er active/enabled.

Prosjekteier kan nå bruke Editor-reisen selv: godkjenn rettigheter/kreditering,
publiser profilen om ønskelig og velg separat «Ta bildet i bruk på PUBLIC».
Brave-treff gir ingen bilderett. Ingen masseredigering er utført. Flere brukere,
ny juridisk kunde/avtaler og fem avslåtte produktgater krever senere egne mandat.
Dokumentasjonsleveransen følger separat review/PR/merge/CI og deployes ikke.


## Streng tenantmodus – stagingverifisert med gaten av, 2026-11-08

PR [#107](https://github.com/fredrik-stack/kreative-norge-crm/pull/107), eksakt
merge/API-kode `276592cf0ad77960dd83187b3e002afcc2edd3ab`, er teknisk
stagingverifisert **2026-11-08 15:48:30 UTC / 16:48:30 CET**.
[Sanitert bevarings- og driftsevidens](../status/evidence/strict-tenant-staging-2026-11-08/checks.json).

Kodeleveransen har separat skrivebeskyttet review/re-review på base
`e10566c7ae20eb92b04eeba9413902ac1f5f53ca` → head
`4669359c33c35540517382197fed51164016a2d2`, uten gjenværende blokkere.
PUBLIC-testfunnet ble rettet til faktisk anonym actors-rute med publisert
syntetisk aktør/bilde/lenke og HTTP200. Lokal PostgreSQL16-regresjon bestod
750 tester; 18 målrettede grensetester og siste skjerpede PUBLIC-test bestod.
PR-CI [42495335446](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/42495335446)
og main-CI [42495870458](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/42495870458)
er SUCCESS6/6; endelig CI-head har752 backendtester og bestått Editor API-smoke.

### Runtime, gater og lesekontroll

Bare API er byttet fra `8cc160e` til `276592c`, med image
`sha256:9f524dec2b106a423e07ab0547d7d7ddbd2ffc48a6d0a71dc347c14ea7485d0e`.
172 relevante kildefiler matcher eksakt Git-arkiv. Eksisterende immutable base
bevarer interpreter/pakker; ingen dependencyinstallasjon eller oppgradering.
API starter direkte Gunicorn, uten migrate/seed/collectstatic. Skjema er fortsatt
0039 med tom migrasjonsplan; ingen schema- eller data-apply er utført.

Frontend/container er identisk med PR #105 / `8cc160e`, image
`sha256:19f408668d9a637083ff2bf3ef303ff3c36b89c48e900f32999690835e9ce169`.
Bundle-, image- og originbytes er bevart. Eksisterende nginxkonfigurasjon er
testet og reloadet etter API-bytte for å fornye upstream-DNS; web er ikke
rekreert. Databasecontainer/image/starttid/restarttall, mounts, miljø,
Docker/Compose, Caddy/prosess/konfigurasjon og media/static er uendret.

Alle fem gater er **effektivt og varig False**: `STRICT_TENANT_ACCESS_ENABLED`,
`ACCESS_MANAGEMENT_ENABLED`, `SHARING_ACCESS_ENABLED`, `CANONICAL_WRITER_ENABLED`
og `TENANT_NOTE_OVERLAYS_ENABLED`. Alle er unset i uendret miljø og bruker
verifisert default False; øvrige featureflagg er bevart. Streng modus er ikke
forsøkt aktivert, heller ikke midlertidig mot reelle data.

Eksisterende autorisert operatør er gjenbrukt i server-side lesekontroller,
innen REPEATABLE READ READ ONLY:14 modellister, seks detaljer, to Admin-lister,
to gamle notatfeltformer og autentisert session består. Disabled management-
context er tom, fem syntetiske negative prober avvises før skrivergrensen under
både SQL-write-avvisning og DB READ ONLY. Medlemskaps-Admin er fortsatt read-only
også for superuser. PUBLIC API/HTML/lenker og seks bilde-/fallbackvarianter er
bevart. Ingen ny login/session, credentialeksport eller generell browser-/UX-runde.

### Bevaring og driftsporter

Full før-/etterkontroll av **alle56 tabeller** viser samme gamle feltverdier,
relasjoner, PK-er, tidsstempler, publiseringsvalg og auth/session/roller.
Schema-/constraint-/trigger-/funksjonsmetadata er uendret; ingen kolonner eller
migrasjonsrader normaliseres bort. Canonical UUID-stamps på128 Organization og
157 Person er bevart. Medlemskap0→0; forvaltnings- og avtalehistorikk,
SharingAccessAudit, CanonicalWriteAudit, overlays og notatkopibatch har fortsatt0 rader.
Ingen individuelle profilhashverdier, UUID-stamps eller rå notater publiseres.

Ferske pre- og postcheckpoints bestod backup, full repository/archive-data verify
og isolert PostgreSQL16-restore. Kvitteringene er bundet til eksakt arkiv-ID og
dumpchecksum, med ny arkividentitetsread-back. Begge restores kontrollerte også
0039-strukturen og tom historikk. Installerte driftsscripts er uendret; private
kopier fjernet prune/compact og skjerpet arkiv-/schemakontroll. Ingen retention-
sletting eller live restore. Restorecontainere og tilhørende volumer er ryddet.

Safety er READY på samme ledger/repository og cursor13; ledgerbytes/historikk,
image-state og deny-state er uendret. Alle tre timere er active/enabled,
backup-/verifyservices er inactive. Separat review av private deploy-/read-back-
/evidensverktøy fant ingen gjenværende blokkere; nginx-reloadfunnet ble rettet
før runtimeendring. Kun godkjent TARGET-binding endret helperen etter review.

**Leveranseskille:** Den strenge grunnmuren er teknisk stagingverifisert med
gaten av. Gammel tilgang er fortsatt aktiv og legacydata autoritative. Ingen
reelle brukere/medlemmer/roller/fullmakter/avtaler/aksepter/tilbakekallinger,
notatkopi/-plan, canonical testwrites eller aktivering er utført. Neste avgrensede
steg krever separat eiergodkjent bruker-/tenant-/rollemapping og oppstartsmandat,
deretter kontrollert medlemskapsetablering og særskilt aktiveringsbeslutning.
Shared/writer/notat krever fortsatt egne porter. Dokumentasjonsmerge deployes ikke.


## Streng legacytenanttilgang – implementasjonskontrakt 2026-11-08

`STRICT_TENANT_ACCESS_ENABLED` er en egen **default False** innstilling, uavhengig
av forvaltnings-, shared-, writer- og notatgatene. Ugyldig konfigurert boolverdi
stopper oppstart; den skal ikke stille gjenåpne gammel rollefallback. Dette er
kodegrunnlag for en senere separat godkjent overgang, ikke aktivert tilgang.
Ingen migrasjon, medlemskap, rolle eller avtale endres av leveransen.

| Flate | Streng modus | Avslått modus |
| --- | --- | --- |
| Session og tenantvalg | Bare aktive, gyldige medlemskap for aktiv DB-bruker; ingen global rolle; Admin-lenke skjult | Eksisterende fallback og medlemsliste bevart |
| Tenant-API: Organization/Person, relasjoner, kontakter, tags | Eksakt aktivt medlemskap; alle fire roller leser, tre redigerer, superadmin/gruppeadmin sletter | Eksisterende policy bevart |
| Import/eksport og alle jobbhandlinger | Superadmin/gruppeadmin/redigerer, også ved GET; jobben må tilhøre URL-tenanten | Eksisterende kontrakt bevart |
| Bilder, kandidater, previews og utvalg | Tenant-API og samme autoriserte operasjon; takedown krever superadmin/gruppeadmin | Eksisterende bilde-/safetykontrakt bevart |
| Django Admin, inklusive User/Group og actions | Hele Admin-namespace er sperret, også for staff/superuser med medlemskap | Dagens Admin uendret, medlemskaps-Admin fortsatt read-only |
| Direkte bilde-/import-/OG-operasjoner | Ingen varig rett fra actor eller jobbens created_by; avvises uten allerede autorisert tenantforespørsel | Eksisterende operatørkall bevart |
| Legacy CLI for reparasjon/backfill/inventar/cleanup/publisering | Eksplisitt sperret; egen scoped operatørkontrakt må godkjennes før bruk i streng runtime | Eksisterende kommandoer bevart |
| PUBLIC og globale kategorier | Uendret PUBLIC; kategorier er global lesetaksonomi, ikke tenantdata | Uendret |
| PR #105 forvaltning/egenaksept og offline utpekning | Egen eksplisitt fullmakt og egen gate; ingen ny medlems-/akseptavhengighet for forvalter | Uendret |

`get_user_tenant_role()` leser aktivstatus fra databasen, ikke et gammelt user-
eller medlemskapsobjekt. Verken Django-grupper, staff eller superuser gir en
streng tenantrolle. Medlemskap i en annen tenant/domain gir ingen tilgang til
målet. Ren legacytenanttilgang krever **ikke** avtaleaksept, SharingDomain-
assignment eller shared capability. Fremtidig shared tilgang beholder alle
krav i ADR-011; et positivt legacytilgangssvar er aldri et shared grant.

### Transaksjonsgrense og direkte operasjoner

Middleware omslutter tenant-API-operasjonen i én transaksjon. Før tilgang gis,
låses aktuell domain (hvis bundet), aktiv bruker, eksakt tenant og aktivt
medlemskap med PostgreSQL FOR SHARE i samme rekkefølge som forvaltningen.
Tenantens domain kontrolleres igjen etter låsing. Låsene varer gjennom hele
operasjonen og hindrer samtidig deaktivering, rolleendring og sletting.
Forespørsel som venter på tilbakekalling, reautoriserer etter ventingen; allerede
godkjent operasjon fullføres før tilbakekallingen kan committe. Neste forespørsel
avvises. 2s lock-/30s statement-timeout; autorisasjonslåsefeil gir sanitert503,
og feilrespons ruller tilbake transaksjonen. Ingen blind automatisk retry.

Bildevalidatorer gjenbruker kun den kortlivede, låste actor/tenant/rolle-grensen.
Actorløse import-, rapport-, OG- og ingestfunksjoner krever samme grense i
streng modus. Jobbens created_by og tidligere positiv policyvurdering er ikke
rettighet. Direkte kall uten slik grense er sperret; lavnivå ORM/SQL, filsystem
og root/DB-administrasjon er privilegerte driftsflater, ikke autoriserte
brukerruter. De kan aldri presenteres som medlemskapssikrede API-er.

Sperrede CLI-er: audit_legacy_image_sources, audit_public_image_projection,
backfill_phone_identity, backfill_legacy_domain, compare_domain_reads,
copy_legacy_tenant_notes, cleanup_image_storage_orphans,
verify_image_storage_persistence, publish_existing_email_contacts,
repair_person_contacts og refresh_organization_previews. Relevante direkte
backfill-, shadow-, ingest-, release- og cleanupinnganger er også sperret eller
krever operasjonsgrensen. `check_public_actor_links` leser bare PUBLIC og
`appoint_access_manager` beholder sin særskilte mandat-/database-/auditkontrakt.
Eksterne safety-ledger-/backup-/restoreverktøy endres ikke eller kobles til
Django-roller; deres privilegerte driftskontrakt består.

### Senere kontrollert oppstart og rollback

1. Prosjekteier godkjenner separat eksakte eksisterende brukere, tenants og
   roller, samt sentrale forvaltere og oppstartsmandat. Ingen mapping utledes
   automatisk fra grupper/superuser; ingen avtaleaksept seedes.
2. Sperr ordinær legacytrafikk/Admin i et kontrollert driftsvindu **før** reelle
   medlemskapsendringer. Etabler fullmakter gjennom eksisterende sporbar,
   separat godkjent utpekning; bruk PR #105s scoped operasjoner med audit.
   Isolert forvaltningsprosess kan ha egen teknisk gate uten å åpne runtime.
3. Kontrollert etablering skjer uten global fallback som alternativ brukerinngang.
   Sett streng modus på alle API-workers før trafikk åpnes; verifiser eksakt
   bruker-/tenant-/rolle-scope og negative forsøk. Forvaltningsgate vurderes
   separat. Shared/writer/notat forblir av inntil egne porter er oppfylt.
4. Før reell overgang kan kode rulles tilbake med alle data/skjema bevart og
   flagget av. **Etter reell tilbakekalling/overgang er flagg av ikke en trygg
   rollback:** gamle grupper/superuser kan gjenopplive tilgang. Behold streng
   kontroll eller steng trafikken til kompatibel kode/deny-state er verifisert.
   Ingen schema-reverse, medlemskapsrekonstruksjon eller gammel snapshotrestore
   skal automatisk gjenåpne tilgang eller gjenopplive slettede private notater.
   Eksisterende safety-ledger, deny-state og historisk image-state består.

Stagingdelen er gjennomført med streng modus effektivt/varig av,0 medlemskap
og øvrige gater av; se datert stagingevidens øverst. Ingen aktivering eller reelle
tester av positive forvaltningsreiser inngikk. Oppstartsprosedyren ovenfor er
fortsatt planlagt og krever separat godkjenning.

### Verifikasjon

Syntetiske PostgreSQL16-tester dekker rolle-/handlingsmatrise, superuser/grupper,
inaktiv/stale bruker, ugyldig/inaktivt medlemskap, feil tenant/domain, neste
forespørsel etter tilbakekalling, alle private routerflater, Admin, direkte
operatør-/serviceforsøk, scopeopprydding, begge låserekkefølger, lock timeout,
uavhengige gater og uendret avslått modus/PUBLIC. Full backendregresjon dekker
import, images, revisjon, audit og safety; faktisk test-/CI-resultat følger PR.


## Stagingverifisering av første tilgangsreise – 2026-11-08

**Gjeldende stagingstatus:** PR #105 / eksakt kode
`8cc160e84162e94c11069e1ab52683496753e71a` er teknisk stagingverifisert med bare
`0039_access_management_journey`. Full read-back etter browserlesingen er datert
**2026-11-08 14:45:07 UTC / 15:45:07 CET**. Kodeleveransens tidligere «ingen staging»
nedenfor gjelder det opprinnelige mandatet; denne særskilt godkjente driftsetappen
overstyrer ikke legacyautoritet eller gir tillatelse til aktivering.
[Sanitert teknisk evidens](../status/evidence/access-journey-staging-2026-11-08/checks.json).

### Eksakt runtime og additivt skjema

- API før: `06e6594`, image
  `sha256:8cf42afc8e15e0377f307119bde69b2c05b5b9d824598c05ec130f19ca2c84b9`.
- API etter: godkjent `8cc160e`, image
  `sha256:b2900af8533a6f51b9699b4825bc4993a7b02a93dfe853a3de410dfb308ba703`.
  170 relevante kildefiler matcher eksakt Git-arkiv. Interpreter/pakker er bevart
  gjennom samme immutable base og kontrollert dependencyfingerprint.
- Frontend før matcher den tidligere godkjente `a49b9d1`-bundlen byte-for-byte.
  Den er reprodusert lokalt med samme eksisterende avhengigheter. Ny frontend er
  bygget fra rent `8cc160e`-arkiv uten npm install/oppgradering, og levert i image
  `sha256:19f408668d9a637083ff2bf3ef303ff3c36b89c48e900f32999690835e9ce169`.
  Index, JS og CSS matcher build, image og origin. Eksisterende nginxbase,
  pakkefingerprint, konfigurasjon og `50x.html` er bevart.
- Bare API/web er gjenskapt. PostgreSQL-containerens identitet, image, starttid,
  restarttall, konfigurasjon og mounts er bevart. Docker/Compose, Caddy/prosess/
  konfigurasjon, miljø, øvrige flagg og media/static er uendret. API starter direkte
  Gunicorn, uten automatisk migrate/collectstatic eller dependencyoppgradering.
- Én pending migrasjon ble verifisert og eksplisitt anvendt via MigrationExecutor:
  bare0039, READ COMMITTED, 2s lock-/30s statement-timeout. Tom sluttplan; ingen
  generell migrate, post_migrate/contenttype-/permissionseed, data-apply eller reverse.

0039 har tre nye tabeller: AccessManagementGrant, AccessManagementGrantRevocation
og MembershipManagementAudit, alle **0 rader**. 17 validerte constraints, fem
aktive triggere og kildeidentisk `crm_management_grant_guard` er kontrollert.
`SharingAgreement.legal_approval_reference` er NOT NULL varchar(200), uten
vedvarende DB-default; den nye kolonnen er kontrollert separat fra gamle data.
Det finnes ingen avtaler eller juridiske referanser. Isolert post-restore
bekrefter den nye strukturen, tom historikk og migrasjonsregistreringen.

### Avslått tilgang og faktiske lesebevis

Alle fire gater er effektivt og varig False:
`ACCESS_MANAGEMENT_ENABLED`, `SHARING_ACCESS_ENABLED`, `CANONICAL_WRITER_ENABLED`
og `TENANT_NOTE_OVERLAYS_ENABLED`. De er unset i uendret environmentfil/container
og bruker verifisert default False. Ingen annen gate er endret.

Eksisterende aktiv operatør fra tidligere autorisert backfill er gjenbrukt i
server-side APIRequestFactory/force_authenticate-/Admin-lesekontroller innen
REPEATABLE READ READ ONLY. 14 tenant-/modellister, seks detaljer, to gamle
Admin-lister, to legacy-notatfeltformer og autentisert sessionlesing bestod.
Ingen ny bruker, login, session eller last_login ble skrevet av kontrollene.

Ny autentisert context gir HTTP200, `enabled=false` og bare tomme lister.
Fem negative forvaltningsprober (én GET og fire POST i viewlaget) med syntetiske
verdier avvises med DISABLED før skrivergrensen. De kjøres under ekstra
SQL-write-avvisning og DB READ ONLY; ingen positiv forvaltningsreise er forsøkt.
De ni shared-capabilityvurderingene gir DISABLED. For eksisterende superuser
avvises add/change/delete på TenantMembership-Admin, mens changelist kan leses.
Nye historikkmodeller er ikke Admin-registrert; gammel Organization-/Person-
Admin og notatfelt består. Ingen canonical writer-funksjon er kalt.

**Faktisk HTTPS/browser:** En ny, senere lukket kontrollfane i eksisterende
Chrome-profil gjenbrukte browserens egen innlogging, uten ny login eller
credentialflytting. Aktører og Personer åpnet, og Tilgang og avtale var skjult i
menyen. Direkte `/access` viste «Tilgangsforvaltning er ikke aktivert».
`/api/auth/access-management/` viste HTTP200 med enabled=false og tomme lister.
Medlemskaps-Admin viste «Select tenant membership to view», uten opprettingsvalg.
Bare GET/navigasjon og synlig UI ble brukt; ingen profilskjema eller positiv
forvaltningshandling ble utført. Brukerens eksisterende faner/utkast er bevart.
Dette er avgrenset teknisk lesebevis, ikke ny generell UX-/visuell eieraksept.

Et forsøk på å eksportere en eksisterende server-session til privat lokal fil
ble avvist av automatisk godkjenningsreview. Eksporten ble ikke utført eller
omgått. Den ubrukte root-only kontrollkopien ble fjernet uten å endre
sessionsdatabasen. Den faktiske browserkontrollen brukte i stedet browserens
allerede eksisterende innlogging. Ingen credential er publisert eller flyttet.

### Bevaring, backup og driftsstatus

Alle gamle feltverdier, relasjoner, PK-er, tidsstempler, publiseringsvalg og
rader i **53 tidligere tabeller** matcher før-/etterkontrollene. Bare ny juridisk
kolonne normaliseres bort i sammenligningen, og bare én0039-migrasjonsrad tillates
som tillegg. Gamle constraints/triggere/funksjoner/kolonnedefinisjoner er bevart.
Canonical-stamps inngår nå fullt i gammel data og er også separat sammenlignet:
128 Organization og157 Person har samme ikke-null UUID-metadata som før0039.
Ingen individuelle profilhashverdier, UUID-verdier eller rå notater publiseres.

Medlemskap er0→0; avtale-/aksept-/revokasjons-/tilgangshistorikk, canonical audit,
begge overlays og notatkopibatch er fortsatt tomme. Auth/session/roller, notater,
tags, import, imagehistorikk og historiske identiteter er bevart. PUBLIC API,
HTML/lenkevalg og seks asset/fallback-bildevarianter er uendret. Source for gammel
rolleoppløsning, views og legacy-/PUBLIC-serializers matcher tidligere kode.

Ferske pre- og postcheckpoints bestod backup, full repository/archive-data verify
og isolert PostgreSQL16-restore. Begge kvitteringer er bundet til forventet arkiv,
eksakt arkiv-ID og dumpchecksum, med ny identitetsread-back. Installerte scripts
er uendret; private kopier fjernet prune/compact og skjerpet arkiv-/schemakontroll
og cleanup. Ingen prune/compact er kjørt. Egne restorecontainere/volumer er borte,
og eksisterende volumsett er bevart. Backup/verify-services er inactive, og
backup-/verify-/safety-health-timere er active/enabled. Safety er READY på samme
ledger/repository/cursor13; ledgerbytes, deny-state og historikk er uendret.

Private buildkontroller ble før schema/runtime rettet for kjent nginx50x.html,
macOS-arkivmetadata og kort/full Docker-ID, inklusive pre-schema recovery.
Kontrollene stoppet uten database-/runtimeendring. Den rene byggefortsettelsen
revaliderte API/kilde/deps/data og bygget bare det ennå ubygde webimaget.
Siste helperversjoner fikk separat skrivebeskyttet review uten blokkere før
stagingmutasjon. Ingen schema-/dataretry eller recovery var nødvendig.
Ved feil etter mulig0039-commit skal gammel skrivbar medlemskaps-Admin aldri
åpnes automatisk; behold additivt skjema og stopp/fens tilgang ved ukjent utfall.

### Sluttpunkt og gjenværende aktivering

Ingen reelle forvaltningsfullmakter, brukere, medlemskap, avtaler, aksepter eller
tilbakekallinger er opprettet/endret. Ingen appoint_access_manager --apply,
notatkopikommando/-plan, canonical testwrites, shared tilgang eller produksjon.
Kilde-PR/main-CI var grønne6/6 før drift; denne etappen gjenbrukte eksisterende
lokale testbevis og etablerte tekniske kontroller. Ingen ny generell testfase.
Dokumentasjonsleveransen følger separat review/PR/ordinær merge/CI og deployes ikke.

Teknisk stagingverifisert kode er fortsatt inaktiv. Legacyfallback og samlet
håndtering av gammel tilgang, reell oppstartsfullmakt, juridisk godkjenning/
aksept, restore-reconciliation, writer-/notat-/assignmentovergang og øvrige
ADR-011-porter gjenstår før faktisk deling. Ingen ny produktetappe er startet.


## Forvaltningsfullmakter og første tilgangsreise – 2026-11-08

**Mandat:** Eiergodkjent presisering i ADR-011 §9a etter main `6843192`.
Lokal implementering, syntetiske PostgreSQL 16-tester, dokumentasjon, separat
review, PR/ordinær merge og main-CI. Ingen staging, reelle medlemmer/avtaler/
aksepter, datakopiering eller aktivering. Dette avløser den tidligere uavklarte
forvaltningsmyndigheten i daterte trinn-8-avsnitt nedenfor; legacyautoritet består.

### Smal forvaltningsgrense

`crm/services/access_management.py` og `crm/access_management_views.py` har to
uavhengige fullmakter i immutable `AccessManagementGrant`. Hver sentral
utpekning binder bruker, handling, eksakt domain, eventuell eksakt tenant,
operatør-ID, mandat, request-UUID og tidspunkt. `AccessManagementGrantRevocation`
er en separat immutable tilbakekalling. Ingen eksisterende rolle, Django-gruppe,
staff eller superuser utsteder eller erstatter disse fullmaktene. En forvalter
kan ikke endre eget medlemskap, egen rolle, utstede nye fullmakter eller delegere
videre. Ingen runtime-API eller Admin registrerer/utsteder grants.

Medlemskapsfullmakt gir liste/endre/opprette medlemskap for eksisterende aktive
kontoer i angitt tenant, inklusive rolle og aktivstatus. En inaktiv målbruker kan
fortsatt få sitt eksisterende medlemskap avsluttet med uendret rolle, men får
ikke nytt medlemskap, ny rolle eller reaktivering. Aktiv forvalter kreves alltid.
Målbrukerens eksakte brukernavn revalideres fra låst rad etter venting; endret
binding gir STALE_TARGET uten write/audit. Ingen nye brukerkontoer,
brukerregistersøk, tenants eller domainbindinger opprettes. Nytt medlemskap krever
`expected_updated_at=null`; eksisterende medlemskap krever eksakt lest
`updated_at`. Stale endringer avvises; uendret replay er no-op bare ved samme
snapshot. Hver faktisk endring og `MembershipManagementAudit` er atomiske.
Auditen lagrer bare actor-/target-/grant-/tenant-/domain-ID, før/etter rolle og
aktivstatus og tidspunkt. Ingen notater, kontakter eller brukerprofiler kopieres.
Django Admins gamle medlemskapsflate er nå skrivebeskyttet, også for superuser;
modellene for nye fullmakter og historikk er ikke Admin-registrert.

Publisering krever egen domainfullmakt, eksplisitt godkjenningsbekreftelse og en
ikke-tom `legal_approval_reference` til faktisk juridisk godkjenning. Referansen
bevares på immutable SharingAgreement; den gir ingen teknisk bruker juridisk
myndighet. Eksakt tekst beholdes uten trimming. Eksisterende monotont stigende
versjon/virkningstid og DB-generert SharingAccessAudit gjenbrukes atomisk.
Serveren kan ikke avgjøre juridisk godkjenningens gyldighet; operatør må kontrollere
beviset. Ingen reell tekst seedes eller publiseres av denne leveransen.

Alle writes har egen outer/durable READ COMMITTED-transaksjon, 2s låse- og
30s statement-timeout. Domain låses før brukere (stigende PK ved flere), så
fullmakt og nødvendig medlemskap. Brukeraktivitet, scope og tilbakekalling
revalueres etter låseventing. Forvaltningsoperasjoner og offline tilbakekalling
serialiseres på samme domain. DB-feil/tapt svar gir fast
`OUTCOME_REQUIRES_READBACK`, uten rå SQL-/feltverdier eller automatisk retry.
Dette beviser ikke rollback ved ukjent commitutfall. Hent ferskt medlemskap,
avtale-/akseptstatus eller oppstartsrecord før nytt forsøk.

### Egen avtale og liten Editor-flate

`/access` gjenbruker Editorens paneler, skjemafelt og knapper. Navigasjonslenken
vises bare når ny forvaltning er aktivert. Brukeren ser gjeldende eksakte tekst
og versjon for egne aktive, gyldige medlemskap, merker selv en tom checkbox og
utfører eksplisitt aksept. Actor utledes bare fra session; request kan ikke velge
annen bruker. Aksept krever ikke allerede akseptert avtale eller shared gate.
Eksisterende DB-trigger avviser en versjon som ble erstattet før INSERT.

Aksept gjelder bruker/domain. Et annet aktivt medlemskap i samme domain kan
bruke samme aksept; det opprettes ingen andre medlemskap av aksept. Ny versjon
krever ny aksept fra effective_at uten grace. Tidligere aksepter vises separat;
egen tilbakekalling er mulig etter medlemskapsopphør, uten å slette historikk.
API-et krever aktiv autentisert bruker; DB-grunnmuren beholder også støtte for
å bevare tilbakekalling etter inaktivering gjennom privilegert drift. Ingen
administrativ tilbakekalling på andres vegne er innført.

Forvalter ser bare tildelte tenants/domains, med enkel medlemskapsliste/skjema
og publiseringsskjema. En gruppeadmin kan senere utpekes eksplisitt gjennom
samme scopede lagring; tenantrollen alene gir ingen slik rett nå.

API-er under `/api/auth/access-management/` (session-auth og CSRF):

- GET roten: egen status, gyldige medlemskap, nåværende tekst, egne aksepter og
  egne fullmaktsscope. Avtalepublisister får i tillegg eksakt publisert tekst og
  metadata i eget tildelt domain for kontroll/read-back. Ingen CRM-profiler eller andre brukeres aksepter.
- GET/POST `domains/<domain>/tenants/<tenant>/memberships/`: scoped medlemskap.
- POST `domains/<domain>/agreements/`: publisering med juridisk referanse.
- POST `domains/<domain>/acceptances/`: eksplisitt egenaksept av eksakt versjon.
- POST `acceptances/<acceptance>/revoke/`: bare egen tilbakekalling, idempotent.

Ingen av disse rutene bruker legacyrollefallback eller gir shared capabilities.
`assess_access()` er uendret og leser de samme faktiske medlems-/akseptradene.
Positive policytester aktiverer shared bare isolert med syntetiske fixtures;
ingen runtimegate endres. Endepunktene returnerer ikke et gjenbrukbart grant.

### Editor ved innlogging og flere kontorer – 26. desember 2026

Når tilgangsforvaltning er aktiv, gir Editor en direkte lenke til
`/access` hvis den innloggede kontoen mangler aksept for den gjeldende
avtalen på aktivt kontor. Avslått forvaltning gir ingen slik lenke og
endrer ingen ordinær Editor-rute.

Én avtale gjelder på tvers av kontorer i samme delingsdomene. Siden viser
kontonavn, aktivt kontor, berørte kontorer, versjon og nøyaktig tekst.
Avvik mellom gjeldende avtaler i samme domene stanser aksept og krever
ny status. Kontorbytte nullstiller avkryssingen. Et annet domene krever
valg av et kontor i det domenet. Forvaltningshandlinger vises separat
når brukeren også er medlem.

Brukeren må selv krysse av og deretter godkjenne. Editor kontrollerer
sesjonskontoen på nytt før innsending. Serveren kontrollerer fortsatt
autorisasjon og versjon. Ved ubekreftet svar må brukeren hente status
før nytt forsøk. Etter en endring eller manuell oppdatering henter Editor
tilgang til profiler, import og steder på nytt for det valgte kontoret.
En registrert aksept alene gir ingen garanti om tilgang til en gitt profil.

Lokale syntetiske prøver i Vitest og Chromium dekker flere kontorer,
innlogging, kontobytte, foreldet versjon, tilbakekalling, medlemsadministrasjon
og publisering. Dette er en klientendring under ADR-011 §9a. Prøvene
registrerer ingen reell avtale, rolle eller aksept.

### Kontrollert oppstart og separat aktivering

`ACCESS_MANAGEMENT_ENABLED=False` er ny fail-closed standard; context gir bare
`enabled=false` og tomme lister når av. Andre operasjoner stopper før dataendring.
Writer/shared/notatgater forblir av. Før senere reell oppstart kreves eget mandat
med operatør, annen navngitt mottaker, eksakt handling og tenant/domain, samt
kontroll av databaseidentitet og juridisk referanse der relevant.

`appoint_access_manager` er bare privilegert offline drift. Det utpeker ikke en
administrator fordi vedkommende er Django-superuser. Operatørens eksisterende
aktive ID er sporbar identitet; kontrollert OS-/DB-tilgang og separat mandat er
det operative autorisasjonsgrunnlaget. Selvutpekning avvises. Ingen slik kommando
er kjørt mot reelle data i denne leveransen.

1. Innhent separat, konkret godkjenning og verifiser miljø/database/backup etter
   etablerte driftsporter. Skriv bare en mandat-ID, aldri hemmeligheter, i referansen.
2. Uten `--apply` skriver kommandoen bare PLAN_ONLY; dette er **ikke** en verifisert
   DB-plan, og ingen forbindelse eller brukersjekk utføres.
3. Ved senere godkjent kjøring: begrens teknisk aktivering til kontrollert prosess,
   angi `--apply --operator-id --user-id --domain-id --action --request-id
   --mandate-reference --expected-database` og `--tenant-id` bare for medlemskap.
   Databasenavnet må matche verifisert forbindelse; navnet alene beviser ikke miljø.
4. Kontroller record-ID og alle scope-/mandatfelter i privat read-back. Samme
   request-UUID med identiske parametere gjenbruker historisk record, mens endret
   innhold avvises. Replay gjenoppliver aldri en tilbakekalt fullmakt.
5. Opphør av fullmakt bruker samme kommando med separat mandat og
   `--revoke-grant-id`, operatør, databasereferanse og `--apply`. Ingen rolle kan
   selv delegere eller utstede fullmakter i runtime.

Medlemskapsopprettelse/rolleendring kan påvirke **dagens legacytilgang**.
`is_active=False` stanser bare ny policy; gammel fallback og medlemslesing ignorerer
fortsatt dette feltet. Før reell aktivering må gamle API-/Admin-/importinnganger
samordnes eller avvises, og opphør må ha en faktisk tilgangsstengingskontrakt.
Aksept oppretter ikke nye CRM-lesere, canonical writes, overlays eller PUBLIC-endring.

### Skjema, rollback og bevisgrenser

Additiv0039 legger til tre tomme tabeller, immutable PostgreSQL-vern og juridisk
referanse med tom default på eksisterende avtaler; ingen seed eller gammel
medlemskaps-/rolle-/dataendring. Eksisterende avtaler endres ikke semantisk.
Reverse stopper ved enhver ny historikk eller juridisk referanse. Etter første
semantiske endring beholdes schema/historikk og det rettes framover. API-rollback
må ikke gjenåpne den gamle skrivbare medlemskaps-Adminen eller miste ny deny-state.

Restore kan ellers gjenopplive medlemskap, fullmakter eller aksepter. Hold ny
forvaltning og shared/writer/notat av etter restore til nyere tilbakekallinger og
tilgangstap er reconciliert fra autoritativt bevis; manglende bevis gir fortsatt
stengt tilgang. Ingen ny ekstern ledger er etablert. Eksisterende image-safety,
deny-state, historiske identiteter og backup-/restoreprosedyrer er uendret.
DB-/ORM-tilgang med driftsprivilegier er ingen brukerautorisasjon; WORM-vern
lover ikke motstand mot privilegert DDL/TRUNCATE eller deaktivering av triggere.


### Lokal verifikasjon

Isolert PostgreSQL 16 og bare syntetiske brukere/medlemskap/avtaler. Full backend
regresjonssuite: 730 grønne før siste read-back-/schemaannotering; senere endringer
er revalidert med 60 grønne målrettede PostgreSQL-tester (23 nye + 37 eksisterende),
inklusive reviewretting for opphør av inaktiv konto og fersk målidentitet. Frontend: 70 tester og TypeScript/produksjonsbygg
grønne. Fire Playwright-reiser bruker syntetiske API-svar, ikke staging eller
ekte avtaler. Desktop-/mobil-/forvalter-/publisistbilder er visuelt kontrollert:
[egenaksept](../status/evidence/access-journey-2026-11-08/member.png),
[mobil](../status/evidence/access-journey-2026-11-08/mobile.png),
[medlemskap](../status/evidence/access-journey-2026-11-08/manager.png),
[publisering](../status/evidence/access-journey-2026-11-08/publisher.png).

Negative tester omfatter selvendring/selvutpekning, global rolle-/superuserbypass,
feil tenant/domain/fullmakt, tilbakekalt fullmakt, inaktiv bruker/medlemskap,
manglende og erstattet aksept, CSRF og forsøk på å velge annen actor. PostgreSQL
samtidighetsprøver dekker reautorisering etter tilbakekalling, stale samtidige
medlemswrites og låsetimeout; auditfeil ruller kildeendring tilbake. Additiv
migrasjon bevarer gammel medlemsstate, seed er tom og reverse stanser ved ny
historikk/juridisk bevis. Separate 64 image-safety-tester er grønne. Ingen rå
notater, reelle persondata eller individuelle profilhashverdier er publisert.

## Stagingverifisering av trinn 9 – 2026-11-08

**STAGING VERIFIED / WRITER INACTIVE** innen uttrykkelig mandat: eksakt PR #103-
API og kun0038, etablerte backup-/restoreporter, uendrede gamle felt og separat
UUID-metadata. Ingen canonical-/legacy-testwrites mot stagingprofiler,
medlemskap/aksepter, notatkopiering/-plan, aktivering eller produksjon. Ingen ny
generell test-/analyse-/UX-etappe. Dokumentasjon leveres med separat
review/PR/ordinær merge/CI og utløser ingen ny deploy.

[Sanitert maskinevidens](../status/evidence/phase6a9-writer-staging-2026-11-08/checks.json)
er kontrollert **2026-11-08 kl.11:26:23 CET** / `10:26:23Z`. Private før-/etter-
radfingeravtrykk, UUID-vektorer, container-/miljømetadata, arkiv-ID-er,
dumpchecksums og driftslogger beholdes operatørbeskyttet utenfor Git. Ingen rå
notater/kontaktdata, individuelle profilhashverdier eller UUID-stamps publiseres.

### Eksakt kode, migrasjon og metadata

- Før: rent stagingrepo/API `d410e8e2e5e4a671edbd755f527d7eb52fe8103a`, image
  `sha256:4a0356cc23af52a96433fa3b7db44c6a3d85d7a7263f12b5a2c962677ba10630`,
  0037 anvendt og52 eksisterende tabeller. Ingen0038-kolonner/audittabell.
  Databaseidentiteten ble kontrollert eksakt og er uendret.
- Etter: rent stagingrepo/API **`06e65947b90483ec242e1cdd657a7835debe60ec`**,
  image **`sha256:8cf42afc8e15e0377f307119bde69b2c05b5b9d824598c05ec130f19ca2c84b9`**.
  Alle165 relevante kildefiler matcher godkjent Git. Image bygger på den gamle
  immutable API-basen med eksakt Git-kilde lagt over; dependencyfingeravtrykk,
  Dockerfile, requirements og Composekontrakt er uendret. Ingen pakke-/infraupgrade.
- Eksakt én pending migrasjon ble verifisert før apply. Bare
  `0038_canonical_writer_foundation` er anvendt, eksplisitt med MigrationExecutor,
  prosessavgrenset READ COMMITTED, lock_timeout2s og statement_timeout30s.
  Ingen generell migrate/post_migrate, seed eller contenttype-/permissionrader.
  Gammel migrasjonshistorikk er bevart med bare én ny0038-rad; sluttplanen er tom.
  Ingen schema-retry, schema-reverse eller API-rollback var nødvendig.
- `CanonicalWriteAudit` er tom. Alle13 constraints er validerte; de tre
  forventede triggerne er enabled. Funksjonskroppen `crm_canonical_core_stamp`
  matcher0038-kilden. Alle tidligere constraints/triggere/funksjoner består.
- Nye profilkolonner har typen uuid og NOT NULL.128 Organization- og157
  Person-rader har gyldige ikke-NULL-stamps. Stamps er separat tillatt metadata,
  ikke nye profilverdier, canonical authority eller handlingsaudit. De ble
  fingeravtrykksfestet ved første read-back etter0038 og er identiske gjennom
  API-start, post-checkpoint og siste fulle bevaringskontroll.

### Bevaring og uendrede legacyreiser

Alle52 tidligere tabeller sammenlignes med private deterministiske
radfingeravtrykk. **Bare canonical_write_stamp utelates på Organization/Person**;
alle gamle felter, NULL/tom/tekst, PK-er, tidsstempler, relasjoner/M2M, publication,
notater/tags, importdata, auth/session/grupper/roller og bildehistorikk er fortsatt
med i sammenligningen. Eksisterende medlemskapsfelt, inklusive is_active,
sammenlignes uendret; medlemskapstall er0→0 og ingen er opprettet/deaktivert.

Frontend/web- og databasecontainer har samme identitet/image/start/restart,
Config/HostConfig og mounts. API-miljø, restartpolicy og mounts, miljøfil,
private originals, renditions, delivery og static er bevart. Ingen import-/
eksportfiler fantes i API-laget før eller etter graceful stopp. Bare API ble
rekreert, direkte med Gunicorn uten migrate/collectstatic. Nginx fikk nødvendig
configtest/reload uten web-recreate. Ingen ny frontend-/database-/Composeleveranse.

Eksisterende aktiv staff/plattformoperatør fra tidligere backfillbevis ble
brukt til etablerte **read-only** backendkontroller:14 tenant-/modell-lister,
6 detaljer,2 Adminlister,2 legacy-notatskjemaer og autentisert session.
RequestFactory/force_authenticate gav ingen ny login/session/last_login eller
rettighet. Ny audit er ikke Adminregistrert, og stamps er skjult i Admin/API/
PUBLIC-serializers. PUBLIC-katalog, HTML og HTTP-grenser svarte som forventet;
hele PUBLIC-API-responsen og seks representative asset-/fallback-varianter har
uendrede bytes. Dette er teknisk lesebevis, ingen ny browser-/UX-/eieraksept.

**Legacywrite-kompatibilitetens bevisgrense:** Det er ikke utført write-smoke mot
reelle stagingprofiler eller kalt noen canonical writerfunksjon, heller ikke
som et gate-off-forsøk. Grunnlaget er PR #103s allerede grønne syntetiske
PostgreSQL16.14-tester og CI, kombinert med eksakt kilde-/trigger-readback og
staginglesing. Lokal fullregresjon710 bestod før siste avgrensede feilkontrakt-
retting;23 relevante tester etter rettingen og64 separate safety-tester er
grønne. PR-CI42469037763/main-CI42469412699 var SUCCESS6/6 på godkjent kode.
Ingen ny generell testetappe er gjennomført for stagingmandatet.

Gamle permissions/views/urls/serializers har ingen kildedelta. Den tilsiktede
DB-endringen er bare vedlikehold av metadata når legacy endrer writerens smale
core-felt eller aktørens publication; den oppretter ingen audit og endrer ikke
gamle feltverdier/normaliseringer. Legacy API/Editor/Admin/import er fortsatt
autoritative. Nye triggeres konkrete write-/ABA-/rollbacksemantikk er testet
lokalt, ikke utøvd mot stagingdata. Samlet writer-/rolle-/autoritetsovergang
før aktivering gjenstår etter kontrakten nedenfor.

### Gates, backup, restore og driftsstatus

`CANONICAL_WRITER_ENABLED`, `SHARING_ACCESS_ENABLED` og
`TENANT_NOTE_OVERLAYS_ENABLED` er effektive/varige False. Alle tre er unset i
uendret `.env.staging` og containerkonfigurasjon og bruker False-default.
Ni shared-capabilityvurderinger returnerer DISABLED. Ny canonical audit,
SharingAgreement/Acceptance/Revocation/AccessAudit, begge notatoverlays og
kopibatchregisteret har0 rader. Ingen avtale, aksept, notatkopi/-plan eller
aktivering er opprettet/kjørt.

Graceful API-stopp gav kontrollert skrivefrys. Fersk pre- og post-backup,
full Borg repository-/archive-data-verifikasjon og arkivbundet isolert
PostgreSQL16-restore bestod. Begge receipts er bundet til eksakt arkiv-ID og
dumpchecksum og arkividentitetene er lest tilbake etterpå. Post-restore
bekrefter0038, tom audit/avtalehistorikk/overlays/batch,13 constraints/tre triggere
og begge profilkolonner som uuid/NOT NULL med null manglende stamps.
Dette inkluderer ingen testwrites eller gjenoppretting til live DB.

Installerte backupskript er byteuendret. Private operatørkopier brukte etablerte
arkivbindinger og ingen prune/compact. Egne restorecontainere inklusive anonyme
volumer er fjernet, og volumsettet er bevart. Backup-, verify- og safety-health-
timere er active/enabled; backup-/verify-services er inactive i sluttkontrollen.
Safety forblir READY med samme ledger-/repositoryidentitet og
event/read/anchor-cursor13; ledgerfil og historikk er byteuendret. Ingen deny-
write eller reassosiering av historisk image-state.

De tre muterende/lesende operatørhelperne fikk separat skrivebeskyttet statisk
review før driftsmutasjon, bundet til hashene i JSON. En variabelkollisjon i
stamp-leseskriptet ble rettet før schema/runtime ble endret; DB-identiteten
sammenlignes også eksplisitt mot førbeviset. Ingen blokkere stod igjen på
endelige hashes. Sluttmålingen viser faktisk stagingbevis fra gjennomfører;
revieweren kjørte ikke SSH/DB eller leste private metadata.

Ved et eventuelt API-rollback skulle gammel API gjenopprettes med0038 og alle
data beholdt; ingen destruktiv schema-reverse eller live restore var del av
sekvensen. Ingen slik rollback ble nødvendig. Fullført stagingverifisering er
ikke shared-aktivering, ferdigmelding av hele trinn7/8/9/6A eller tillatelse til
neste produktetappe, reell notatkopiering eller produksjon.


## ADR-011 trinn 9 – inaktiv canonical writer, 2026-11-08

**Mandat:** Én liten, additiv implementeringsleveranse etter `8283431`, med lokal
isolert PostgreSQL16 og syntetiske data, dokumentasjon, commit/push/draft PR,
separat review/re-review, ordinær merge ved grønn CI og kontroll av main-CI.
Ingen stagingdeploy/schema-apply, reelle medlemskap/avtaler/aksepter,
notatkopiering, shared-aktivering eller produksjon. Godkjent ADR-011 §5/9 og
migreringstrinn9 er arkitekturgrunnlaget; ingen ny generell rettighetsplattform.

### Begrenset feltkontrakt og innganger

`crm/services/canonical_writer.py` har to interne innganger: `get_revision()` og
`write_core(expected_revision, values, ...)`. Bare eksisterende canonical core:

| Objekt | Tillatt patch | Utenfor kontrakten |
| --- | --- | --- |
| Organization | `name`, `description` | Alle andre felt, inklusive kontakt, org.nr., bilde, sted og publication |
| Person | `full_name` | Alle andre felt, inklusive tittel/kontakt/sted og relasjoner |

Modellenes gjeldende type, lengde, blank/null og validering gjenbrukes uten
trimming eller normalisering. Description bevarer NULL/tom streng/whitespace/
tekst. Navn er strenger med modellens påkrevde verdi og maks255. Patchen må ha
minst én faktisk endring; ukjente felt, ugyldige verdier og no-op avvises før
oppdatering/audit. Ingen generell serializer-/feltmotor eller importsammenfletting.
Organisasjonsnummer/telefon normaliseres ikke som sideeffekt. Importkonflikter
og typed review inngår ikke her; dagens importruter består.

Handling må eksplisitt være `EDIT_SHARED_CORE` eller `EDIT_PUBLISHED_CORE`.
En publisert Organization avvises med vanlig core-capability, også etter venting
på en samtidig publiseringsendring. PUBLISH-capability gir ikke core-write.
Person har ingen global published-state og kan ikke bruke published-core-action.
Ingen publiseringsflagg, notater, tags, kontakter, relasjoner, steder, bilder
eller assignments skrives. Eksisterende PUBLIC-lesing er autoritativ; en senere
UI-/writeraktivering må vise den delte/offentlige effekten av core-endringer.

Ingen aktive ruter importerer eller kaller tjenesten. Ny auditmodell er ikke
Adminregistrert. Ny stamp er skjult i Admin og eksisterende API/PUBLIC-serializers.
Det finnes ingen snapshot-/write-API eller ny Editor-/Import-UX.

### Atomisk autorisasjon og samtidighet

Begge fail-closed gates må være True: `CANONICAL_WRITER_ENABLED` og
`SHARING_ACCESS_ENABLED`; begge default False. Gaten sjekkes ved inngang og
før oppdatering. Caller må binde user-ID og aktiv tenant til autentisert request;
caller-supplied AccessDecision/grant aksepteres aldri. Staging har fortsatt0
medlemskap; tjenesten lager ingen brukere, roller, medlemskap eller aksepter.

Tjenesten krever PostgreSQL og egen ytterste durable transaksjon, med autocommit
på ved kall. Nestet/manuelt åpen callertransaksjon avvises. Inne i grensen settes
READ COMMITTED eksplisitt, lock_timeout2s og statement_timeout30s. Ingen check
før lås anses som autorisasjonsbevis.

Låserekkefølge: SharingDomain FOR UPDATE → bruker FOR UPDATE → tenant FOR SHARE →
TenantMembership FOR UPDATE → profil FOR UPDATE → eksakt assignment FOR UPDATE.
Domain/bruker følger avtale-/aksept-/revokasjonstriggernes orden. Tenant SHARE er
kompatibel med legacyprofilvernets SHARE. Dette låser også relevante endringer
av brukerstatus, medlemsrolle/-aktivitet, scope og publisering. Tilgang vurderes
**på nytt etter venting** med trinn8-policyen: aktiv bruker, eksplisitt aktivt
medlemskap, eksakt domain, gjeldende ikke-tilbakekalt aksept, relevant capability
og egen eksakt objektassignment. Ingen global gruppe- eller superuserfallback.

Revokasjon/ny avtaleversjon følger samme domainlås; medlems-/brukerendringer
konflikter med sine radlåser. En allerede committet endring leses ferskt etter
venting; en senere konkurrerende endring må vente til writerens commit. En
framtidig avtales effective_at kan passere uten radendring: derfor kontrollerer
selve UPDATE-statementet også gjeldende agreement ved sitt statement_timestamp.
Ingen skjult grace fra tidligere policyvurdering. Audit får samme tidspunkt som
oppdateringen. PostgreSQL-låsene gir serialisert rekkefølge, ikke tilbakevirkende
annullering av en allerede autorisert og committet handling.

Database-/InterfaceError, inklusive lock timeout/deadlock/connectionfeil,
sanitiseres til fast feilkode uten rå radverdier/serverdetaljer eller blind retry. Ved tapt
COMMIT-svar kan utfallet være ukjent; koden returnerer
`WRITE_OUTCOME_REQUIRES_READBACK`, ikke et løfte om rollback eller idempotent
replay. Caller må hente fersk tilstand/audit og avklare utfallet før nytt forsøk.
Ingen generell batch-/idempotensplattform er innført.

### Expected revision og eksplisitt legacygrense

`Revision` binder entity_type, PK og SharingDomain til to verdier:

- **Canonical counter:** maks immutable audit-revisjon for objektet, startet på0.
  Økes med nøyaktig1 ved hver vellykket servicewrite. Telleren er aldri en
  komplett legacy-/profilrevisjon eller en autorisasjon.
- **UUID-stamp:** DB-generert endringsmarkør for akkurat dette feltsettet og
  Organization.is_published. Gamle ORM/save/update/bulk og direkte SQL som endrer
  disse verdiene fornyer stamp, også ved endring→tilbake til samme verdi (ABA).
  En gammel ORM-instans kan ikke sette stamp tilbake; andre feltoppdateringer
  beholder gjeldende DB-stamp. Stamp er metadata, ikke audithistorikk.

Eksakt kombinasjon må fortsatt matche under profillås. Feil scope, foreldet
counter/stamp eller publiseringskontekst gir ingen delvis lagring. To samtidige
writers med samme snapshot kan ikke begge committe. Canonical core-patch,
updated_at, DB-stamp og immutable audit commit/rollback samlet; en auditfeil
ruller også profil/stamp/tid tilbake. Audit inneholder actor, tenant, assignment,
domain, agreement, objekttype/-ID, handling, tidspunkt, forrige/neste revisjon,
stamp og endrede **feltnavn**. Ingen navn/beskrivelse, private notater, rå kontakt-
eller andre feltverdier lagres i audit eller logges av tjenesten.

UUID-metadata legges til i0038 og triggerne vedlikeholder den også når writer er
av. Dette er den nødvendige stale-garantien mot fortsatt aktive legacywrites,
ikke aktivering av delt redigering. Alle tidligere feltverdier og gamle
normaliserings-/publiserings-/slette-/import-/image-/safetykontrakter består.
Tjenestens SQL-patch endrer bare de eksplisitte feltene og updated_at; den kjører
ikke Model.save-sideeffekter for felter utenfor kontrakten.

**Bevisgrense:** Private felt, tags/M2M, kontakter, relasjoner, sted, bilder,
andre core-felt, authoritets-/rollehistorikk og urelaterte writes inngår ikke i
stamp/teller. De valgte feltene overskriver aldri disse dataene. En positiv
snapshotvurdering er ingen grant; reautorisering kreves alltid. DB-/ORM-tilgang
er privilegert drift og kan omgå application-writer; denne leveransen lover ikke
sikkerhet mot DB-administrator som deaktiverer triggere, forfalsker audit eller
bruker DDL/TRUNCATE. Ingen slik adgang gis til sluttbrukere.

### Migrasjon, rollback og senere aktivering

0038 legger bare til metadatafeltene, auditens tomme tabell/constraints og smale
triggere; ingen legacyfelt eller reelle avtaler/medlemskap/data flyttes. Additiv
API-kode kan rulles tilbake med nytt schema beholdt. Reverse tillates bare uten
canonical audit og med READ COMMITTED/profil- og auditlåser; før semantisk bruk
kan schema testes reverse/forward uten tap av gamle felt. Etter første write
bevares audit, profil, assignments og avtaler; slå av writer og rett framover.

Restore/rollback kan ikke gjenbruke gamle snapshots som godkjente grants eller
la gammel DB overstyre nyere tilbakekalling/deny. Writers holdes av, aksept- og
tilgangstap reconcileres og ferske revisionsnapshots kreves før senere åpning.
Bildeledger/deny og historisk image-state beholdes etter ADR-009; ingen ny ekstern
canonical-ledger eller restoregaranti utenfor eksisterende kontrakt er påstått.

Før faktisk shared redigering må alle gamle skrivbare innganger overføres
samlet: API, Editor, Admin, import og privilegerte ORM/SQL-jobber skal bruke samme
handlingsautorisasjon/revision/audit eller være eksplisitt stengt. Legacyfallback
må da være fjernet/avgrenset fra de aktiverte reisene. UI må beskrive delt og
PUBLIC-effekt; nye felt utover første kontrakt trenger eksplisitt scope og
stale-/auditdekning. Nåværende smale trigger er **ikke** en slik samlet cutover.
Avtale-/akseptflyt, reelle medlemskap/rollemapping, privat notatovergang,
image-home, tags og øvrige ADR-011-porter gjenstår. Denne leveransen aktiverer
eller ferdigmelder ikke hele trinn7/8/9/6A.

### Lokal validering

Syntetisk PostgreSQL16 dekker positive Organization-/Personpatcher, nøyaktige
verdier og begrenset audit, gate-off, feil tenant/domain/assignment, inaktiv
bruker/medlemskap, reader/superuser-/gruppeavvisning, manglende/tilbakekalt aksept,
publisert actor-capability, stale snapshots, legacy-API/ORM/SQL/ABA og uendret
counter for gamle writes. Separate forbindelser tester samtidige writes,
medlems-/brukerendring, revokasjon i begge rekkefølger, legacyendring under venting,
lock timeout og effective_at som passeres mellom policy og UPDATE. Python- og
reell DB-auditfeil ruller tilbake profilen; DB-/forbindelsesfeil sanitiseres både
før og inne i transaksjonen. Audit er immutable i ORM/SQL.
Migrasjonstest bevarer alle gamle felt gjennom forward/reverse/forward og
stopper reverse ved audit. To eldre migrasjonstestoppsett er tilpasset den nye metadata-kolonnen og
gjenoppretting av gjeldende migrasjonsleaf; gamle felter kontrolleres fortsatt
eksakt. Modell-/migrasjons-
samsvar og separat image-safety-regresjon inngår. Faktisk siste test/review/CI
publiseres i PR-en; ingen nye staging-/browser-/eierbevis er påstått.


## Stagingverifisering av trinn 8 – 2026-11-07

**STAGING VERIFIED, INACTIVE** innen det uttrykkelige mandatet: lever eksakt API
fra PR #101 og bare0037, med pre/post-backup, fullverify/isolert restore og
bevaring av eksisterende drift. Ingen avtale-/akseptopprettelse, medlemskaps-
deaktivering, shared-aktivering, canonical writer, notatkopi/-plan eller
produksjonssetting. Dokumentasjonsleveransen følger separat review/PR/ordinær
merge/CI; dokumentasjonsmerge deployes ikke. Dette er en senere bestilt
driftsvidereføring av den opprinnelige kodeleveransen nedenfor.

[Sanitert maskinevidens](../status/evidence/phase6a8-access-staging-2026-11-07/checks.json)
er kontrollert `2026-11-07T22:59:01Z` / **23:59:01 CET**. Private før-/etter-
fingeravtrykk, metadata, driftslogger og eksakte arkiv-/dumpkvitteringer beholdes
operatørbeskyttet utenfor Git. Ingen rå notater, personverdier, individuelle
profilhashverdier, credentials eller private manifest publiseres.

### Faktisk kode, skjema og inaktiv tilgang

- Før: rent stagingrepo/API `48ac5976bb6cf396b12335e8a108370f3b57af8d`, image
  `sha256:b9e76c4b0d3686f2462d27e259fd2a2a403264d98fe002dec5d0f559f3b119c1`,
  0036 anvendt, ingen0037-tabeller, 48 eksisterende DB-tabeller. Databaseidentitet
  ble kontrollert eksakt og var uendret gjennom hele etappen.
- Etter: rent stagingrepo/API **`d410e8e2e5e4a671edbd755f527d7eb52fe8103a`**,
  image **`sha256:4a0356cc23af52a96433fa3b7db44c6a3d85d7a7263f12b5a2c962677ba10630`**.
  Alle162 relevante kildefiler matcher Git. Image bygger på den tidligere
  immutable API-basen med eksakt Git-kilde lagt over; dependencyfingeravtrykk,
  Dockerfile, requirements og Composekontrakt er uendret. Ingen pip-/infraupgrade.
- Eksakt én pending migrasjon ble verifisert før apply. Bare
  `0037_sharing_access_foundation` ble anvendt med eksplisitt MigrationExecutor,
  prosessavgrenset READ COMMITTED, lock_timeout2s og statement_timeout30s.
  Ingen generell migrate/post_migrate, contenttypes/permissions/seed eller retry.
  Ny migrasjonsrad er eneste tillegg til `django_migrations`; gammel historikk
  er bevart. Sluttplanen er tom. Ingen schema-reverse eller API-rollback var nødvendig.
- `SharingAgreement`, `SharingAgreementAcceptance`, `SharingAgreementRevocation`
  og `SharingAccessAudit` har **0 rader hver**. Alle22 constraints er validerte,
  alle11 forventede triggere er enabled, og alle fire funksjonskropper matcher
  den godkjente migrasjonen. Eksisterende schema-/assignment-/overlayvern består.
- `TenantMembership.is_active` finnes som NOT NULL. Det var **0 medlemskap før
  og etter**. Ingen medlemskap er opprettet, deaktivert eller remappet. Kravet
  om True på eksisterende rader har dermed ingen reelle rader i staging; lokal
  syntetisk migrasjonstest i PR #101 dekker den befolkede tilstanden. Dette er
  ikke bevis for at virkelige brukere har ADR-011-medlemskap.
- `SHARING_ACCESS_ENABLED=False` og `TENANT_NOTE_OVERLAYS_ENABLED=False` er
  effektive og varige. Begge er unset i uendret `.env.staging` og bruker
  fail-closed False-default; de er heller ikke aktivert i containerens miljø.
  Alle ni nye capabilityvurderinger returnerer DISABLED. Ingen nye funksjonelle
  shared lesere/skrivere eller Adminmodeller er tilgjengelige. Medlemskapets
  nye active-felt er skjult i eksisterende Adminskjema.
- Begge notatoverlays og kopibatchregisteret har0 rader. Ingen kopikommando,
  kopiplan eller reell notat-/avtale-/aksept-/revokasjons-/audithendelse er kjørt/opprettet.

### Bevaring og teknisk lesebevis

Alle48 tidligere tabeller er sammenlignet med private, deterministiske
radfingeravtrykk, inklusive PK-er, tidsstempler, auth/session/grupper/rettigheter,
M2M, notater/tags, import, bildehistorikk og publication. Medlemskap sammenlignes
uten den ene nye active-kolonnen; alle tidligere felt er bevart. Det nye
skjemaet og én migrasjonsregistrering er de eneste DB-deltaene.

Frontend/web- og DB-container har samme identitet, image, start/restart,
Config/HostConfig og mounts. API-miljø/mounts/restartpolicy, miljøfil,
private originals, renditions, delivery og static er bevart. Ingen import-/
eksportfiler fantes i API-laget ved førkontroll eller etter graceful stopp.
Bare API ble rekreert, direkte med Gunicorn uten migrate/collectstatic;
nginx fikk nødvendig configtest/reload, uten web-recreate. Ingen ny Compose-/
Docker-/database-/frontendleveranse.

Eksisterende aktiv staff/plattformoperatør, tidligere dokumentert i backfill-
batch, ble gjenbrukt for teknisk **read-only** backendlesing:14 tenant-/modell-
lister,6 tilgjengelige detaljer,2 Adminlister,2 legacy-notatskjemaer og autentisert
session. Ingen konto, medlemskap, rettighet, login, session eller last_login ble
skrevet. Dette er RequestFactory/force_authenticate-bevis, ikke ny ekte
browserlogin/UX-runde eller manuell eieraksept. Legacy permissions/views/serializers/
ruter har ingen kildedelta og bruker fortsatt eksisterende rollefallback.

PUBLIC-katalog, HTML, frontend og HTTP-grenser svarte som forventet. Hele PUBLIC-
API-responsen og seks representative asset-/fallback-varianter har uendrede
bytes; PUBLIC/legacytags og image-/denyhistorikk er ikke lagt om. Safety forble
READY med samme ledger-/repositoryidentitet og event/read/anchor-cursor13;
ledgerfil og historikk er byteuendret. Ingen ledgerwrite, reassosiering eller
ny offentlig tilgang.

### Backup, driftsvindu og kontrollgrunnlag

Skrivefrys ble gjennomført ved graceful API-stopp. Backup-/verify-timere var
midlertidig pausede; ingen backupservice løp samtidig. Fersk pre- og post-backup,
full Borg repository-/archive-data-verifikasjon og isolert PostgreSQL16-restore
bestod. Hvert restorebevis er bundet til forventet arkiv, eksakt arkiv-ID og
dumpchecksum; begge arkividentiteter er lest tilbake etterpå. Post-restore
bekreftet0037, fire tomme historikktabeller,22 validerte constraints,11 aktive
triggere, null inaktive medlemskap og fortsatt tomme note-/batchtabeller.

Installerte backupskript er uendret. Private kopier fulgte eksisterende
kontrollert prosedyre uten prune/compact, med arkivbinding og eksplisitt cleanup
av isolerte restorecontainere inklusive anonyme volumer. Volumsettet er bevart;
ingen restorecontainere står igjen. Backup-, verify- og safety-health-timere er
active/enabled; backup-/verify-services er inactive i sluttkontrollen.

Operatørskriptene fikk separat skrivebeskyttet statisk review før driftsmutasjon,
bundet til de tre helperhashene i JSON-evidensen, uten blokkerende funn.
En innledende **read-only** target-image-kontroll forsøkte SessionView før den
nye is_active-kolonnen fantes. Kontrollskriptet ble rettet før schema/runtime-
endring: pending-mode verifiserer identitet/plan/data/flags/struktur, mens
før-/etter-runtime gir lesebeviset. Samme bygde image ble revalidert uten nybuild;
ingen migrasjon, backup eller datahandling måtte gjentas som følge av dette.

### Gjenstående tilgangs- og autoritetsovergang

Ingen teknisk drifts-/restoreblokker står igjen for en **separat bestilt**
trinn9-leveranse. Det er ikke en godkjenning av shared writes. Før virkelig
bruk kreves eksplisitte aktive medlemskap/rollemapping, gjeldende juridisk
avtaletekst og autorisert aksept-/tilbakekallingsflyt. Ingen tilgang kan åpnes på
dagens tomme medlemskaps-/akseptgrunnlag.

Canonical writer skal fortsatt leveres med atomisk reautorisering, expected
revision/stale-kontroll og handlingsaudit. Gamle API-/Editor-/Admin-/import-/ORM-
innganger må overføres samlet før autoritetsovergang, slik at legacyfallback
eller gammel writer ikke omgår kontrakten. Image-home, tags, PUBLIC og øvrige
ADR-011-porter består. Reell notatkopiering utsettes til nødvendig tilgangs-/
writergrunnlag, med fersk plan og separat godkjenning. Ingen ny notatinventar-,
diagnose- eller reparasjonsrunde er utført. Trinn7 og hele trinn8/6A er fortsatt åpne.


**Visuell rettingsrunde 2, 25.10.2026:** Slett aktør er gjenopprettet i Editor med
eksisterende superadmin/gruppeadmin, eksplisitt confirm og serverens tenant-/
DELETE-beskyttelse. Tildelt/beskyttet profil gir fortsatt 409 og beholdes. Ingen
ny rolle eller livssyklus; redigerer kan ikke slette. Se [UI-6 §11](../features/UI_6_FELLES_SPEC.md#11-andre-visuelle-retting-av-pr-92--2026-10-25).

## Editor-brukerpanel – avgrenset kodeleveranse 2026-10-25

Session/Login leverer navn fra eksisterende navnefelt med username-fallback og
`can_access_admin = is_active and is_staff`, som dagens standard Django-admin.
Tenantens superadmin/gruppeadmin innebærer ingen adminadgang. Plattform-
superbruker og aktiv tenantrolle vises separat; kontorvalget viser bare dagens
autoriserte tenantliste, uten påstått hjemmekontor. Admin-lenken går til `/admin/`;
ingen ny administrasjonsflate eller tilgang er opprettet. Backend håndhever
fortsatt alle rettigheter. Lagret kontakt kan bare fjernes med eksisterende
sletterettigheter; nye lokale rader krever ingen DELETE. Ingen 6A-/6B-endring.
Kode på PR #92 er ikke deployet av denne rettingsrunden.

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

**Status:** delvis implementert, detaljkartlegging gjenstår

Roller i `TenantMembership`:

- superadmin
- gruppeadmin
- redigerer
- leser

Foreløpig tilgang:

- lese: alle roller
- opprette og redigere: superadmin, gruppeadmin og redigerer
- slette: superadmin og gruppeadmin
- import/eksport: superadmin, gruppeadmin og redigerer

Systemet bruker Django session-auth og CSRF. Dagens kombinasjon av tenant-
medlemskap, globale Django-grupper og Django-superuser beskriver nåtilstanden;
den godkjente hardeningen for shared tilgang beskrives nedenfor.

## 6A.1-skjemaavgrensning 2026-10-13

6A.1 legger til nullable domain-bindinger og separate assignmenttabeller; shared tilgang er ikke aktivert. 6A.1 er STAGING VERIFIED / OWNER-CONFIRMED innen avtalt skjemagrunnmur/API-runtime, se datert stagingevidens. Nye felt er utelukket fra eksisterende adminskjemaer/serializers, og de nye modellene er ikke adminregistrert. Ingen nye støttede skriveinnganger eller featureflagg er innført. Legacytenant-filtrering og global rollefallback er uendret.

**Historisk kontrakt ved 6A.1:** Assignmentenes strukturelle `full_clean()` er ingen autorisasjons- eller databasegaranti for lik domain: save/update/bulk kan omgå den. Senere assignment-write/backfill må ha en støttet transaksjonell grense og beskytte endring av domain på targets. Assignment-FK-ene beskytter parentsletting, men erstatter ikke en autorisert livssyklus for eksplisitt assignmentfjerning. Se [datamodellens 6A.1-avgrensning](DATA_MODEL.md).

## 6A.2 – lokalt implementert migreringsgrense

**Gjeldende stagingstatus 2026-10-14:** Ny API og 0034/integritetsvern er
deployet/anvendt; ingen reell domenebinding, assignment eller batch er opprettet.
Dry-run var read-only med null writes. Eksisterende miljø/flagg, rettigheter og
safety/deny-state er bevart. STAGING VERIFIED / OWNER-CONFIRMED innen avtalt
API-/schema-/lesescope, basert på tekniske bevis og eiers fullførte lesekontroll.
Maskinell ekstern Cloudflare-avvisning er adskilt fra manuelt eierbevis.
Ingen applygodkjenning eller shared-aktivering følger av dette.
Se [datert evidens](../status/STAGING_PHASE_6A2_SCHEMA_DRY_RUN_2026-10-14.md).

`backfill_legacy_domain` er en operatørstyrt, eksplisitt migreringshandling for
eksisterende tilhørighet. Ingen bruker kan legge profil til en ny tenant gjennom
API/admin/import som følge av denne leveransen. Aktiv staff/platform-superuser-ID
registreres med operasjonell CLI-tilgang, miljø/databaseidentitet og godkjent plan.
Dette erstatter ikke agreement, membership, capabilities, revision/audit eller
privacyprojeksjon for senere shared handlinger. Global rollefallback er uendret.

Smalt ORM-vern og PostgreSQL-triggere verner strukturfelter/assignments, inklusive
bulk og samtidige parentendringer. Privat insertadgang gjelder bare tjenestens
valgte profil/tenant-tupler inne i transaksjonen og opphører ved feil. Batchregister
og eksplisitt read-back skiller PREPARED fra COMMITTED_VERIFIED uten blind retry.
Ingen beskyttelse mot DB-administrator som deaktiverer triggere er påstått.

Prosjekteier har godkjent midlertidig sletteavvisning ved senere backfill, også når
bare egen legacyassignment finnes. API gir 409, admin låser bound legacytenant og
viser protected-delete. Vanlig tillatt profilredigering fortsetter. Ingen ny
livssyklus eller assignmentfjerning er autorisert. **Historisk leveransestatus før staging:** Leveransen er gjennomgått uten blokkerende funn 2026-10-14 og publisert i PR #77. Kontrollert kode-merge uten deploy er bestilt; faktisk siste
head, merge og CI følger GitHub og SESSION WRAP-UP. Ikke staginganvendt eller aktivert. Se [runbook](../operations/LEGACY_DOMAIN_BACKFILL.md).

## Operatørbasert PK-shadow 2026-10-23

`SHARING_DOMAIN_SHADOW_ENABLED=False` er fail-closed standard. Gaten tillater
bare eksplisitt operatørkommando og gir ingen bruker eller request ny tilgang.
Aktive views, permissions og serializers er urørt; legacylesing er autoritativ.
Eksakt domain-/tenantscope valideres før måling i ett read-only snapshot.
Rapporten inneholder bare godkjent scope, driftsmetadata, aggregater og faste
avvikskoder, ingen profil-PK-er/-hashverdier eller rå person-/kontaktdata.
Dette er ingen aktivering av målarkitekturens shared capabilities/avtalekontrakt.
[Mandat, feil-/stoppkontrakt og aktivering](../operations/DOMAIN_READ_SHADOW.md).
**Staging 2026-10-24:** Én operatørmåling er teknisk verifisert med FULL_EQUAL;
ordinær API og varig miljø har fortsatt effektiv gate False. Aktive flags/mounts,
safety READY/cursor 13 og legacylesing er bevart. Autorisert teknisk backendlesing
brukte eksisterende plattformbruker innen read-only-transaksjon, uten ny login
eller sessionskriving. [Evidens og begrensninger](../status/STAGING_PHASE_6A_READ_SHADOW_2026-10-24.md).
Dette aktiverer ingen av de framtidige shared rettighetene nedenfor.

## Godkjent sharing-domain-sikkerhet – delvis grunnmur, ingen aktivering

[ADR-011](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md)
godkjenner målarkitekturen for deling innen eksakt SharingDomain. Dagens direkte
tenantroller og gruppefallback er fortsatt aktiv nåtilstand; den inaktive trinn-8-grunnmuren nedenfor er implementert, men ingen shared
funksjoner eller aktive agreementgater er koblet til brukerreisene.

Framtidige domain-wide read-, match-, assignment- og writehandlinger skal kreve
alle disse kontrollene server-side:

- `user.is_active`
- aktiv `TenantMembership` i den aktive tenanten
- eksakt SharingDomain-likhet
- gjeldende, versjonert og auditerbar agreement acceptance
- eksplisitt capability for handlingen
- objekt-, assignment- og eventuelt image-home-scope

Alle menneskelige brukere, også plattform-superadmin, må akseptere gjeldende
agreement. Tenant-`SUPERADMIN` er ikke plattform-superadmin. Den konseptuelle
capabilityen `ADD_EXISTING_SHARED_ENTITY_TO_OWN_TENANT` gir bare assignment til
brukerens egen aktive tenant, aldri en vilkårlig annen tenant.

Dagens globale Django-gruppefallback skal fjernes eller begrenses før shared
capabilities aktiveres. Et globalt gruppenavn skal aldri automatisk gi rolle i
en vilkårlig tenant. Frontend-skjuling er ikke en sikkerhetsgrense, og alle
rolle-, membership-, agreement-, capability-, assignment- og domainbrudd skal
ha negative backendtester.

Canonical core kan redigeres av aktive plattform-superadmins,
tenant-superadmins, gruppeadmins og redigerere med øvrige porter oppfylt; leser
kan ikke skrive. Endringen gjelder alle assignments og krever audit og
revision-/stale-kontroll. Andre tenanters overlays skal aldri serialiseres.

## Godkjent sted-, kart- og providersikkerhet – ikke implementert

[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md)
bevarer alle ADR-011-portene. Global Place er bare offentlig geografisk
referansedata; OrganizationPlace/PersonPlace kan leses og skrives gjennom det
canonical objektets autoriserte SharingDomain-/assignmentkontekst. Geografiske
tenantforslag er rådgivende og kan aldri gi membership, capability, assignment
eller autorisasjon.

En autorisert tenantbruker/importreviewer kan gjennom en kontrollert server-side
tjeneste velge eksisterende eller opprette source-backed/brukerbekreftet
canonical Place, knytte det til eget autoriserte canonical objekt og eksplisitt
publisere OrganizationPlace med separat capability. Normalflyten krever ikke
plattform-superadmin, men håndhever duplicate-/similarity-, revision-/stale- og
auditkrav. Vanlig bruker kan ikke vilkårlig mutere eksisterende global sannhet;
merge, redirect/tombstone, deaktivering av referert Place og globale kilde-,
hierarki-, koordinat-, provider- eller multi-domain-konflikter krever
plattformcapability.

Editor- og PUBLIC-kart bruker separate read-only, dataminimerte actor-
projections. Personer, kontakter, private notater, andre tenanters overlays og
internal tags, private bildeoriginaler, credentials og audit-/agreementdetaljer
er forbudt i kartpayload og i sted-/kartproviderquery. PersonPlace har aldri eget
koordinat-, markør- eller kartproviderscope og utløser ingen
sted-/kartproviderquery med persondata. Et eksplisitt Place-oppslag før kobling
kan bare bruke stedsverdi og nødvendig geografisk kontekst. Dette hindrer ikke
at den provider-nøytrale Place-raden har lovlig Kartverket-/SSB-proveniens, og
endrer ikke den separate, eksplisitte og eksisterende providerkontrakten for
bildekandidatsøk.

En senere Google-aktivering krever separate, minst privilegerte Editor/PUBLIC-
browserkeys og eventuell servercredential, origin-/IP- og API-restriksjoner,
miljøisolasjon, kvoter, sanitert logging og default-off gates. Ingen key eller
Google-konfigurasjon finnes i dagens runtime.

Google-coordinate persistence krever en separat default-off lagrings-, backup-,
purge- og restore-reconciliation-gate; providerpålagt purge kan aldri stoppes av
featureflag eller rollback. Relevante Editor-/PUBLIC-/framtidige Google-flater
krever dessuten juridisk godkjente Customer Application-vilkår med gjeldende
Google Maps End User Additional Terms- og Privacy-lenker. Dette er separate
porter fra personvernerklæring, consent/brukerhandling og attribusjon.

## Godkjent planlagt bilderollematrise

[ADR-007](../decisions/ADR-007-IMAGE_ASSET_ARCHITECTURE.md) beslutter en capability-basert bilderollematrise. Hele matrisen er ikke implementert; dagens generelle read/write/delete-regler gjelder fortsatt utenfor de eksplisitte bildehandlingene. 3E.4 implementerer det avgrensede takedown-subsettet server-side som beskrevet nedenfor. Fase 3F gjenbruker eksisterende tenant-scopede image write-capabilities for typed importbeslutninger; flagg, ImportRow og målobjekt er ikke en autorisasjon i seg selv.

I målarkitekturen:

- plattform-superadmin betyr dagens Django `is_superuser` eller en senere eksplisitt global principal og kan arbeide på tvers av tenants
- `TenantMembership.Role.SUPERADMIN` forblir tenant-avgrenset og får samme image-scope som gruppeadmin
- gruppeadmin kan utføre alle bildehandlinger, formell takedown, restore, retensjon og karantene i egen tenant
- plattform-superadmin og gruppeadmin/tenant-superadmin kan hente privat original innenfor sitt scope
- redigerer kan finne, laste opp, godkjenne, låse, erstatte, arkivere, gjenopprette og velge fallback, men får bare kontrollert review-preview og kan ikke hente privat original, utføre formell takedown eller administrere retensjon/karantene
- leser kan se bilde og vanlig status, men ikke sensitiv kilde, audit eller karanteneinformasjon

Rettighetene skal håndheves server-side per handling og objekt. Bilde-capabilities endrer ikke de separate rollespørsmålene for kontaktpublisering og full kontakteksport.

Legacyinventaret er en skrivebeskyttet operatørkommando og eksponerer aggregater som standard; `--verbose` redakterer credentials og alle queryverdier. Tenantbrukere med eksisterende image write-capability kan bare hente legacykandidater for en Organization i egen tenant. En typed importbeslutning krever aktiv autentisert principal med samme capability i samme tenant både ved oppretting og anvendelse; cross-tenant asset, rendition-sett, selection eller mål avvises. Beslutningen kan ikke endre publiseringsflagg.

## Godkjent public image runtime-sikkerhet – serving ACTIVE i staging

[ADR-009](../decisions/ADR-009-PUBLIC_IMAGE_RUNTIME_RELEASE_DELIVERY_AND_RESTORE_SAFE_DENY_STATE.md) fastsetter at public byte-serving autoriseres per release gjennom samme ledger/read-model som `PublicImageProjection`. En anonym sluttbruker trenger ikke innlogging, men Django-gaten skal avvise denied/retired/ukjent release, scope mismatch, upublisert aktør, ukjent cursor og ufullstendige eller korrupte filer før intern Nginx-serving. Artifact- og private roots får ingen anonym alias eller public mount.

Det restore-sikre off-server ankeret bruker minst privilegium. Fase 3E.1A har bevist host/systemd som execution placement uten safety-ledger-mount, Borg-klient, writersecret eller administratorcredential i API/web; admin-/recoverytilgang har separat custody. 3E.1B-broen er deployet som root-eid lokal Unix-socketfoundation uten å endre dette eierskapet; faktisk root-peer gjennom Docker, socket `0600` og containerisolasjon er liveverifisert i staging. Materialiseringsflagget er aktivt etter syntetisk reserve/activate-gate.

3E.1C legger til bare én read-only `authorize`-operasjon. Den krever eksakt release-, tenant-, Organization-, variant-, public-key- og checksum-scope og kan ikke skrive/repairere ledger, ankre, kjøre Borg eller hente generell historikk. En writer-preferred gate gjør at nye lesere ikke kan gå forbi ventende lifecycle-mutasjon. `web` får bare delivery-root read-only og supplementary GID `2000` for den dedikerte hostgruppen; den får ingen socket, artifacts, private filer, ledger eller credentials. Nginx kan bare lese etter Djangos interne redirect og nekter symlinks. Livegaten 2026-08-24 beviste disse grensene, negativ scope-autorisasjon, bridge-/filfeil, restart og sanitert logging. Servingflagget er fortsatt default-off i kode/eksempel og `True` bare i ignorert stagingmiljø. ADR-et lover ikke absolutt WORM eller vern mot kompromittert Hetzner control plane/root.

3E.4 håndhever formell takedown server-side: plattform-superadmin på tvers av tenants; aktiv tenant-`SUPERADMIN`/`GRUPPEADMIN` bare i egen tenant; `REDIGERER`, `LESER`, inaktive brukere, manglende medlemskap og globale Django-gruppenavn avvises. API-et mottar bare en allowlistet reason code og utleder Organizationens eksakte aktive release; caller kan ikke levere release, checksum, event-ID eller key. Koden og eksempelkonfigurasjonen er default-off, mens staginggaten har bevist konkret release-deny, tenant-scopet checksum-deny uten informasjonslekkasje, legacyguard, projection/gateway-samsvar, originblokkering, cacheverifikasjon og restore-safe no-reactivation. Global checksum-deny er ikke del av MVP-en.

## ADR-011 trinn 8 – inaktiv tilgangsgrunnmur, 2026-11-07

**Mandat:** Første avgrensede additive kodeleveranse etter `c05dc87`. Lokal
PostgreSQL-validering, dokumentasjon, separat review, PR/ordinær merge og CI;
ingen staging/schema-apply, reelle avtaler/aksepter, shared-aktivering eller
notatkopiering. Juridisk tekst, aksept-UI, canonical writer og revisjonskontroll
leveres senere. Trinn 7 og hele trinn 8/6A er fortsatt åpne.

### Gjenbruk og konkrete mangler

Eksisterende `TenantMembership` og de fire tenantrollene gjenbrukes, sammen med
SharingDomain, domainbindinger og assignments. Additiv0037 legger til
`TenantMembership.is_active=True` for eksisterende medlemskap; bare den nye
policyen bruker feltet. Gamle views/permissions beholder nøyaktig sin eksisterende
rolleoppløsning og brukerreiser. Ingen medlemskap opprettes.

`crm/services/sharing_access.py` bruker **aldri** `get_user_tenant_role`, globale
Django-grupper, `is_staff` eller `is_superuser` som tilgangsgrunnlag. En
plattform-superuser trenger samme eksplisitte aktive medlemskap, avtale og
capability som andre. Rollen tas fra dette medlemskapet, også for superuser.
Dermed er global fallback avgrenset bort fra den nye kontrakten. Eksisterende
fallback i legacy API/image-ruter består; de må overføres samlet før shared
aktivering, slik at gamle ruter ikke omgår nye regler. Den endringen gjøres
ikke i denne leveransen.

Eksisterende 0034-/assignmentvern avviser sletting av tildelte profiler/tenants
og assignmentfjerning, også via bulk/SQL. Dette bevarer dagens godkjente
midlertidige slettebegrensning. Ingen ny deletion-workflow er nødvendig for
inaktiv grunnmur. Før framtidig assignment-/multiassignment-write kreves fortsatt
egen kontrollert livssyklus; tenant-CASCADE må aldri slette et objekt med en
annen assignment. Ingen gammel tillatt slettereise er endret her.

### Immutable avtale- og aksepthistorikk

- `SharingAgreement`: eksakt tekst, domain, positiv versjon, `effective_at`,
  forfatter og DB-stemplet opprettelsestid. Versjon og virkningstid må øke per
  domain; begge er unike innen domain. En framtidig versjon erstatter den gamle
  nøyaktig fra `effective_at`, uten grace. Det finnes ingen defaultavtale.
- `SharingAgreementAcceptance`: bruker, eksakt avtaleversjon/domain (via FK),
  aksepttenant og DB-stemplet tidspunkt. Innsetting krever aktiv bruker og
  eksplisitt aktivt, gyldig medlemskap i en tenant i avtaledomainet, samt den
  gjeldende versjonen. Aksept gjelder bruker/domain, også i andre tenants i
  samme domain når brukeren der har eget aktivt medlemskap.
- `SharingAgreementRevocation`: separat, immutable hendelse med én referanse
  til aksept, samme bruker som actor og DB-stemplet tidspunkt. Aksept slettes
  eller oppdateres ikke. Status avledes som gjeldende, erstattet eller
  tilbakekalt. Ny eksplisitt aksept etter tilbakekalling er mulig uten å
  gjenopplive den gamle. Bare én ikke-tilbakekalt aksept per bruker/versjon
  tillates. Tilbakekalling krever ikke fortsatt aktivt medlemskap eller bruker;
  den kan dermed bevares også etter tilbaketrekking av tilgang.
- `SharingAccessAudit`: DB-generert hendelse for hver avtale, aksept og
  tilbakekalling i **samme transaksjon** som kilderaden. Bare hendelsestype,
  kilderad-ID, actor-ID, domain-ID, eventuell tenant-ID og tidspunkt lagres;
  ingen notater, kontaktdata, avtaletekst eller frie metadata. Historiske ID-er
  er snapshots og reassosieres aldri ved senere sletting.

ORM avviser endring/sletting; PostgreSQL-triggere avviser UPDATE/DELETE og
upsert-oppdatering også gjennom direkte SQL/bulk. Audit kan ikke skrives
uavhengig gjennom vanlig INSERT. Triggere låser domain/bruker/medlemskap for å
serialisere avtaleplanlegging og aksept; en mislykket audit ruller kilden tilbake.
Historikkinnsetting krever READ COMMITTED i databasen. REPEATABLE READ og
SERIALIZABLE avvises eksplisitt: en låseventing må etterfølges av et ferskt
snapshot, ellers kan duplicate-/rekkefølgekontrollen bruke gammel state.
Dette er ikke beskyttelse mot DB-administrator med DDL-/TRUNCATE-/triggerkontroll.
Direkte DB-/ORM-tilgang er privilegert drift, aldri en brukerautorisasjon.

Modellene er **ikke registrert i Admin, API eller frontend**. Ingen støttet
avtalepubliserings-, aksept- eller tilbakekallingsrute er innført; ingen slik
state opprettes automatisk. Teknisk lagring bestemmer ikke hvem som skal få
publisere juridisk avtaletekst eller utføre delegert tilbakekalling. Disse
brukerhandlingene trenger eksplisitt autorisert servergrense ved senere levering.

### Handlingsspesifikk policy, default-off

`SHARING_ACCESS_ENABLED=False` leses fail-closed fra miljø; ukjente verdier gir
False. Ingen eksisterende runtimekall bruker den nye policyen. Selv aktivering
av dette ene flagget oppretter ingen funksjonelle shared lesere/skrivere.

`assess_access()` kontrollerer fersk DB-state og DB-tid: aktiv bruker,
aktivt eksplisitt medlemskap, eksakt tenant/domain, kjent rolle, handlingscapability
og gjeldende ikke-tilbakekalt aksept. Disse grunnvilkårene evalueres i ett
PostgreSQL-statement-snapshot. Den returnerer bare en avgrenset beslutningskode
og interne avtale-/assignmentreferanser; ingen profil-/notatdata eller serializer.

| Capability | Første rollemapping og ytterligere scope |
| --- | --- |
| `SHARED_MATCH` | Alle fire medlemskapsroller; bare domain, ingen objektpayload |
| `ADD_TO_OWN_TENANT` | Superadmin/gruppeadmin/redigerer; eksisterende objekt i eksakt domain, bare angitt aktiv membershiptenant |
| `EDIT_SHARED_CORE` | Samme skrivende roller; eksakt egen assignment; publisert aktør avvises og krever egen capability |
| `EDIT_PUBLISHED_CORE` | Samme skrivende roller; Organization og egen assignment |
| `PUBLISH` | Samme skrivende roller; Organization og egen assignment |
| `READ_PRIVATE_OVERLAY` | Alle fire roller; eksakt egen objekt-/tenantassignment |
| `WRITE_PRIVATE_OVERLAY` | Skrivende roller; eksakt egen objekt-/tenantassignment |
| `WRITE_IMAGE_HOME`, `TRANSFER_IMAGE_HOME` | Navngitt, men **ingen tildeling** før separat image-home bridge |

Private kontroller gir aldri andre tenanters assignment tilgang. Assignment til
ny tenant opprettes ikke av en positiv vurdering. Caller må binde `tenant_id` til
den autentiserte requestens eksplisitte aktive tenant; det er ingen parameter for
å velge en annen måltenant innenfor samme handling.

En positiv vurdering er et **øyeblikksbilde, ikke et gjenbrukbart grant/token**.
Senere writer skal kontrollere tilgang på nytt under sin atomiske låse-,
expected-revision-/auditgrense, også ved endret medlemskap, avtale eller
publiseringsstatus. Denne leveransen lover ingen ferdig shared-write-kontrakt
eller canonical audit/revisjon. Det finnes ingen nye shared dataqueries,
matchingprojeksjon, overlaylesere/-skrivere eller aktivering.

### Migrasjon, bevaring og neste gate

0037 er kun additivt skjema og standardverdien True på eksisterende medlemskap;
ingen seed eller dataflytting. Eksisterende serializers/Admin-feltlister, API,
Editor, import, PUBLIC, tags, imagehistorikk, safety-ledger og deny-state er
uendret. Nye tabeller skal være tomme etter en senere separat godkjent
schema-apply. Backup/fullverify/isolert restore og eksakt migrasjonsplan kreves
etter gjeldende driftsrunbooks før slik stagingbestilling.

Reverse krever READ COMMITTED, tomme nye tabeller og ingen `is_active=False`-state;
snapshot-isolasjon avvises også her før kontroll/låsing.
Etter første semantiske avtale-/akseptstate beholdes historikken; slå av ny
funksjon og rett framover. Restore av eldre DB kan gjenopplive gammel aksept eller
medlemskap: før framtidig aktivering må gjeldende tilbakekallinger/tilgangstap
reconcileres fra autoritativt bevis, ellers forblir ny tilgang av. Denne
leveransen etablerer ingen ekstern restore-sikker avtaleledger og endrer aldri
ADR-009s eksisterende image-safety-/deny- og historiske identitetskontrakt.

Prosjekteiers avklaring 2026-11-07: Endringen fra 12 til 13 notatkandidater er en
ordinær redigering av et internt personnotat, ikke migreringsavvik. Ingen ekstra
inventar/diagnose/reparasjon gjennomføres. Legacydata forblir autoritative;
faktisk kopiering utsettes til nødvendig tilgangs-/writergrunnlag er på plass,
med fersk plan og separat godkjenning.

### Lokal verifikasjon for denne leveransen

Første validering ga 687 grønne backendtester, inklusive 13 nye, på syntetisk
PostgreSQL 16.14, samt 64 grønne separate image-safety-tester. Separat review
identifiserte snapshot-isolasjonsrisiko i innsettingstriggerne; rettingen krever
READ COMMITTED. Etter rettingen er 93 berørte tester (14 nye + 79 eksisterende)
grønne, inklusive negative RR/SERIALIZABLE- og reverse-kontroller og beholdt
RC-samtidighet. Relevant separat re-review og CI følger GitHub før merge.
Sikkerhetstestene dekker positiv rollemapping og negative kontroller for
cross-tenant/-domain, feil eller manglende assignment, manglende/erstattet/
framtidig/tilbakekalt aksept, eksakt effective-at uten grace, inaktiv bruker,
inaktivt/slettet/ukjent medlemskap og manglende capability. Superuser og global
Django-gruppe alene avvises. Publisert aktør krever sin separate capability;
image-home-handlinger er fortsatt avvist. Policyen skriver ingen data.

Migrasjonstest dekker eksisterende medlemskap, ingen seed, tom reverse/forward
og reverse-stopp ved ny historikk eller deaktivert medlemskap. SQL-/ORM-vern,
duplikataksept og samtidige aksepter, auditfeil/atomisk rollback og eksisterende
assigned-delete-beskyttelse testes. Et eksisterende0036-migrasjonstestoppsett er
tilpasset senere additive tabeller; kopitjenesten er uendret.

Reproduser med lokal, isolert testdatabase og `python manage.py test crm` samt
`python manage.py makemigrations --check --dry-run`. Eksisterende separate
image-safety-tester kjøres med `python3 -m unittest discover -s ops/image_safety/tests`.
Dette er teknisk lokal/CI-validering, ingen ny Editor-/Import-UX-runde,
eieraksept, stagingevidens eller bevis for en ferdig shared writer.


## D2 – eksplisitte editorcapabilities for image-home 2026-11-29

CREATE_SHARED_ORGANIZATION og TRANSFER_IMAGE_HOME følger eksplisitte aktive
editorroller, aktiv bruker, riktig SharingDomain og gjeldende aksept. WRITE_IMAGE_HOME
krever i tillegg at eget eksakte assignment er gjeldende home. Ingen grupper,
legacyfallback, staff eller superuser gir rett alene. Ekstra operatørstatus for
multiassignment-opprettelse og særskilt initialbackfill er bare innskrenkninger
utover eksplisitt tilgang. Brukeren kan overføre fra eget assignment til et
annet gyldig assignment i samme domain, uten medlemskap i målkontoret.

Ny home/transfer flytter ingen private originaler, credentials eller historiske
godkjenninger. Matching er begrenset canonical metadata, uten privat notat/tagg.
Ruter er fortsatt inaktive bak eksisterende managed gater/authority; ingen
reelle rettigheter opprettes. Full image-bridge og samlet cutoverkontroll følger
innen D. [Modell- og transaksjonskontrakt](DATA_MODEL.md#leveranse-d2--inaktiv-assignment--og-image-home-metadata-2026-11-29).


### D2 – teknisk stagingevidens 2026-11-29

PR #134 API/frontend/kun0046 er stagingverifisert med tre tomme nye tabeller,
sju gater av og ingen reelle homes, assignments, transfers eller rettigheter.
Nye ruter er404/no-store og skriver ingenting. Eksisterende Editor/PUBLIC,
membership-Admin, bilder/Brave og safety er bevart. Full privat image-bridge
og samlet cutoververn gjenstår. [Presise bevis og grenser](DATA_MODEL.md#d2--teknisk-stagingverifisert-metadata-ingen-reell-image-home-2026-11-29).

## D3 – privat bildebro og historisk safety 2026-11-29

`READ_IMAGE_HOME` gis eksisterende eksplisitte leserroller bare for current home;
`WRITE_IMAGE_HOME` gis editorroller samme sted. `FORMAL_IMAGE_TAKEDOWN` krever
aktiv SUPERADMIN/GRUPPEADMIN i bildets historiske tenant, egen eksakt assignment,
riktig domain og gjeldende avtaleaksept. Ingen Django-superuser/staff/gruppe
omgår disse kravene. En transfer endrer bare framtidig bildeansvar, ikke
historisk tenants deny-/slettemyndighet. Takedown gir ingen privat lesetilgang.

Alle private bildeoperasjoner reautoriseres under samme låste RC-grense som
DB-endringen. Auditfeil ruller tilbake selection/review/release. Eksterne
ledgerdeny er terminale også ved ukjent DB-commit; eksisterende read-back/
recovery gjelder. Gamle image/API/ORM-skriveinnganger er stengt etter domainets
engangsautoritet, også ved flagg-rollback. Native legacyreise er uendret før
autoritet. Defaultgater forblir av, og dette oppretter ingen reell tilgang.

## D4 – initial datagrense før tilgangsaktivering 2026-11-29

Den eksisterende engangsautoriteten krever fra0048 også komplette egne
assignments, initial auditert legacyhome og verifisert, eksakt notatkopi.
Uavklarte/NULL/foreign data blir aldri automatisk reparert eller publisert.
Dette er ingen ny brukerfullmakt: membership/agreement/capability og fravær av
global rollefallback gjelder fortsatt ved hver senere write. Reelle medlemskap/
avtaler/aksepter og restore-sikker notatavstemming er eksterne aktiveringsporter.
Legacy Editor fungerer videre før den eksplisitte overgangen; ingen gammel
rolle eller reell tillatt brukerreise endres av denne inaktive leveransen.

### Standardkontor ved innlogging 26. desember 2026

Eier har valgt Nord som første aktive kontor og Superadmin-medlemskap
på tvers av Musikkontorene. Drift kan angi `EDITOR_DEFAULT_OFFICES`
som kommaseparerte par med bruker-ID, kolon og kontorets slug i privat
miljøkonfigurasjon. Bare rekkefølgen hos en bruker med aktivt medlemskap
endres. Manglende eller deaktivert medlemskap gir aldri ny tilgang.
Det eksisterende valget av første kontor ved ny økt bevarer senere
kontorbytte. Avtaleaksept og medlemskapskontroll er uendret.
