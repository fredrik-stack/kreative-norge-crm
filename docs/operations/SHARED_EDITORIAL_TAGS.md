# Shared editorial tags – inaktiv grunnmur

## Kontrollert etterføring før overgang til felles profiler, 2026-12-26

Første kopi etter ADR-011 §7 har et uforanderlig vedtak for 62 kilder.
Den vanlige kartleggingen avviser en tidligere kartlagt kilde. Kopien kan
derfor ikke kjøres på nytt når det senere er kommet nye kilder og koblinger.
Bruk den eksplisitte utvidelsen nedenfor ved et nytt komplett eiervedtak.
Dette er en separat dataoperasjon uten skjemamigrasjon. Ingen kilder
er godkjent eller flyttet som følge av kodeendringen alene.

1. Stans skriving etter avtalt rutine. Ta fersk førverdi, fullverifisert
   backup og isolert restore. Bruk operatørkommandoen før streng
   tenanttilgang og første delte skriveautoritet. Behold alle triggere.
2. Kontroller den tidligere kvitteringen med `--read-batch` og overfør
   `receipt.plan.approval` til et nytt privat manifest. Alle gamle kilder,
   musikkontor, navn, slug og målnøkler må bestå. Legg til hver ny kilde
   med sin uttrykkelig godkjente målnøkkel. Oppgi ny `approval_reference`.
   Det historiske vedtaket avgjør aldri senere kilder.
3. Bruk den ordinære skrivebeskyttede planen under med tillegget
   `--extend-batch <tidligere-batch-id>`. Les hele planen privat. Kontroller
   særlig `extension.new_sources`, `extension.missing_links` for aktører
   og personer og sammendraget for nye mål. Nytolkning, ufullstendig
   grunnlag, bortfall eller endring av en gammel kobling, uventet mål,
   fremmed kontor, delte revisjonsspor og tom endring stopper operasjonen.
4. Etter kontroll av hele den nye planen bruker operatøren samme tilleggsvalg
   ved `--apply` sammen med fersk digest, en **ny** `--batch-id` og en ledig
   privat kvitteringssti. Kommandoen låser kilde, mål, private tabeller
   og autoritet, beregner planen på nytt og legger bare til manglende
   kartlegginger, begreper og koblinger. Den prøver PostgreSQL-kontrollen
   `crm_tag_cutover_ready` innen samme transaksjon. Ingen eksisterende rad
   oppdateres. Interne tags og koblinger kontrolleres mot ferske førverdier.
5. Kontroller ny kvittering med `--read-batch` uten `--extend-batch`.
   Krev `source_matches` og `targets_match`, sammenlign alle gamle
   rader og verifiser ny backup og isolert restore før videre overgang.
   Ved tapt svar brukes samme lesekontroll. Ved avvik stans innføringen og
   rett fremover. Behold alle data og begge kvitteringer. Ingen automatisk
   gjentakelse, reversering eller gjenoppretting over levende data.

Lokale PostgreSQL-prøver bruker fiktive opplysninger. De dekker blant annet
14 nye kilder og 47 nye koblinger, bare nye koblinger, oppdatert privat
grunnlag, venting på annen skriver, tapt svar og feil etter oppretting av
nye mål. Faktisk operasjon i staging dokumenteres separat.

## Leveranse B – teknisk stagingverifisert, fortsatt inaktiv 2026-11-28

[PR #128](https://github.com/fredrik-stack/kreative-norge-crm/pull/128) er ordinært
merget til `ed6a155b1da81814dc0582f2611552198a43faef`. Separat kode-/re-review
på base `8f4183e808dcb3caae5ffe618a42b71e249b259e` / head
`88d4a00f7dcb08d67eae4f00f0598739792c50b7` har ingen blokkerende funn.
[PR-CI46194643464](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46194643464)
og [main-CI46195214463](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46195214463)
er SUCCESS6/6. Lokal isolert PostgreSQL16:836/836 og58/58 målrettede tester;
frontend90/90, TypeScript/build,7 nye faktiske desktop-/mobil-E2E og16 eksisterende
relevante Editor-E2E er grønne. Reviewfunn om konkret commitbinding, begge private
M2M-endepunkter og profil404-fallback er rettet og re-reviewet.

API og frontend er kilde-/bundleverifisert fra samme merge. API-image er
`sha256:8632c33426813830f135f61904376a73929598a464dbef41ccddf172f1551b94`, web-image
`sha256:f6ead77145a288a20a5adb9c1886cc570f8b3b3a639550bcf88e0e0c101d6668`.
Byggene gjenbruker eksakte gamle runtimeimages; ingen packageinstall,
dependency-/Docker-/Compose-/infrastrukturoppgradering. Frontend ble bygget fra
reviewet Git-arkiv med eksisterende låste dependencies, bundet til mergeens
frontendtre og tre filhashverdier. Nginx-workerlesbarhet og faktisk HTTPS-index,
JS/CSS-bytes/MIME er verifisert. API starter med uendret direkte Gunicorn, uten
automatisk migrate/collectstatic. DB-container, miljø, mounts, host-media/static,
Caddy, hostbridge og installerte backup-/safetyfiler er bevart.

Kun `0043_sharing_domain_authority` er anvendt, én gang med MigrationExecutor,
READ COMMITTED og2s lock/30s statement-timeout. Ingen generell migrate,
post_migrate, contenttype-/permissionseed eller datakopiering. Ny Authority-tabell
er tom med fire validerte constraints og immutable-/insertvern. Audit er tom,
med nye operation_id/transaction_id-kolonner. De15 nye triggerne, seks nye
kildeidentiske funksjonskroppene og seks utsatte triggerconstraints er kontrollert.
De seks0042-tabellene har nå35 pg_constraint-rader (32 ordinære og tre
constraint-triggere),11 triggere og sine to opprinnelige funksjoner. Restplanen
er tom. Bare én ny migrasjonsrad; ingen authoritymarkør eller ny audit er lagret.

Første forsøk stoppet READ ONLY før runtime-/schemaendring fordi ny kode trengte
autoritetstabellen i før-schema-scopekontrollen. Rettet operatørkontroll ble
separat re-reviewet. Etter gyldig pre-backup/fullverify/isolertrestore committet
0043 i neste vindu, men operatørens forventning om32 constraints overså tre
constraint-trigger-rader. Gammel API/frontend ble kode-rollbacket;0043 ble beholdt.
Recovery-varselet gjaldt samme read-back-assert, ikke uteblitt HTTP-drift.
Frisk READ ONLY-verifikasjon med korrekt sourcebundet catalogkontrakt beviste
alle gamle data/schema bevart med bare tilsiktet0043-delta. Siste separat
re-reviewede videreføring hadde ingen migrasjonsfil/kall og byttet bare kode.
Ingen blind retry, datareparasjon, schema-reverse eller live restore ble brukt.

Historisk før/etter-readback bevarer alle gamle62 tabellers eksisterende rader,
relasjoner, tidsstempler og canonical UUID-stamps. Eneste schema-/historikkdelta
er godkjent0043 og én migrasjonsrad. Det siste kodevinduet bevarer alle63 tabellers
rader og målte kataloger eksakt.128 aktører/157 personer,62 legacyTags,8 InternalTag
med104 aktør-/131 personkoblinger og A-kopiens58/77/26/62/1-rader består;
EditorialTagAudit er0. Medlemskap, avtaler/aksepter/tilbakekallinger, fullmakter,
canonical audit, notatoverlays og notatkopibatcher er fortsatt0. Legacy API,
Editor, Admin, import og PUBLIC forblir autoritative; vanlige writes er bevist
syntetisk, ingen reelle profil-/bilde-/taggtestwrites er forsøkt.

Autentisert API/session/Admin og private tags/notater er leseverifisert; membership-
Admin er fortsatt skrivebeskyttet for superuser. Ny context gir kun legacy-modus,
og nye taggwrite-/read-back-ruter avviser med gates av innen READ ONLY-kontroll.
Alle seks tilgangs-/writer-/notat-/tagggater er effektivt og varigFalse.
PUBLICs122 canonical-ID-er, entydige aliaser, redirects/HTML og hele payloadgrunnlag
består.122 Editor-previews matcher PUBLIC (28 asset/94 fallback), privat preview
og feil-tenant-avvisning består. Brave-context/eiergrense er uendret;0 providerkall.
Media og hele ledgerbytes/denyhistorikk består, safety READY75→75.

Endelige arkiver `kreative-norge-staging-20261128T223116Z` og `kreative-norge-staging-20261128T223231Z` har arkiv-ID-/dumpchecksum-bundet
fullverify og isolert PostgreSQL16-restore, begge med beholdt0043, mapped/private
radantall og nye trigger-/funksjonskontroller. Pre-schema-checkpoint fra0043-
vinduet er også beholdt privat. Egne restorevolumer er fjernet; ingen prune,
compact eller live restore. Tre timere er direkte kontrollert active/enabled,
backup-/verify-services inaktive. B-vedlikeholdsvinduet er avsluttet med normal drift;
eiers samlede avtale om ingen redigering under A–D-økten består.

[Sanitert maskinevidens](../status/evidence/phase6a-editor-tags-0043-2026-11-28/checks.json).
Live schemabevis dekker kolonner, constraints, triggere og crm-funksjonskropper,
ikke alle indekser/sekvenser/eiere/grants/views. Restore bruker etablerte kontroller
og tilleggene ovenfor, ikke full radfingerprinting av alle restoretabeller.
Private profil-ID-/hashverdier, plan-/notatdata og miljøverdier publiseres ikke.

**B er teknisk stagingverifisert som inaktiv mellomgrense.** Ingen markør,
shared-/canonical-/notataktivering eller faktisk managed core/PUBLIC er klarert.
C/D i samme mandat må levere resten før reell autoritetsovergang. Dokumentasjons-
merge utløser ingen deploy og er ikke et sluttpunkt for det samlede mandatet.


## Leveranse B – inaktiv Editor-reise og autoritetsgrense 2026-11-28

Implementasjonen har eksplisitte felles/interne taggtyper for aktør og person,
med eksisterende grønn/gulgrønn farge, typeskilt søk, opprettelse, valg/fjerning og
lagring gjennom profilens eksisterende lagrehandling. API utleder domain og eksakt
assignment på serveren. Hver operasjon kontrollerer aktiv bruker, eksplisitt
medlemskap, gjeldende aksept og handlingscapability på nytt innen låst transaksjon.
Global gruppe/staff/superuser gir ingen taggcapability. Intern katalog og koblinger
begrenses til eget Musikkontor, også ved assignment til en annens legacyprofil.

`0043_sharing_domain_authority` er additiv: én tom `SharingDomainAuthority` og
`EditorialTagAudit.transaction_id` og en unik nullable operation_id (eldre audit
står urørt). Ingen reelle markører, rettigheter, avtaler
eller private data opprettes. En immutable domainmarkør er nødvendig for at en
senere flagg-/koderollback ikke skal åpne gamle ORM/SQL/API/Admin-skrivere mot
et domain som allerede har skiftet autoritet. Markøren er ingen brukerfullmakt.
Ingen HTTP-, Admin-, startup- eller seedinngang oppretter den. En framtidig
kontrollert overgang må først verifisere hele cutoverkontrakten; direkte ORM-
opprettelse er ikke en godkjent operatørprosedyre. DB krever eksplisitt operatør,
medlemskap og aksept, og en tuple-epoch sperrer gamle REPEATABLE READ-snapshots.
Privilegert DDL/TRUNCATE er fortsatt kontrollert databaseadministrasjon, aldri en
applikasjonsskriver eller tillatt metode for å omgå vern.

Uten markør forblir dagens legacy-Editor/API/Admin/import/PUBLIC autoritative.
Nye taggruter krever både markør og STRICT_TENANT_ACCESS_ENABLED,
SHARING_ACCESS_ENABLED og SHARED_EDITORIAL_TAGS_ENABLED. Manglende port avviser;
UI går ikke tilbake til gamle skrivere etter ukjent/avslått managed-status.
Etter markør sperres gamle profil-/tagg-/M2M-skrivere i DB og gamle tenant-/Admin-
ruter, også ved flaggrollback. Managed profil-core, bilder og PUBLIC er ennå
lukket ved denne leveransegrensen; C/D skal levere de resterende autoriserte
rutene før noen reell overgang. Ingen runtime-cutover er utført eller klarert.

Taggtoken omfatter monotont audit-ID mot ABA og bare eget private scope.
Publiserte aktørers felles taggendring krever separat EDIT_PUBLISHED_CORE.
Endring/audit committer atomisk, og utsatt SQL-kontroll reautoriserer før commit,
også dersom en ny avtale blir gjeldende mellom audit og commit. Rå interne navn
lagres ikke i audit. Tapt svar undersøkes gjennom frisk, actor-/tenant-/assignment-
bundet read-back av varig auditbevis for den eksakte operation_id og før-token;
to faner med samme før-token kan ikke kvittere for hverandres writes; klienten gjetter ikke fra verdier og sender
aldri en blind skrive-retry. Utkast inngår i eksisterende navigasjonsvern.

Taggkopien fra A er historikk, ikke en synkronisering. Kildedrift avvises før
cutover; gamle koblinger skal ikke replayes over senere redaksjonelle valg.
Kildetags med proveniens kan ikke fysisk slettes; gammel DELETE gir kontrollert
409. Egne koblinger kan fremdeles endres i dagens legacy-modus.

Migrasjon skjer lokalt/test med syntetiske data. Staging krever separat dokumentert
fersk før-/etterbaseline, kun0043 med MigrationExecutor, READ COMMITTED, 2s lock/
30s statement-timeout og pre/post-backup/fullverify/isolert PG16-restore. Markør
og audit skal være tomme og seks gater av. Ingen data-apply. Kode-rollback beholder
additivt schema/historikk; revers av0043 avvises når markør finnes. Det er ikke en
produksjonsrollbackplan å gjenåpne gamle skrivere eller slette historikk.

## Leveranse A – godkjent mapping utført 2026-11-28

Samlet eiermandat for teknisk 6A-fullføring autoriserer nå reell taggkopiering.
Dette opphever tidligere datert «ingen apply»-grense bare for de 62 navngitte
kildene/fire gruppene. Ingen ytterligere klassifisering, notatkopiering,
medlemskap, avtaler eller aktivering er godkjent som sideeffekt.

Eksisterende CLI ble brukt uendret på staging-API
`4e84d7f04c20ece2b5491a04dcfe8259f6d40bd6`, etter separat hashbundet review av
operatørhjelperne og fersk kontroll av databaseidentitet, godkjent privatmanifest,
kodebaseline og eksisterende autorisert operatør. API ble kontrollert stanset/
drenert, andre aktive klientjobber avvist og helt fersk READ ONLY-plan produsert:
READY,0 writes,0 blockers,62 kilder/58 begreper/77 aktør-/26 personkoblinger,
0 nye/endrede/manglende kilder. Fire godkjente grupper ble kontrollert eksakt.
Ingen historisk plan eller snapshot ble brukt som gyldig skriveplan.

Nøyaktig ett CLI `--apply` med unik batch `phase6a-tags-20261128-a-01` og privat
kvitteringssti committet atomisk. Uavhengig `--read-batch` i ny prosess og ny
forbindelse bekreftet COMMITTED_VERIFIED og source_matches/targets_match.
58 SharedEditorialTag,77 SharedOrganizationTag,26 SharedPersonTag,
62 LegacyEditorialTagMapping og én EditorialTagMappingBatch er lagret;
EditorialTagAudit er fortsatt tom. Union/unikhetskontroller bekrefter ingen
doble felles koblinger. Sami/Sápmi er separate. Ingen apply-retry eller
ukjent commitutfall oppstod; ved slikt utfall leser operatørsekvensen batch før
noen videre kopiering og stopper dersom utfallet ikke kan bekreftes.

Alle eksisterende 56 tabellers rader og øvrige schema-/migrasjonsbevis er eksakt
bevart. Tag-kilder/tenant/navn/slug/ID, ubrukte tags, legacyrelasjoner, 128 aktører,
157 personer, alle timestamps/stamps, åtte InternalTag med104 aktør-/131
personkoblinger, auth/session, noter, kontakter og image-/releasehistorikk består.
Kun tilsiktede inserts i de seks måltabellene er tillatt; ingen schemaendring.
Kildeproveniens beskytter kopierte Tag-rader mot fysisk sletting. Legacykoblinger
forblir autoritative og kan fortsatt redigeres i dagens modus; senere drift
skal oppdages, aldri repareres ved å replaye gamle koblinger.

Samme API-container ble gjenstartet uten kode-/miljø-/dependencyendring; web/DB,
frontend PR #121, host-media/static og installert drift er uendret. Eksisterende
API/session/Admin/private-tags-lesing, PUBLIC API/HTML/ID-/alias og122 publiserte
Editor-previews lik PUBLIC består. HTTPS bekrefter begge bundlefiler og seks
asset-/fallbackvarianter. Brave-context/eiergrense er lest uten providerkall.
Hele ledgerbytes og READY75→75 består; seks funksjonsgater er fortsatt av.
Ingen reelle profiler/bilder eller rettigheter er endret av operatørsekvensen.

Prearkiv `kreative-norge-staging-20261128T211112Z` og postarkiv
`kreative-norge-staging-20261128T211229Z` er fullverifisert og isolert PG16-restoret
på samme arkiv-ID/dumpchecksum. Postrestore kontrollerer forventede shared-
radantall, constraints/triggere og private-tag-antall i tillegg til etablerte
kontroller; ikke full radfingerprinting av samtlige restoretabeller. Egne
engangsvolumer er fjernet, ingen prune/compact/live restore, API og timere er
normale. Full plan/digest/receipt og profilfingeravtrykk er private utenfor Git.
[Sanitert evidens](../status/evidence/phase6a-tags-apply-2026-11-28/checks.json).

**A er ferdig kopiert, men shared tags er fortsatt inaktive i brukerreisene.**
B–D fortsetter under det samlede mandatet. Ingen automatisk notatkopi eller
PUBLIC-/writer-/flerbrukeraktivering følger kopieringen. Legacy/state fra A er
ikke en løpende synkronisering eller framtidig blindt replaygrunnlag.
Dokumentasjonsmerge deployes ikke.


## Teknisk stagingverifisert, fortsatt inaktiv – 2026-11-28

PR #125 / API `4e84d7f04c20ece2b5491a04dcfe8259f6d40bd6`, image
`sha256:e8a40a14695a24237ce87a7d412d0b9a26f55f865842e5c871dc2b07097f8740`, er
API-only stagingverifisert etter grønn main-CI og separat kontroll/re-review av
operatørhjelperne. Frontend er fortsatt PR #121 /
`4d2740043c73ed1b560876585ebdb5ce743891d3`. DB-/web-container, dependencies,
miljø, mounts, media/static, Caddy, hostbridge og installerte driftsmoduler er
bevart. Bare nødvendig nginx-configtest/upstreamreload ble utført.

Kun `0042_shared_editorial_tags` ble anvendt med eksplisitt MigrationExecutor,
READ COMMITTED, 2s lock-/30s statement-timeout. Ingen generell migrate,
post_migrate, permission/contenttype-seed eller data-apply. Seks nye tabeller er
fortsatt tomme, med 30 validerte constraints, syv aktive triggere og to
kildeidentiske funksjonskropper. Restmigrasjonsplanen er tom. Første schema-
read-back beviser gamle data/schema bevart med bare én ny migrasjonsrad.

Ny `map_legacy_editorial_tags`-CLI-plan etter 0042 er `READY`, `writes:0`,
ingen blockers: 62 eksakte godkjente kildeidentiteter, 58 målbegreper, fire
uttrykkelige sammenslåinger, 77 aktørkoblinger og 26 personkoblinger. Ingen
nye/endrede/manglende kilder. Ingen rader, provenance, batch eller taggaudit er
opprettet. Full plan, dens digest og private detaljer beholdes i privat
operatørlagring utenfor Git. Før-schema-planen nedenfor er historisk og kan
aldri brukes som senere applygrunnlag. Levende data kan endres etter dette
kontrollvinduet; senere apply må verifisere gjeldende plan og avvise drift.

`SHARED_EDITORIAL_TAGS_ENABLED` og de fem eksisterende tilgangs-/writer-/notat-
gatene er effektivt og varig False (eksplisitt av eller uendret default av).
Øvrige flagg og Braves eksisterende nøkkel/eierbinding er uendret. Nye shared-
tjenester har ingen aktive ruter eller Admin-registrering. 0 medlemskap,
canonical audit, notatoverlays og notatkopibatcher består. Ingen shared tilgang,
canonical writer, taggwriter, PUBLIC-targetprojection eller privat notatlagring
aktiveres. Legacy API/Editor/Admin/import/PUBLIC er fortsatt autoritative.

Fersk, endelig før/etter-sammenligning omfatter alle 62 tabellers rader,
relasjoner, timestamps, canonical stamps, migrasjonshistorikk og målte
schemakataloger. 128 Organizations, 157 Persons, 62 Tag og 8 InternalTag med
104 aktør-/131 personkoblinger er bevart. Autentisert API/session/Admin,
tenantens private tagg-GET, intern note-lesing og uendrede PUBLIC-responser/HTML
består. 122 publiserte Editor-previews er like PUBLIC, med kontrollert privat
preview og scope-avvisning. Brave-context/eiergrense er leseverifisert uten
providerkall. Vanlige legacywrites gjenbruker PR #125s grønne 818 backendtester
og uendret aktiv writerkode; ingen reelle profil-/bilde-/taggtestwrites ble gjort.
Faktisk ekstern HTTPS bekrefter identiske JS/CSS-bytes/MIME/indexreferanser,
representative canonical/alias-/HTML-ruter og seks asset-/fallback-varianter.

Første kontrollvindu ble avbrutt av en sorteringsfeil i operatørens ekstra
ID-par-assert, etter en faktisk READY-plan med 0 writes. API ble tilbakeført;
additiv 0042 ble beholdt uten reverse. Eier bekreftet samtidig ordinær
bilderedigering under pausen: nytt bilde/release og safety 73→75. Ingen data
ble overskrevet, rekonstruert eller tilbakeført. Kontrollrettingen ble
re-reviewet; nytt kontrollvindu tok denne redigeringen som fersk baseline.
Det kjørte ingen migrasjonsreplay. Alle 62 tabeller, media og hele ledgerbytes
var deretter identiske før/etter, med safety READY 75→75.

Endelige pre-/postarkiver `kreative-norge-staging-20261128T190744Z` og
`kreative-norge-staging-20261128T190903Z` har arkivbundet fullverify og isolert
PostgreSQL 16-restore, inklusive 0042, constraints/triggere, tomme nye tabeller
og private-tag-antall. Engangsvolumer er ryddet; installerte backupmoduler er
uendret og privat operatørkopi kjørte uten prune/compact. Sluttvinduets varslede
pause var 237 sekunder. Timere er normale, og skrivepausen er opphevet.

[Sanitert evidens og eksakte bevisgrenser](../status/evidence/shared-tags-0042-2026-11-28/checks.json).
Live schema-sammenligning dekker kolonner, constraints, triggere og crm-funksjons-
kropper, ikke alle indekser/sekvenser/eiere/grants/views. Restore bruker etablerte
kontroller og 0042-utvidelsen, ikke komplett radfingerprinting av alle restore-
tabeller. Private profilfingeravtrykk/plan-digest eller rå CRM-data publiseres ikke.

**Teknisk klar for en separat, kontrollert mapping-apply med gyldig fersk plan
og nye driftsporter; ingen apply er godkjent eller utført her.** Writer-/UI- og
PUBLIC-autoritetsovergang krever fortsatt egne leveranser/aktiveringsmandater.
Dokumentasjonsmerge utløser ingen deploy.


## Eierbeslutning og leveransegrense – 2026-11-28

ADR-011 §7/§10: alle 62 vanlige Tag-kilder i inventaret 15.11.2026 er godkjent
som Shared editorial. Fire eksplisitte kildegrupper gir 58 begreper; Sami og
Sápmi er separate. Eksisterende InternalTag er private, med uendrede rader og
koblinger. Godkjenningen er ikke en data-applyplan eller aktivering.

0042 oppretter bare seks tomme tabeller: SharedEditorialTag,
SharedOrganizationTag, SharedPersonTag, LegacyEditorialTagMapping,
EditorialTagMappingBatch og EditorialTagAudit. Ingen kilder kopieres av
migrasjonen. PK-er/legacyrader, notater, tags, bilder og øvrig data består.
Nye tabeller er ikke registrert i Admin eller eksisterende serializers/API.
Historikk/vokabular er immutable i ORM og SQL; FK/unique/domain-triggere verner
koblinger og kildeproveniens. Revers stoppes når noe av den nye tilstanden finnes.
Kode-rollback beholder additive tabeller/data/historikk, uten schema-reverse.

## Framtidige tjenestekontrakter

`SHARED_EDITORIAL_TAGS_ENABLED=False` som default og i eksempelkonfigurasjon.
Tjenestene krever også SHARING_ACCESS_ENABLED. Ingen aktive legacykall bruker
dem, og ingen frontend/rute kobles om. Begge taggtypers eksisterende visning,
søk/filtre, grønn eller gulgrønn merking og opprettelse/redigering består.
Framtidig UI bruker eksplisitt typevalg og eksisterende Editor-design.

`crm.services.shared_editorial_tags` gir:

- `read_catalog`: gjeldende agreement + aktivt medlemskap/domain og SHARED_MATCH.
- `create_shared_tag`: egen CREATE_SHARED_TAG-capability for eksplisitte
  redigererroller, samme domain/akseptkrav. Ingen assignment trengs for et
  vokabularbegrep. Eksakt navn gjenbrukes idempotent; slugkollisjon får suffiks,
  aldri automatisk sammenslåing av andre navn. Begrepsidentitet endres ikke.
- `read_profile_tags` / `read_internal_catalog`: READ_PRIVATE_OVERLAY med eksakt
  assignment/tenant/domain. Reader får ikke skriverettigheter. DTO-er har
  `kind=shared_editorial` eller `kind=internal`; type+ID er identiteten i UI.
- `get_revision` / `replace_tags`: expected opaque token, atomisk reautorisering,
  handlingstilpasset capability og minimal audit. Shared-endringer krever
  EDIT_SHARED_CORE, eller separat EDIT_PUBLISHED_CORE for publisert aktør.
  Private endringer krever WRITE_PRIVATE_OVERLAY og berører bare egen tenant.
  Tokenet dekker shared/egne private relasjoner, legacytaggtilstand og core-stamp.
  Ingen rå private navn/notater/kontaktdata i EditorialTagAudit.
- `public_shared_tags`: ren framtidig projeksjon av SharedEditorialTag på
  publisert Organization i eksakt domain, uten private/legacy-fallbacks.
  Den leser siste publiseringsvalg, feiler lukket ved legacydrift og brukes
  ikke av dagens PUBLIC. Den innfører ingen ny personpublisering.

Første feltkontrakt er opprettelse og valg/fjerning av taggkoblinger; ingen
shared-vokabular-rename-UI eller generell administratorplattform er levert.
Caller binder user_id fra autentisering og tenant/domain fra betrodd ruting;
klientpayload er aldri autorisasjonskontekst. Ingen grupper/staff/superuser gir shared grant. Domain-/user-/membership-/
profile-/assignmentlås og en siste SQL-klokkekontroll mot gjeldende agreement
holder autorisasjon, relasjonsendring og audit innen samme atomiske grense.
Auditfeil ruller tilbake. Databaseresponsfeil krever read-back, ingen blind retry.
Taggtabeller låses kort i felles orden; ingen nettverks-/provider-I/O i write.

## Operatørens private godkjenningsmanifest

Kildelisten ligger utenfor Git: `approval_reference`, eksakt domain og tenant-
identitet samt `sources` med id/tenant_id/name/slug/target. `target` er eksplisitt
begrepsnøkkel, ikke en navnegjetting. Bare kilder med identiske navn/slugs kan
ha samme godkjente målnøkkel. Alle andre beholder separat identitet. Ingen
trimming, normalisering, sletting eller flytting av legacydata. Ubrukte tags
bevares. Eksisterende InternalTag er aldri kilder eller shared-mål.

Source metadata, nåværende aktør-/personkoblinger og profile-domain må stemme.
Endrede/slettede godkjente kilder blokkerer planen. Nye tags i domain rapporteres
separat, utelates og klassifiseres ikke. Eksakte target-navn/slugs kan gjenbrukes;
andre navne-/slugkollisjoner blokkerer. Tidligere mappede kilder krever original
batch/read-back, ikke ny blind kopiering. Mapperen oppretter ingen assignments
eller domainbindinger. Profile-PK-er beholdes; felles relasjoner er unik union.

## Dry-run, apply og read-back

Minste private manifestform (bare syntetisk eksempel):

```json
{"approval_reference":"synthetic-owner-decision",
 "domain":{"id":1,"slug":"synthetic","name":"Synthetic"},
 "tenants":[{"id":1,"slug":"synthetic-tenant","name":"Synthetic tenant"}],
 "sources":[{"id":1,"tenant_id":1,"name":"Synthetic genre","slug":"synthetic-genre","target":"genre-1"}]}
```

Standard er READ ONLY / REPEATABLE READ:

```bash
python manage.py map_legacy_editorial_tags \
  --approval /private/operator/approved-tags.json \
  --environment staging --expected-database '<verified-postgresql-identity>' \
  --operator-id '<explicit-authorized-operator>' --code-baseline '<40-char-SHA>' \
  --plan-path /private/operator/tag-plan.json
```

Før 0042 er planen `READY_PENDING_SCHEMA` når kildene stemmer. Den kan kjøres
med source-pinnet modul i isolert, skrivebeskyttet operatørprosess uten API-deploy.
Delvis schema stopper. Dette tekniske førbeviset kan aldri brukes som senere
applyplan: etter schema kreves fersk READY-plan på riktig database/kode/scope.

Senere, separat autorisert apply bruker samme context/approval og
`--apply --expected-digest '<fresh-plan-digest>' --batch-id '<unique-id>'
--receipt-path /private/operator/tag-receipt.json` uten --plan-path. Den tar
READ COMMITTED, 5s lock/30s statement timeout, låser relevante tagg-/scope-
tabeller, replanlegger etter venting og avviser stale plan. Alle inserts,
kildeproveniens og COMMITTED_VERIFIED-kvittering er én transaksjon. Ingen
PREPARED-rad committes alene. Legacy/private data kontrolleres uendret.

Ved tapt svar: `--read-batch --environment ... --expected-database ...
--operator-id ... --batch-id ...`, eventuelt privat --receipt-path. Samme batch
med annet request-digest avvises. Eksakt replay returnerer varig commitbevis
og sammenligner kilder/mål; det utfører aldri nye inserts. Manglende batch er
ikke et retry-grant: verifiser identitet og lag ny plan før ny vurdering.
Planer/kvitteringer er no-clobber 0600 i operatøreid 0700-katalog utenfor Git.
CLI logger bare aggregater, blocker-koder og samlet digest, aldri profil-ID-er,
individuelle profilhashverdier, tagg-/notattekst eller databaseradfeil.

## Autoritetsovergang og levende redaksjonelle data

Legacy Tag/API/Editor/Admin/import og direkte ORM/SQL er fortsatt autoritative.
Et kopiert shared snapshot er ikke løpende synkronisering. Senere legacyendringer
rapporteres av read-back som drift. Shared profile-writes/projeksjon avviser
kopiert baseline som ikke lenger stemmer; replay gjenoppliver ikke slettede
legacykoblinger. Dette er ikke en revisjon/audit av alle gamle writes.

Før shared-writer aktiveres må legacy taggskrivere samlet overføres eller sperres:
TagViewSet, Organization/Person.tag_ids, Admin/M2M, import commit og direkte
ORM/SQL. Importens eksisterende tagg-/AI-katalog må følge godkjent scope.
Ingen gjensidig automatisk dual-write er innført. Eventuell re-konsiliering av
kopiert tilstand krever eksplisitt fersk plan og eget mandat; historisk union
kan ikke bli dagens autoritative relasjonssett uten kontroll.

Dagens PUBLIC-liste/detail/alias/HTML/søk/taggfiltre bruker fortsatt legacy-
kompatibiliteten. Full PUBLIC-target-cutover krever separat godkjent port og
samlet overgang til bare godkjente SharedEditorialTag. Private/unmapped tags
skal ikke slippe gjennom fallback eller rollback. Canonical writer, shared,
strict-tenant og private overlays aktiveres ikke av denne leveransen.

Første schema-/API-stagingetappe er nå teknisk verifisert som beskrevet øverst:
eksplisitt bare0042 uten generell migrate/post_migrate/contenttype- eller
permissionseed, med backup/fullverify/isolert restore og fersk dry-run. Reell mapping-apply og
writer-/PUBLIC-aktivering er egne fullmakter. Prosjekteiers redigering kan
fortsette; bare eventuelle framtidige låse-/applyvinduer varsles særskilt.


## Datert verifikasjon – 2026-11-28

Fersk READ ONLY / REPEATABLE READ-plan på verifisert stagingdatabase kl.
17:38 UTC: `READY_PENDING_SCHEMA`, 0 writes, ingen blocker-koder. 62/62 eksakte
kilde-ID/tenant/navn/slug stemte med godkjenningen, ingen nye kilder; 58 mål,
77 aktørkoblinger og 26 personkoblinger. Eksakte nåværende koblingssett og
private integritetsfingerprints ligger bare i den private planen utenfor Git.
Like historiske antall beviser ikke at alle koblinger er historisk identiske.

Source-pinnet modul fra `221d977f284b125c470088920b234a12979bda06`,
SHA-256 `97b4def3047368ccb3dc0b1f122561f15f0d27c4919be5ccf30193e065c27857`.
Samlet plandigest `afb3f5ca3fc3b3e900ffd9409b528ec9fa054023a3802c3e54664898dff6eae9`.
Dette er teknisk før-schema-evidens, ikke en senere godkjent skriveplan.
Modulen ble kjørt i isolert operatørprosess uten deploy, schema-/data-apply,
flaggoverstyring eller endring av eksisterende API-/frontendruntime.

Lokal, isolert PostgreSQL 16: full backend 818 grønne; etter siste avgrensede
servicekontroll 17 målrettede tester grønne. Frontend `ci:check`: 90 tester,
TypeScript og build grønne. Syntetiske bevis dekker 62→58, tapsfri union,
private navnekollisjoner, scope, samtidighet/stale, lock timeout, rollback,
tapt commit-svar/read-back/replay, audit og fortsatt legacy-/PUBLIC-kontrakt.
Separat review og siste head-/main-CI dokumenteres i leveransens GitHub-PR.
