# Kreative Norge CRM – dokumentasjon

## 2. januar 2027 · C7 v3

[Løpende, sperrede prøver hos Nord](status/IMPORT_C7.md) gjelder frem til dokumentert trygg flyt og dekning eller en reell hindring. Ingen ny eiertest er startet. Tidligere kriterier er historikk.

## Import 2.0 · C6

[Kjerneopplysninger og sene forslag](status/IMPORT_C6.md) følger [C5](status/IMPORT_C5.md). Se prosjektstatus og PR for faktisk leveranse.

## Import 2.0 · C4 v3

[Fra kilde til redigerbart felt](status/IMPORT_C4.md) supplerer C3. Ingen ny prøve.

## Import 2.0 · C3 versjon 6

[Prøveprotokoll og søkegrenser](status/IMPORT_C3.md) gjelder foran C2.
[Editor-klareringer](operations/EDITOR_C3_CLEARANCE.md) avgrenser eksterne bilder.

## Import 2.0 · Del C2

[Automatisk kildeoppdagelse og måleprotokoll](status/IMPORT_C2.md) og
[bildekvitteringer](status/IMPORT_C2_IMAGE.md) supplerer Del C1.
[ADR-014](decisions/ADR-014-IMPORT_MODEL_TRIAL.md) avgrenser bakgrunnsarbeidet.

Gjeldende rammer for utvikling og staging er dokumentert i [OpenAI-regnskap](operations/IMPORT_C1_BUDGET.md) og [Brave-regnskap](operations/BRAVE_BUDGET.md). Se [Del C1](status/IMPORT_C1.md) for tillatt prøve og målegrunnlag.

## 30. desember 2026 – Import 2.0 Del C1

[Kontrollgrunnlag, sperrer og prøvestatus](status/IMPORT_C1.md). Eldre notater er historikk.

## Import etter eiertest 76, 30. desember 2026

[Avbrudd, bevarte valg og kontrollgrunnlag](status/IMPORT_ETTER_76.md).
Verifisert staging etter retting er 3f98559 med skjema 0077.
Eierprøven er ikke godkjent. Eldre statusavsnitt er historikk.

## Staging 29. desember 2026 – Import 2.0

Staging kjører `bba1a9e` med skjema 0077.
[Resultater fra modellprøven](status/IMPORT_GLOBAL_RESULTATER.md)
viser sammenligningen av fem modeller og hva som gjenstår etter
femaktørjobben med Sol.
[ADR-014](decisions/ADR-014-IMPORT_MODEL_TRIAL.md) godkjenner Global
gjennom hele stagingperioden for de klarerte virksomhetskildene.
Se [prøveplanen](status/IMPORT_KI_PROEVE.md) og
[gjeldende prosjektstatus](status/PROJECT_STATUS_CURRENT.md) før ny eiertest.

## Historikk 28. desember 2026 – delt Editor og Import 2.0

Editor, API og importarbeider kjørte `8cc838bbc262` med skjema 0071.
[Kontrollen etter første brukertest](status/IMPORT_BRUKERTEST_2026-12-28.md)
dekker databevaring, gjenopptak, registeroppslag, søk og bilder.
[Veiledningen for Import](features/IMPORT.md) beskriver de tre importveiene.

[Forrige prøve av Editor og Import](status/EDITOR_STAGING_2026-12-28.md)
dekker de fire skjemaene, søk, tre berikelsesnivåer og én
upublisert prøveprofil med eget bilde. Eiers gjennomgang gjenstår.

Delt skriving,
[Import](https://staging.northernsound.no/import), analysearbeideren
og retensjon er aktive etter kontrollert overgang. Eldre jobber leses i
**Importoversikt → Tidligere importhistorikk** hos valgt kontor.
API-et har nå en [Google-klient](operations/IMPORT_V2_GOOGLE_SHEETS.md).
Egen innlogging og samtykke hos Google kreves for å lese et regneark.
De tidligere stoppunktene nedenfor gjelder som historikk.

[Tidligere importleveranse og eierbeslutninger](status/IMPORT_EDITOR_STAGING_2026-12-26.md).

## Fase 7C – samlet teknisk stagingverifisert – 2026-12-05

PR #161–162 er ordinært merget med grønne PR- og main-kontroller. Staging
kjører API og web på `265959f7` med 0062, 94 tabeller og tom migrasjonsplan.
Alle 93 gamle tabeller er bevart. Pre- og postbackup ble fullverifisert og
prøvd i hver sin nettverksisolerte PostgreSQL 16. Drift er tilbake.

Gjennomgang har varige planvalg og en syntetisk verifisert Editor-reise.
Alle 24 funksjonsgater er av. Reell import er HOLD. 7D følger ved egen bestilling.
[Staging, syntetisk verifikasjon og åpne porter](operations/PHASE7C_STAGING_VERIFICATION.md).

## Fase 7B – samlet teknisk stagingverifisert – 2026-12-05

7B-A–E er teknisk levert. Staging kjører API og web på `4238b28b`
med skjema 0061, 93 tabeller og tom migrasjonsplan. De 23 funksjonsgatene
er av. Reell import er HOLD. Neste etappe er 7C ved separat bestilling.

[Samlet verifikasjon og gjenværende porter](operations/PHASE7B_INTEGRATED_VERIFICATION.md).

## Historisk sluttpunkt for 7A – 2026-11-29

PR #150, #152 og #151 er separat reviewet, ordinært merget og har grønn siste
PR-/main-CI. API/frontend er `82e98419bd2e38ce3b6446b5478abb6a46a1e48d`.
Bare additive 0055–0056 er anvendt: 87 tabeller, tom restplan, tre nye tabeller
tomme og alle 53 gamle importjobber fortsatt workflow_version=1. Alle gamle
radverdier, bilder, media/static, tags, DB-container og ledger READY75 er bevart.
Privat importområde med eier root:root og mode 0700, API-only mount, recreate og koordinert Borg
med pre/post-fullverify og isolert PG16-restore er faktisk verifisert.

**Alle 15 tidligere gater og IMPORT_V2_ENABLED er OFF.** Ingen reell upload,
ny bruker/medlemskap/avtale/grant/assignment eller funksjonsaktivering. Godkjent
90-/30-dagers retensjonsretning er ikke implementert samlet retensjon; reell
upload er HOLD. Varslingsfrist, unntak og kvitteringsvarighet er fortsatt åpne.
Bildeprøver med reell Borg/SSH viser median 174,5 ms approval, 18,898 s etterarbeid
og 19,594 s klikk→idle; 95–96 % av API-etterarbeidet ligger i reserve+activate.
Dette er isolert diagnose, ikke eksakt stagingkausalitet eller optimalisering.
Skrivepausen er over og timere/normal drift er gjenopprettet.

[Samlet verifikasjon og presise porter](operations/PHASE7A_STAGING_VERIFICATION_2026-11-29.md).

## Historisk 6C-sluttpunkt før 7A – 2026-11-29

PR #145–148 er separat reviewet/re-reviewet, ordinært merget og har grønn siste
PR-/main-CI6/6. API/frontend er `48adc0db1005079e8522187c63ecafc3f0bbd50c`. Bare additive0052–0054 er
anvendt én gang:84 tabeller, tom restplan og12 nye semantiske tabeller tomme.
Alle72 gamle tabellers registrerte verdier, relasjoner, timestamps og stamps,
gamle migreringsrader og målt gammelt schema er bevart.

Global Place/kildeidentitet, OrganizationPlace/PersonPlace, kontrollert søk/
create/reuse, legacykandidater,16 geografiske regler og utenlandsk/uavklart utfall,
responsiv Editor og additiv API/felles tekstlig PUBLIC er implementert/testet.
Siste PR-CI:1003 backendtester (ett etablert skip), frontend93/TS/build,
78 eksisterende Chromium-regresjoner og3 separate faktiske API/PG16-stedsreiser
på1280/390px. Faktisk syntetisk PUBLIC viser SSR/SSB-tekst/kreditering uten privat
sted eller overflow på begge bredder. Dette er ikke ny visuell eieraksept.

**Alle ni eksisterende og seks nye gater er effektivt/varig OFF.** Ingen reell
Place-/relasjonsbackfill, mapping, cutover, publisering, assignment, bruker,
medlemskap, avtale eller grant er opprettet. Aktiv legacy Editor/PUBLIC og gamle
stedsfelt består. Privat fresh shadow: 128 aktører/157 personer; aktørkandidater
88, review 37, tomme 3;
personkandidater 113, review 30, tomme 14.
Alle er mapping_approved=false/writes0, ingen profil-ID-er eksportert.

Fersk baseline etter varslet skrivefrys, pre/post-backup/fullverify, isolert PG16-
restore, HTTPS/PUBLIC/bilder/tags/Brave og uavhengig runtimekontroll består.
Media/static, DB-container, miljø/dependencies og ledger READY75 er bevart.
Normal drift/timere er gjenopprettet og skrivepausen er over. Dokumentasjonsmerge
deployes ikke. Stedskjernen er teknisk klar som grunnlag for senere STEDER/
Import2.0 og separat KART-V1; ingen av disse er startet. Reell autorisasjon,
godkjent fersk mapping og offentlig cutover er fortsatt egne porter.
[Kontrakt, sanitert evidens og gjenværende porter](operations/STRUCTURED_PLACES.md#samlet-teknisk-stagingverifisering--2026-11-29).

## Historisk 6B-sluttpunkt før 6C – 2026-11-29

PR #140–143 er separat reviewet, ordinært merget og har grønn PR-/main-CI 6/6.
API og frontend er `efba394f7107ce80001cb02feeb8158b3ee33a2e`. Kun additive
0049–0051 er anvendt én gang: 72 tabeller, tom restplan, tre nye tabeller tomme
og alle nye felt på gamle kontakter/koblinger NULL. Alle 69 gamle tabellers
registrerte felt, relasjoner, tidsstempler og stamps er bevart.

Kontaktkjernen, atomisk eksisterende-/ny-person-lagring, responsiv Editor og
felles API/HTML/preview-kontaktresolver er implementert og testet. Lokal PG16:
944 backendtester før formatretting, ett forventet opt-in-skip, og 8 kontakt-
PUBLIC-tester etter retting; frontend 93/TypeScript/bygg,
28 Chromium-regresjoner består, inkludert tre faktiske kontaktreiser mot API/PG16
på desktop 1280 og mobil 390. Tap av commitsvar og samtidig endring er prøvd i nettleser.

**Alle ni gater er av, inkludert de sju fra 6A.** Ingen kontaktmapping,
tittelkopi, reell publiseringsendring, medlemskap, avtale, image-home eller
notatoverlay er opprettet. Legacy Editor og PUBLIC er fortsatt aktive.
Fersk privat shadow viser forventet forskjell mot umappet target, ikke cutover:
169 personkoblinger/187 kanalforekomster/80 titler i legacy, target 0;
ingen nye offentlige kanalforekomster. Fersk API-før/etter er lik; HTML er lik
etter normalisering av mellomliggende whitespace mellom tagger.

Pre/post-backup, fullverify, isolert PG16-restore av alle målte rader/schema,
HTTPS/bundle, bilder/tags/Brave og uavhengig runtimekontroll består. Media/static,
DB-container, miljø, dependencies og ledger READY75 er bevart. Normal drift og
timere er gjenopprettet; skrivepausen er over. Dokumentasjonsmerge deployes ikke.
Kontaktkjernen er teknisk klar som grunnlag for 6C;6C er ikke implementert eller
startet. Reell kontakt-/PUBLIC-cutover krever konkret godkjent mapping og
aktiveringsmandat. Full eksport/feltdropp i ADR-005 gjenstår til senere leveranser.
[Kontrakt, bevis og presise eierporter](operations/CONTACT_RELATIONS.md#samlet-teknisk-stagingverifisering--2026-11-29).


## Historisk 6A-sluttpunkt før 6B – 2026-11-29

Den autoriserte taggmappingen er utført: 62 kilder → 58 begreper, 77 aktør- og
26 personkoblinger, 62 proveniensrader og én COMMITTED_VERIFIED-batch. Legacy og
InternalTag er bevart. B/C/D1–D4 er implementert, separat reviewet, merget og
teknisk stagingverifisert med nødvendige PostgreSQL-/frontend-/nettlesertester.

Siste API er PR #137-merge `d010cc6549593ef0e2b2f5b9a12769e536c930e4`.
Frontend/container/bundle er uendret fra PR #136-merge
`0eb7675f9fbfb90396f081f1904a69d0b1865233`. Schema er gjennom 0048, 69 tabeller
og tom restplan. Siste kode-PR/main-CI er grønne, 6/6; 907 backendtester OK,
ett forventet opt-in-skip. Bare de to tilsiktede SQL-funksjonene endret i 0048;
alle gamle data, relasjoner, tidsstempler, stamps og øvrig målt schema består.

**Alle sju tilgangs-/writer-/notat-/tagg-/PUBLIC-targetgater er fortsatt av.**
Ny initial cutoverkontroll er READ ONLY-verifisert som False. Memberships,
avtaler/aksepter/fullmakter, authority, homes, nye audits, overlays og
notatkopibatcher er fortsatt tomme. Legacy Editor/API/Admin/import og dagens
PUBLIC er fortsatt autoritative og fungerer videre. Brave er bare for eier.
Dette er teknisk grunnmur, ikke aktivert delt CRM eller lukket reell notatflytting.

Normal stagingdrift og timere er gjenopprettet etter ferske pre/post-backups,
fullverify, isolert PG16-restore og uavhengig HTTPS/runtime/read-back. Ingen
reelle testwrites, notatkopi, home-transfer, nye rettigheter eller aktivering.
Dokumentasjonsmerge skal ikke deployes. Kontakt-/relasjonsarbeid i 6B kan
planlegges/implementeres avgrenset etter ADR-011; det er ikke startet automatisk.
[Detaljert sluttbevis og gjenstående porter](architecture/DATA_MODEL.md#d4--teknisk-stagingverifisert-og-samlet-6a-leveranse-2026-11-29).

## D3 – teknisk stagingverifisert, fortsatt inaktiv 2026-11-29

PR #136 / API og frontend `0eb7675f9fbfb90396f081f1904a69d0b1865233` og kun0047
er stagingverifisert etter separat review/re-review og grønn PR/main-CI 6/6.
893 backendtester i siste PR-CI; frontend91, TS/build,23 relevante Chromium-
reiser og siste6 med pending/UUID-read-back består.68 gamle tabellers felt,
relasjoner, timestamps og stamps er bevart;69 tabeller, ny audit tom, tre nye
metadatafelt på gamle bilder NULL, tom restplan. Sju gater effektivt/varig av.

Pre/post-backup/fullverify/isolert PG16-restore og uavhengig HTTPS/runtime-
readback består. Editor/PUBLIC/bilder/Brave, media/static og ledger READY75
består; timere normale. Ingen reelle bildevalg, home/assignment/transfer,
rettigheter, avtaler, notatkopi eller aktivering. Samlet cutoververn følger som
separat D4; det samlede mandatet fortsetter, og eierens avtalte pause består.
Dokumentasjonsmerge skal ikke deployes.
[Presis kontrakt og sanitert evidens](architecture/DATA_MODEL.md#d3--teknisk-stagingverifisert-privat-bildebro-2026-11-29).

## D2 – teknisk stagingverifisert, fortsatt inaktiv 2026-11-29

PR #134 / API og frontend `0034a64d08499813344c35bb78f494b19d884ecd` og kun0046
er stagingverifisert etter separat review og grønn PR/main-CI 6/6 (882 backend-
tester i PR-CI). Tre nye tabeller er tomme;65 gamle tabellers data/stamps/
relasjoner og øvrig målt schema består.68 tabeller og tom restplan. Sju gater av.

Første preflight stoppet på operatørleserens argumentlengde før PostgreSQL-leseren eller
API-stans. Samme leser via stdin ble separat reviewet; fersk baseline og pre/post-
backup/fullverify/isolertrestore består. Editor/PUBLIC/bilder/Brave, media og
ledger READY75 er bevart, timere normale. Ingen reell home/assignment/transfer,
rettighet, notatkopi eller aktivering. Privat image-bridge og samlet cutoververn
følger videre i D; samlet A–D-mandat fortsetter. Ingen deploy av dokumentasjonsmerge.
[Presis modell-/driftskontrakt og sanitert evidens](architecture/DATA_MODEL.md#d2--teknisk-stagingverifisert-metadata-ingen-reell-image-home-2026-11-29).

## Leveranse D1 – teknisk stagingverifisert, fortsatt inaktiv 2026-11-29

PR #132 / API og frontend `bca898e04529cfdb1701928ca7a9ac416071a76f` og kun0045
er stagingverifisert etter separat review og grønn siste PR-/main-CI 6/6.
Siste PR-CI:869 backendtester; lokalt frontend91 og22 Chromium desktop/mobil.
63 gamle tabellers data/stamps/relasjoner består;65 tabeller etter0045, begge
nye historikktabeller tomme. Sju gater av og ingen authority/rettigheter/notatkopi.

Første etterkontroll stoppet på to tilsiktede constraint-trigger-katalograder;
ingen gamle raddata endret.0045 ble beholdt og aldri gjentatt. Rettet kontroll
ble separat reviewet; endelig kode-only-vindu har fersk65-tabellbaseline og
pre/post-backup/fullverify/isolertrestore. Editor/PUBLIC/bilder/Brave, media,
ledger READY75 og normale timere består. D2 image-home/assignments og samlet
aktiveringsport gjenstår. Samlet A–D-mandat fortsetter; ingen cutover.
[Presis kontrakt og sanitert stagingbevis](operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-29).


## Leveranse C – teknisk stagingverifisert, fortsatt inaktiv 2026-11-29

PR #130 / API `cfa9bc628e784391b65143deea083d4ea95d2fc2` og kun SQL0044 er
stagingverifisert etter separat review og grønn PR/main-CI 6/6. Frontend PR #128
og samme web-/DB-containere består. Alle63 tabellers gamle data/stamps/relasjoner
og øvrig målt schema er bevart; bare én migrasjonsrad/to SQL-funksjoner endret.
Sju gater av, authority/audit/medlemskap/avtaler/notatoverlays0.

Fersk privat READ ONLY-shadow er SHADOW_MATCH/writes 0:62→58,77/26 koblinger,
122 publiserte aktører,0 nye/endrede kilder/blokkere. Ingen aktiveringsfullmakt.
Editor/PUBLIC/bilder/Brave, media/static og ledger READY75 er bevart. Pre/post-
backup/fullverify/isolertrestore og uavhengig HTTPS/runtime/timere består.
C-vindu avsluttet; D fortsetter i samme samlede mandat. Ingen cutover/notatkopi.
[Presise bevis og aktiveringsgrenser](features/PUBLIC.md#leveranse-c--teknisk-stagingverifisert-target-fortsatt-av-2026-11-29).

## Leveranse C – canonical PUBLIC-kode, fortsatt inaktiv 2026-11-29

Denne avgrensede kodeleveransen etablerer én targetprojection for API/HTML/søk/
filtre, SQL0044-fence mot stale taggkopi og privat read-only shadow. Ny gate er
av; ingen authority, reell writer eller PUBLIC-cutover. B er stagingverifisert,
C sin review/CI/staging er nå verifisert som dokumentert ovenfor.
D fortsetter innen samme samlede mandat; managed core/notater/image-home og
reelle eksterne tilgangsporter er ikke ferdigmeldt.
[Kontrakt, kompatibilitetsgrense og validering](features/PUBLIC.md#leveranse-c--inaktiv-canonical-målprojeksjon-2026-11-29).

## Fase 6A leveranse B – teknisk stagingverifisert, gater av 2026-11-28

PR #128 er ordinært merget til `ed6a155b1da81814dc0582f2611552198a43faef`;
PR-/main-CI er SUCCESS6/6 etter separat review/re-review. API/frontend fra samme
merge og kun0043 er stagingverifisert. Ny authoritytabell og audit er tomme;
seks gater fortsatt av. Dette er inaktiv typed-tag-reise/legacygrense, ikke ferdig
managed core, PUBLIC-cutover eller tilgangsaktivering. C/D gjenstår.

Alle tidligere data/stamps/tidsstempler, private tags/notater, A-kopi58/77/26/62/1,
bilder/Brave og hele ledgerbytes er bevart. Første preflightstopp og senere
catalogtallfeil ble rettet/re-reviewet;0043 ble beholdt ved kode-rollback og aldri
gjentatt. Endelig kodevindu bevarer alle63 tabellers data/målt schema. Backup/
fullverify/isolertrestore, HTTPS og normal timer-/driftstilstand er grønne.
Ingen reelle profiltestwrites, rettigheter eller notatkopiering.
[Presise bevis og grenser](operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-28).
Dokumentasjonsmerge deployes ikke. Samlet A–D-mandat fortsetter.


## Fase 6A leveranse A – taggmapping utført og verifisert 2026-11-28

Samlet eiermandat autoriserer A–D i separate leveranser. **A er nå teknisk
stagingverifisert:** eksisterende `map_legacy_editorial_tags` er kjørt én gang med
fersk READY-plan, batch `phase6a-tags-20261128-a-01` og uavhengig read-back fra
ny prosess/databaseforbindelse: COMMITTED_VERIFIED, source_matches/targets_match.
62 kilder→58 begreper, fire eksakte sammenslåinger, 77 aktør-/26 personkoblinger;
62 proveniensrader, én batch og null EditorialTagAudit. Ingen nye/endrede kilder.

Alle gamle 56 tabellers rader, profiler/stamps/tidsstempler, legacykoblinger,
InternalTag, øvrig schema/migrasjonshistorikk, media/static og hele ledgerbytes
består. Kun tilsiktede inserts i seks måltabeller. Safety READY75→75, seks gater
av og 0 medlemskap/avtaler/canonical audit/notatoverlays består. PUBLIC/bilder/
Brave-eiergrense er uendret, ingen providerkall eller reelle profiltestwrites.

API er uendret på `4e84d7f04c20ece2b5491a04dcfe8259f6d40bd6`, frontend PR #121,
samme API-/web-/DB-containere og schema0042/tom restplan. Pre/post-backup,
fullverify/isolert PostgreSQL16-restore og HTTPS er grønne; API/timere normale.
[Operatørbevis og grenser](operations/SHARED_EDITORIAL_TAGS.md#leveranse-a--godkjent-mapping-utført-2026-11-28).
B–D i det samlede mandatet gjenstår; ingen shared-/writer-/PUBLIC-aktivering
eller reell notat-/image-home-flytting inngikk i A. Legacy er fortsatt autoritativt.


## Shared editorial tags – teknisk stagingverifisert, inaktiv 2026-11-28

PR #125 / API `4e84d7f04c20ece2b5491a04dcfe8259f6d40bd6` og kun 0042 er
verifisert i staging. Seks nye tabeller er tomme, 30 constraints/syv triggere/to
funksjoner kontrollert og restmigrasjonsplan tom. Frontend PR #121, DB-container,
miljø/dependencies, bilder/Brave og øvrig infrastruktur er bevart. Seks gater av.

Fersk CLI-plan er READY/writes 0: 62 kilder→58 begreper, fire godkjente grupper,
77 aktør-/26 personkoblinger, ingen nye/endrede kilder eller blockers. Digest og
private plandetaljer er utenfor Git. Alle 62 tabellers eksisterende data/stamps/
relasjoner/migrasjoner og målte schemaobjekter er bevart i endelig kontrollvindu;
InternalTag og private koblinger består. Ingen mapping-apply, profiltestwrites,
ny avtale/medlemskap, writer-/PUBLIC-cutover eller aktivering.

Første vindu ble avbrutt av operatørens sorteringskontroll; API ble tilbakeført
uten schema-reverse. Eierbekreftet bilderedigering under pausen er bevart og
inngår i ny baseline, safety READY75→75. Endelige pre/post-backup/fullverify/
isolert PostgreSQL16-restore og ekstern HTTPS/bundle/bildekontroll er grønne.
Timere er normale og skrivepausen opphevet. [Faktisk evidens, bevisgrenser og
neste separate applygate](operations/SHARED_EDITORIAL_TAGS.md#teknisk-stagingverifisert-fortsatt-inaktiv--2026-11-28).
Ingen ny generell kartlegging eller omkamp om vedtatt taggpolicy trengs.
Dokumentasjonsmerge gir ingen deploy. Fase 6A er ikke lukket.


## Fase 6A – godkjent shared tagggrunnmur, kodeleveranse 2026-11-28

Eier har godkjent alle 62 historiske Tag-kilder som Shared editorial og fire
sammenslåinger til 58 begreper; Sami/Sápmi er separate. Private InternalTag er
uendret. Additiv 0042 gir tom domain-vokabulartabell, aktør-/personrelasjoner,
kildeproveniens, atomisk batchbevis og audit. Ingen migreringsseed/data-apply.

Inaktive servicekontrakter bruker eksplisitt capability/domain/aksept/assignment,
expected token og audit uten rollefallback. SHARED_EDITORIAL_TAGS_ENABLED er
fortsatt av. Eksisterende Editor/PUBLIC/bilder/Brave/import består. Ingen ny
shared-UI/API-rute, stagingdeploy, schema-apply, reell kopiering eller aktivering.
Plan/apply/read-back er operatørstyrt; kildeendringer gjør kopien til historisk
tilstand, ikke en skjult synkronisering. [Kontrakt](operations/SHARED_EDITORIAL_TAGS.md).

Fersk avgrenset stagingkontroll 28.11 fant samme 62 kildeidentiteter, ingen nye
eller endrede ID-/tenant-/navn-/slug-kombinasjoner og fortsatt 77 aktør-/26
personkoblinger. Dette beviser ikke historisk likhet av selve koblingssettene.
Dagens eksakte koblinger skal ligge i privat dry-run-plan; staging-apply og alle
aktiveringer krever senere separat mandat. Lokal test/review/PR/CI følger
leveransens GitHub-status. Fase 6A er ikke lukket.

## Fase 6A trinn 10 – canonical PUBLIC-identitet, teknisk stagingverifisert 2026-11-15

[PR #123](https://github.com/fredrik-stack/kreative-norge-crm/pull/123) er deployet
API-only fra `c602e229e6e637aa50c412f598b9e2f7c6d8f3d9`. Frontend er uendret på
`4d2740043c73ed1b560876585ebdb5ce743891d3`, DB-container og schema 0041 består med
tom migrasjonsplan. Ingen schema-/data-apply eller PUBLIC-target-cutover.

PUBLIC-API gir additivt `canonical_id = Organization.pk` på 122 publiserte
aktører. Tre ID-detaljer (én uten org.nr.), to entydige org.nr.-aliaser,
HTML-ID/301, manglende alias/ID og to upubliserte ID-er er kontrollert. Kun
canonical_id er lagt til sammenlignede API-responser; øvrig payload og normalisert
HTML består. Ingen tvetydige aliaser fantes i staging; multiassignment og
konflikter gjenbruker PR #123s grønne syntetiske bevis, uten nye stagingprofiler.

Fersk baseline etter varslet skrivepause beviser alle 56 tabellers rader,
relasjoner, tidsstempler, stamps, migrasjonshistorikk og målte schemakataloger
bevart. Editor-/session-/Admin-lesing, bilder, interne tags/notater, Brave kun
eier, media/static og hele safety-ledger er bevart, READY 73→73. Fem gater av.
Pre/post-backup/fullverify/isolert restore og eksterne HTTPS-/bundle-/bildekontroller
er grønne; timere er normale og redigering frigitt. Ingen reelle testwrites.

[Kontrakt, sanitert evidens og bevisgrenser](features/PUBLIC.md#canonical-public-identitet--teknisk-stagingverifisert-2026-11-15).
Full målprojeksjon, publication authority og eiergodkjent legacytaggmapping
gjenstår. Fase 6A er ikke lukket. Dokumentasjonsmerge utløser ingen deploy.

## Interne tags i «Søk tag» – stagingverifisert 2026-11-15

[PR #121](https://github.com/fredrik-stack/kreative-norge-crm/pull/121) er levert
frontend-only fra `4d2740043c73ed1b560876585ebdb5ce743891d3` etter separat
review/re-review og grønn PR-/main-CI, 6/6. «Søk tag» foreslår og filtrerer både
vanlige og tenantens interne tags på aktør/person. Merking/type+ID skiller like
navn/slugs/ID-er; intern merking er #C8FA00/#000. Sen navnekollisjon revurderer
automatisk valg, mens faktiske muse-/tastaturvalg beholdes. Valgfri katalog-403
kaster ikke ut Editor/utkast; reell 401 og øvrig auth-feilflyt består. Reset og
tenantbytte tømmer valgt tagg og tekst. Generelt fritekstsøk er uendret.

API er fortsatt `b63b7e486c8c2d39c053d5eecd7606f1814204da`, samme API-/DB-container og
schema 0041/tom restplan. Alle 56 tabellers rader, relasjoner, notater/tags,
stamps/tidsstempler/migrasjonshistorikk, registrerte schemaegenskaper, media/static,
PUBLIC og hele safety-ledger er bevart i ferskt kontrollvindu, READY71→71.
Privat GET-katalog er leseverifisert for 7 tenants/8 tags, med no-store og
anonym/no-role-avvisning. Ingen nye serverrettigheter, migrasjon, reelle writes,
providerquery eller aktivering; fem gater av og Brave kun eier. Pre/post-backup,
fullverify/isolert restore, HTTPS-bundle og normale timere er grønne; pausen er
opphevet. Lokal frontend 90/TS/bygg og åtte syntetiske browserregresjoner er grønne.
[UI-kontrakt og sanitert evidens](features/UI_6_FELLES_SPEC.md#interne-tags-i-søk-tag--2026-11-15). Ingen ny visuell eieraksept eller
neste produktfase påstås. Dokumentasjonsmerge utløser ingen ny deploy.

## Kategorisammendrag i profil – stagingverifisert 2026-11-15

[PR #119](https://github.com/fredrik-stack/kreative-norge-crm/pull/119) er levert
frontend-only fra `797f69acb059a4aaa85168f5f0850a618ee4ae23` etter separat review
og grønn PR-/main-CI, 6/6. Underteksten i aktørens og personens «Kategorisering
og tags» viser gjeldende hovedkategori, underkategori, vanlige tags og separat
merkede interne tags. Endring/tømming følger utkastet uten autosave. Tommelding:
«Ingen kategorier eller tags valgt». Kun visning; lagrede verdier er uendret.

API er fortsatt `b63b7e486c8c2d39c053d5eecd7606f1814204da`, schema 0041 og tom
restplan. API-/DB-container, miljø, dependencies og infrastruktur er bevart.
Fersk baseline etter varslet pause bekrefter alle 56 tabellers rader,
relasjoner/timestamps/stamps/migrasjonshistorikk og registrerte schemaegenskaper,
media/static, PUBLIC og hele safety-ledger uendret, READY71→71.
Ingen migrasjon, reelle profiltestwrites eller ny aktivering; fem gater av og
Brave kun eier. Pre/post-backup/fullverify/isolert restore og HTTPS-bundle er
verifisert; normale timere og redigering er gjenopprettet.

[UI-kontrakt og sanitert evidens](features/UI_6_FELLES_SPEC.md#kategorisammendrag-i-profil--2026-11-15). Lokal frontend87/TS/bygg og to
syntetiske browserregresjoner er grønne. Stagingkontrollen er skrivebeskyttet;
ny visuell eieraksept påstås ikke. Siste innmeldte UI-funn er teknisk rettet;
ingen neste produktfase er startet. Dokumentasjonsmerge gir ingen ny deploy.

## Editor-bilder og interne tags – stagingverifisert 2026-11-15

[PR #117](https://github.com/fredrik-stack/kreative-norge-crm/pull/117), eksakt
API/frontend `b63b7e486c8c2d39c053d5eecd7606f1814204da`, er levert etter separat
review/re-review og grønn PR-/main-CI,6/6. Normal sRGB-status vises ikke som rødt
varsel; Editor viser aktørnavn ved fallback. Aktive fullpreviews hentes ved behov,
og publisert state deler én projeksjon. Ingen bestemt ny lagringstid loves.

Historiske interne tags for aktør/person er tilbake i gulgrønn/svart med
uttrykkelig eiergodkjent, tenantavgrenset legacy-Editor-tilgang. Ingen Tag-mapping
eller PUBLIC/provider/import/matching-eksponering. Kun 0041 er anvendt: alle tre
historiske tabeller adoptert uten DDL/raddataendring; bare én migrasjonsrad ny.
Fersk baseline etter varslet pause bekrefter gamle rader/timestamps/stamps,
relasjoner, registrerte schemaegenskaper, media/static og safety-ledger bevart.
8 interne tags/104 aktørkoblinger/131 personkoblinger er leseverifisert.
122 publiserte Editor-previews er like PUBLIC (22 asset/100 fallback).
READY63→63, fem gater avslått, Brave kun eier; ingen reelle profil-/bilde-/taggtestwrites.
Pre/post-backup/fullverify/isolert restore, faktisk HTTPS-bundle og normale timere
er grønne. Skrivepausen er opphevet. Ingen ny visuell eieraksept påstås.
[Kontrakt, sanitert evidens og syntetisk kontrollgrunnlag](architecture/SECURITY_AND_ROLES.md#editor-bilder-og-historiske-interne-tags--2026-11-15).
Dokumentasjonsmerge deployes ikke. Eldre daterte tall er historisk evidens.

## Bilderedigering etter desktoptest – stagingverifisert 2026-11-14

[PR #115](https://github.com/fredrik-stack/kreative-norge-crm/pull/115), eksakt
API/frontend `67a95ada57344932a667d6f58b612e66c7fc2a5f`, er levert etter separat
review og grønn PR-/main-CI,6/6. Små gyldige bilder resamples til onlineformatene;
alle fire kilder er tilgjengelige ved bildebytte. Brave har kompakt søk,
eksplisitte egne taggvalg og fokus på første nye bilderad. Upload støtter drop.
Samlet rettighetsbekreftelse og aktørens publiseringsvalg består.

Ingen migrasjon/data-apply. Fersk baseline etter varslet pause bekrefter alle56
tabellers rader/stamps, kontrollerte schemaobjekter og media/static/ledger uendret.
122 publiserte Editor-previews er like PUBLIC (11 asset/111 fallback); privat
preview, eksakt scope og eierbegrenset Brave-context er leseverifisert. READY37→37,
fem gater av og ingen reelle profil-/bildewrites. Pre/post-backup/fullverify/
isolert restore, faktisk HTTPS-bundle og normale timere er grønne.
[Kontrakt, sanitert evidens og syntetisk kontrollgrunnlag](architecture/SECURITY_AND_ROLES.md#bilderedigering-etter-desktoptest--2026-11-14).
Pausen er opphevet. Ingen ny visuell eieraksept påstås; dokumentasjonsmerge
deployes ikke. Tidligere daterte runtime-/testtall nedenfor er historikk.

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
[Kontrakt, sanitert evidens og kontrollbilder](architecture/SECURITY_AND_ROLES.md#samlet-bildebekreftelse-og-zoom-ut--2026-11-08).

[Varig eierregel](development/WORKFLOW.md#levende-redaksjonelle-stagingdata--eierregel-2026-11-08)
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
[Kontrakt, sanitert evidens og bevisgrenser](architecture/SECURITY_AND_ROLES.md#avgrenset-bilderetting--2026-11-08).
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
[Kontrakt, sanitert evidens og bevisgrenser](architecture/SECURITY_AND_ROLES.md#editor-bildepublisering-og-en-brave-konto--kodeleveranse-2026-11-08).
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
[Detaljert evidens, kontrakt og neste separate gate](architecture/SECURITY_AND_ROLES.md#streng-tenantmodus--stagingverifisert-med-gaten-av-2026-11-08).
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
[Kontrakt, tester, oppstart og rollback](architecture/SECURITY_AND_ROLES.md#streng-legacytenanttilgang--implementasjonskontrakt-2026-11-08).


## Første tilgangsreise – teknisk stagingverifisert, inaktiv 2026-11-08

PR #105 / eksakt API/frontend `8cc160e84162e94c11069e1ab52683496753e71a`
og bare0039 er levert etter grønn main-CI42488491185,6/6. Tre nye historikktabeller
er tomme,17 constraints/fem triggere/én kildeidentisk funksjon er verifisert.
Ny juridisk kolonne er kontrollert separat; migrasjonsplanen er tom.
[Mandat, faktisk evidens og grenser](architecture/SECURITY_AND_ROLES.md#stagingverifisering-av-første-tilgangsreise--2026-11-08).

Forvaltning/shared/writer/notat er effektivt/varig av. Faktisk HTTPS/browser
bekrefter skjult meny, direkte avslått tilgangsside/context og lesebasert
medlemskaps-Admin; øvrig autentisert API/Admin/session og PUBLIC består.
Alle gamle data i53 tabeller og canonical-stamps er bevart; medlemskap0→0,
avtalehistorikk/canonical audit/overlays/batch fortsatt0. Miljø, avhengigheter,
DB-container, media/static og safety READY/cursor13 er uendret. Pre/post-backup,
fullverify/isolert restore og normal timerstatus er grønne.

Ingen reell forvaltningsstate, profiltestwrites, notatkopi/-plan eller aktivering.
Dokumentasjonsmerge utløser ingen deploy. Legacyautoritet og aktiveringsporter
består; ingen ny produktetappe er startet. Tidligere «ingen staging» gjelder
kodeleveransens opprinnelige mandat, ikke denne senere driftsetappen.


## Første tilgangsreise – lokal kodeleveranse 2026-11-08

Eiergodkjente, separate forvaltningsfullmakter er presisert i ADR-011 §9a.
Additiv0039, kontrollert sentral utpekning, scoped medlemskapsforvaltning,
juridisk referert avtalepublisering og eksplisitt egenaksept/tilbakekalling har
serveroperasjoner og en liten Editor-flate. Gammel medlemskaps-Admin er read-only.
Ny `ACCESS_MANAGEMENT_ENABLED` er default av, sammen med writer/shared/notat.
Ingen reelle medlemskap, avtaler, aksepter, fullmakter eller data-apply; ingen
stagingdeploy. [Kontrakt, oppstart, tester og bevaringsgrenser](architecture/SECURITY_AND_ROLES.md#forvaltningsfullmakter-og-første-tilgangsreise--2026-11-08).
Separat review/PR/ordinær merge og CI følger GitHub. Eksisterende legacytilgang
og fallback må fortsatt samordnes før aktivering; hele 6A er ikke ferdig.


## ADR-011 trinn 9 – teknisk stagingverifisert, inaktiv writer 2026-11-08

API-kode `06e6594` og bare0038 er levert med tom canonical audit og tre avslåtte
gater. Gamle data er bevart; nye UUID-stamps på128 aktører/157 personer er
separat kontrollert metadata. Ingen stagingtestwrites eller aktivering.
Pre/post-backup/fullverify/isolert restore, safety og timere er grønne.
[Faktisk evidens og bevisgrenser](architecture/SECURITY_AND_ROLES.md#stagingverifisering-av-trinn-9--2026-11-08).
Legacyautoritet består; eldre kodeleveranse og daterte bevis nedenfor er historikk.


## ADR-011 trinn 9 – inaktiv canonical writer, 2026-11-08

Additiv0038 og en smal writer for Organization navn/beskrivelse og Person navn
forbereder atomisk reautorisering, expected revision og audit. Begge gater er
av; ingen aktive ruter eller staging er endret. UUID-stamp beskytter mot gamle
writes innen feltkontrakten, mens canonical teller bare teller nye servicewrites.
[Kontrakt og gjenværende overgang](architecture/SECURITY_AND_ROLES.md#adr-011-trinn-9--inaktiv-canonical-writer-2026-11-08).


## ADR-011 trinn 8 – teknisk stagingverifisert, inaktivt 2026-11-07

API-kode `d410e8e` og bare0037 er levert med tomme historikktabeller, 22 validerte
constraints, 11 triggere og fire verifiserte funksjoner. Shared-/notatgater er av;
ingen avtaler/aksepter, notatkopiering eller kopiplan. Eksisterende data/runtime,
pre/post-backup/fullverify/isolert restore og timere er grønne. Staging har0
medlemskap; ingen er opprettet. [Faktisk evidens og grenser](architecture/SECURITY_AND_ROLES.md#stagingverifisering-av-trinn-8--2026-11-07).
Ingen aktivering eller ferdigmelding av trinn7/hele trinn8/6A. Daterte eldre
avsnitt nedenfor beskriver opprinnelig kodeleveranse og tidligere staging.

## ADR-011 trinn 8 – inaktiv tilgangsgrunnmur, 2026-11-07

Additiv0037, versjonert avtale-/aksepthistorikk, tilbakekalling, atomisk audit og
eksplisitte medlemskapsbaserte capabilities er kodeleveransen. Ingen shared
lesere/skrivere, avtaleaksept, notatkopiering eller staging i dette mandatet.
[Kontrakt og leveransegrenser](architecture/SECURITY_AND_ROLES.md#adr-011-trinn-8--inaktiv-tilgangsgrunnmur-2026-11-07).


## Legacy-notatkopiering – stagingverifisert uten kopiering 2026-11-07

PR #99 / kode `48ac597` er API-only deployet med bare additiv0036, tom
migrasjonsplan, tomme batch-/overlaytabeller og gate av. Én read-only-plan ga
READY/writes 0:13 kandidater (7 tekst/6 tomme), 272 NULL utelatt. Eksisterende data,
miljø, frontend/DB og safety er bevart; pre/post-fullverify/isolert restore og
timere er grønne. [Faktisk evidens og korrigert driftsforløp](operations/TENANT_NOTE_OVERLAYS.md#stagingverifisering-2026-11-07--schema0036-gate-av).
Ingen reell kopiering, applygodkjenning, autoritetsovergang eller fullført 6A.

## Admin bare på desktop – eierføring 2026-11-07

Prosjekteier har gjennomgått og godkjent øvrige endringer i PR #94–96, med ett
korreksjonskrav: Admin skal ikke være et valg i mobilmenyen.
[UI-6 §16](features/UI_6_FELLES_SPEC.md#16-admin-bare-på-desktop--eierføring-2026-11-07)
overstyrer eldre mobil-Admin-bilder og føringer nedenfor. Admin skjules til og
med eksisterende mobilgrense 900 px; fra 901 px følger lenken fortsatt faktisk
adminadgang. Kart og øvrig meny består.

Ordinært merget som `a49b9d1`, main-CI 42408479236 SUCCESS, 6/6;
**frontend-only staging er verifisert**. Resize/grense/Tab/nonstaff og TS/bygg er grønne. [Kontrollgrunnlag](status/EDITOR_ADMIN_DESKTOP_ONLY_2026-11-07.md).
Fem originale viewportbilder og syv responsive kontroller er publisert; API/DB
er uendret, fersk backup/fullverify/isolertrestore og timere er grønne.
Ingen ny produktetappe eller ferdigmelding av hele UI-6/v1.


## Editor CRM – ny eierbestilt UI-retting 2026-11-07

[UI-6 §15](features/UI_6_FELLES_SPEC.md#15-editor-identitet-og-lesbarhet--eierbestilling-2026-11-07)
er implementert i [PR #94](https://github.com/fredrik-stack/kreative-norge-crm/pull/94):
bare Editor CRM, grønn mobilhero/delte symboler, deaktivert Kart, lettere navnevekt,
leselig mobiltekst, presise plassavhengige tags og kontaktperson→personkort.
Kort148px/kvadrat90px og metadatafarger består. Doble kontaktetiketter, idle Klar
og Primærlenke i brukerflatene er fjernet; URL-data/Nettside/API består.

Ordinær merge `fe28c5b66d11e312b976c3ff53ff088f09d75d6e` har grønn main-CI
42401986176,6/6, og eksakt **API+frontend er teknisk stagingverifisert**.
[Sanitert stagingevidens](status/STAGING_EDITOR_CLARITY_2026-11-07.md) har 18 ekte
browserkontroller/18 hele viewportbilder, syntetisk UI-lagring/readback, reader403
og tydelig mobil-Rediger. Eksakt cleanup/radbevaring, media/static/miljø/safety og
tre ferske backup-/verify-/restorecheckpoints er grønne; timere er aktive.
[Lokale kode-/tekstbevis](status/EDITOR_CLARITY_REVIEW_2026-11-07.md) er bevart separat.
Ingen ny manuell visuell eieraksept er påstått. PUBLIC beholder Kreative Norge;
Import v6 rev.4/O-24/5E og begge senere kart består. Ingen migrasjon, ny aktivering,
produksjonsdeploy eller neste produktetappe. Tidligere ventestatus er historikk.


## Editor PR #92 – sluttgodkjent og teknisk stagingverifisert 2026-10-25

Prosjekteier har gitt **samlet visuell sluttgodkjenning** av siste grunnlag på
`4cdff63`. PR #92 er ordinært merget som `d698888ee851bd884e148b0bca8ae0b4f3219704`;
main-CI40234720716 er SUCCESS, 6/6. Eksakt API+frontend er deployet og teknisk
stagingverifisert med ekte HTTPS/browser og syntetiske testprofiler. Ti kontroller,
åtte viewportbilder, manuell kontaktlagring/read-back og 90px sentrert thumbnail
på samme148px kort er grønne. Eksisterende CRM-rader er bevart med eksakte
fingeravtrykk etter cleanup; media/static/miljø/safety er uendret. Tre ferske
backup-/restorecheckpoints er grønne og timere aktive. Ingen migrasjon eller ny
aktivering. [Sanitert stagingevidens](status/STAGING_EDITOR_COMPACT_2026-10-25.md).

Dette lukker bestilt PR-leveranse, ikke hele UI-6/6A/6B/6C/Import2.0 eller begge
kart. Godkjent Import v6 rev.4/O-24/5E består. Eldre ventestatuser nedenfor er
historikk og overstyres av denne godkjenningen/leveransen. Ingen neste etappe.


**Siste eierføring 25.10.2026, runde4:** Godkjent kortformat beholdes, men
Editor-thumbnailen økes fra76 til90×90px (som PUBLIC) og sentreres vertikalt.
[UI-6 §13](features/UI_6_FELLES_SPEC.md#13-thumbnail-som-public-og-aktørens-mobilmodal--2026-10-25) og
[seks nye viewportbilder](status/EDITOR_THUMBNAIL_VISUAL_REVIEW_2026-10-25.md)
viser aktøroversikt og aktørmodal med synlig grønn Rediger også på mobil.
Eldre76px-bilder er historikk. Samme draft PR #92; samlet sluttaksept gjenstår.
Import v6 rev.4/O-24/5E og tidligere farge-/lagringsføring består.

**Siste eierføring 25.10.2026, runde 3:** Kortformatet er godkjent og beholdes;
thumbnails er kvadratiske. [UI-6 §12](features/UI_6_FELLES_SPEC.md#12-låst-kortformat-og-metadatafarger--2026-10-25)
styrer fargene brun hovedkategori / blå underkategori / grønn tagg på desktop og
mobil. [Nytt kort tilleggsgalleri](status/EDITOR_COLOR_VISUAL_REVIEW_2026-10-25.md)
viser rettelsene. Tidligere Importbilde15 er avvist som misvisende og inngår ikke
i gjeldende vurdering. Godkjent Import v6 rev.4/O-24 styrer; ingen ny Import-UX.
Samlet sluttgodkjenning, merge og staging gjenstår.

**Siste visuelle retting av PR #92 – 25.10.2026, runde 2:**
[UI-6 §11](features/UI_6_FELLES_SPEC.md#11-andre-visuelle-retting-av-pr-92--2026-10-25) overstyrer tidligere kortdybde,
plassering av nedre aktørhandling og fire personkolonner.
[Nytt vurderingsgrunnlag](status/EDITOR_LAYOUT_VISUAL_REVIEW_2026-10-25.md) har
29 nye browserbilder, primært hele desktopflaten i 1920 × 1080, mobil og faktisk
200 % zoom. Lavere like kort, sted øverst høyre, fem personkolonner, oransje dirty
og Lagre/Slett helt nederst er implementert på branch. Samlet visuell godkjenning,
merge og staging gjenstår; senere deployscope er fortsatt API + frontend.

**Eierbestilt retting av PR #92 – 2026-10-25:**
[UI-6 §10](features/UI_6_FELLES_SPEC.md#10-eierbestilt-retting-av-pr-92--2026-10-25) styrer venstremeny, like store aktørkort og manuell
personlagring med lokale kontaktutkast. Dette overstyrer eldre meny-/kort-/reset-
og lagringsføringer nedenfor. Lesemodaler, bildeflyt og søk først videreføres
innen eiers avgrensede godkjenning. Rettet runtime er ikke samlet visuelt godkjent.
[Nytt samlet vurderingsgrunnlag](status/EDITOR_REVISION_VISUAL_REVIEW_2026-10-25.md)
skiller kode, lokale tester, browserbevis og utestående godkjenning. Ingen merge
eller staging i rettingsrunden; senere deploy må omfatte **API og frontend**.

**Samordnet Editor, kodeleveranse 2026-10-24:**
[Ny styrende eierføring / UI-6 §9](features/UI_6_FELLES_SPEC.md#9-samordnet-editor--ny-eierføring-og-kodeleveranse-2026-10-24)
bruker kontrollert Import v6 rev.4/O-24 som konkret designreferanse med Editor-
fonter beholdt. Kompakt oversikt/modal/profil og søk først for personer er
implementert på branch. Samlet visuell godkjenning før merge gjenstår; ingen
ny stagingaksept eller ferdigmelding av hele UI-6. Eldre avsnitt er daterte bevis.

[Samlet visuell leveranse / browserbilder](status/EDITOR_COMPACT_VISUAL_REVIEW_2026-10-24.md) gjelder kode `caccd8b` og draft PR #92.


**UI-6 førstepakke 2026-10-24:** [Profilhandlinger/status og valgt resetretting](features/UI_6_FELLES_SPEC.md#8-første-bestilte-kodepakke--skjemabundet-handlingstatus-og-korrekt-reset)
er implementert i kodeleveransen. Den erstatter tidligere anbefalt bevaring av
nyprofilens taggtekst ved reset; øvrige utformingsmål er fortsatt anbefalinger.
[Teknisk stagingevidens](status/STAGING_UI_6_PROFILE_ACTIONS_2026-10-24.md) bekrefter
frontend `3ede68f`, resize/fokus og faktisk 200 % zoom. Visuell eieraksept gjenstår.


**Historisk spesifikasjonspublisering 2026-10-24:** [Kodeforankret utforming og første pakke](features/UI_6_FELLES_SPEC.md)
beskriver fire Editor-disposisjoner, konkret gjenbruk og lagringsscope. Anbefalt
første kodepakke er skjemabundet handlings-/statusrad, ikke ny global lagring.
Publisert spesifikasjon er ikke UI-implementering eller godkjenning av nye produktvalg.


**UI/UX-plan 2026-10-24:** [Samlet ferdigstillingsoversikt for Editor og PUBLIC](status/EDITOR_PUBLIC_UI_COMPLETION_PLAN_2026-10-24.md)
viser flater, faktisk bevisnivå, navngitte leveranser og samlet v1-aksept.
7E lukker importsporet; begge Google Maps-aktørkart og øvrige avtalte flater har
egne leveranser. Dette er planpresisering, ingen ny UI-/stagingverifikasjon.


**Notatgrunnmur 2026-10-24:** ADR-011 trinn 7 har additiv, teknisk stagingverifisert
lagring gjennom [PR #85](https://github.com/fredrik-stack/kreative-norge-crm/pull/85).
Nye overlaytabeller er tomme og gaten av. Legacy note/tags er autoritative;
ingen dataflytting eller fullført trinn 7. [Sanitert evidens og migreringsgrunnlag](status/STAGING_PHASE_6A_NOTE_OVERLAYS_2026-10-24.md).

**Leseshadow 2026-10-24:** ADR-011 migreringstrinn 6 er teknisk stagingverifisert gjennom [kode-PR #83](https://github.com/fredrik-stack/kreative-norge-crm/pull/83): FULL_EQUAL for alle 14 tenant-/modellkombinasjoner, uten NULL-/strukturavvik. Shadowgaten er av som varig sluttstate; legacylesing er fortsatt autoritativ. [Datert evidens](status/STAGING_PHASE_6A_READ_SHADOW_2026-10-24.md). Hele 6A og framtidig shared tilgang er ikke ferdig. Daterte eldre avsnitt nedenfor beskriver tidligere leveranser.

**Datert 6A.2-backfillstatus 2026-10-17:** Eiergodkjent eksakt plan er anvendt i staging: ett domain, sju tenantbindinger, 285 profilbindinger og 285 egne legacyassignments. Batch `phase6a2-staging-20261017-01` er COMMITTED_VERIFIED med matchende frisk read-back og separat no-op-plan uten restendringer. Bevaring og arkivbundet post-restore av faktisk backfill er verifisert. Samme API kjører og driftsvinduet er avsluttet med timere gjenopprettet; prosjekteier har bekreftet eksisterende Editor-/admin-/PUBLIC-lesing uten feil. STAGING VERIFIED / OWNER-CONFIRMED innen avtalt backfill-/bevarings-/lesescope, se [datert evidens](status/STAGING_PHASE_6A2_BACKFILL_2026-10-17.md). Ingen shared-aktivering eller ferdigmelding av hele 6A. Midlertidig slettebegrensning består; senere catch-up/apply krever separat godkjenning. Skrivebeskyttet review av de åtte dokumentfilene er fullført uten kritiske eller viktige funn. Dokumentasjonen er publisert og PR-reviewet uten blokkerende funn i [PR #80](https://github.com/fredrik-stack/kreative-norge-crm/pull/80). Kontrollert dokumentasjonsmerge er bestilt 2026-10-17; faktisk merge/head og CI følger GitHub og SESSION WRAP-UP. Ingen ny drift eller applygodkjenning inngår. Eldre daterte avsnitt nedenfor beskriver historisk grunnlag.

Denne mappen er prosjektets levende dokumentasjonskilde.

## Import 2.0 – godkjent UX og implementeringsplan

[5D-brukertestrapporten](status/PHASE_5D_USER_TEST_REPORT_2026-10-11.md) og
[UX v6 revisjon 4](features/IMPORT_2_0_UX_SPEC_V6.md), med R12/O-24, er
owner-approved og merget gjennom [PR #73](https://github.com/fredrik-stack/kreative-norge-crm/pull/73).
To formelle kollegadeltakere og prosjekteiers gjennomgang er intern validering,
ikke en gjennomført fempersonersplan.

[Fase 5E-planen](status/PHASE_5E_IMPLEMENTATION_AND_TEST_PLAN_2026-10-13.md) er **FULLFØRT / OWNER-APPROVED SOM PLAN**
2026-10-13. [ADR-013](decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md) er godkjent målarkitektur for
importkontrakten. 6A deling/tilgang → 6B kontakter/relasjoner → 6C stedskjerne →
7A–7E Import 2.0 er vedtatt; privat importstorage kan forberedes parallelt.
[ADR-012 §28](decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md#28-migreringsrekkefølge)
lar stedskjerne/STEDER/import leveres før separate koordinat-/provider-/kartleveranser.

Denne plan-/ADR-dokumentasjonen er lagret på `docs/phase5e-approved-plan` og leveres gjennom [PR #74](https://github.com/fredrik-stack/kreative-norge-crm/pull/74). Skrivebeskyttet review er gjennomført uten blokkerende funn; prosjekteier har bestilt kontrollert merge 2026-10-13. Faktisk mergestatus og CI følger PR-en i GitHub. Nye runtimeleveranser
er **IKKE STARTET**; ADR-011/012 og full ADR-005 forblir målarkitektur der de
ikke er implementert. Ingen ny formell brukertest, manuell prototyperunde eller
obligatorisk kollegatest; tekniske tester, browser-aktiv Codex før senere UI og
relevant staging-/eiergodkjenning består. Kontrollert dokumentasjonsmerge er bestilt; senere implementering krever separat avgrenset bestilling.

**Historisk videreføringsstatus før merge/staging 2026-10-13:** 6A.1-skjema er implementert og testet i leveranse gjennom [PR #75](https://github.com/fredrik-stack/kreative-norge-crm/pull/75), med gjennomført review og bestilt kontrollert merge på `feat/phase6a1-domain-assignment-foundation`. Shared funksjoner er ikke aktivert; ingen staging eller deploy på dette tidspunktet. Dette oppdaterer leveransestatusen etter 5E-leveransen ovenfor, som beskriver main-baselinen. Se [datamodellen](architecture/DATA_MODEL.md) og [prosjektstatus](status/PROJECT_STATUS_CURRENT.md).

**Historisk første stagingutføring 2026-10-13:** 0033 er anvendt, men ny API-deploy ble avbrutt av Compose `ContainerConfig`. Gammel API er gjenopprettet; full 6A.1-stagingverifikasjon er ikke fullført på dette tidspunktet. Ingen backfill eller delingsaktivering. Se [lokal evidens](status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md).

**Historisk status etter recovery 2026-10-13, avsluttet 17:41:33 UTC / 19:41:33 CEST:** PR #75 er merget på `b2d4725e8547f49c39256db188107f2ed29ed93c`, og eksakt målimage kjører etter ett API-only recreate med kommandoavgrenset Compose API 1.44. 0033, legacydata, media/static og safety er bevart; nye pre/post-checkpoints er fullverifisert og isolert restore-verifisert uten prune/compact. Backup-timeren er gjenopptatt og skrivefrysen opphevet. **6A.1 er delvis stagingverifisert:** autorisert Editor-/admin-HTTP er uavklart, og ekstern HTTPS møter Cloudflare-challenge. Ingen backfill eller deling. [Recoveryevidens](status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md#kontrollert-api-recovery-2026-10-13) og de seks dokumentendringene er fortsatt bare lokale, ustagede og ikke committet.

**Gjeldende 6A.1-status, eierbekreftelse mottatt 2026-10-13:** STAGING VERIFIED / OWNER-CONFIRMED innen avtalt additiv skjemagrunnmur/API-runtime. Reviewede tekniske bevis og prosjekteiers fullførte manuelle lesekontroll dekker samlet de avtalte kontrollene; ingen ny agenttest eller stagingkjøring er utført. Ingen backfill/shared-aktivering eller ferdigmelding av hele 6A. [Eierbekreftelse og bevisnivå](status/STAGING_PHASE_6A1_SCHEMA_VERIFICATION_2026-10-13.md#prosjekteiers-lesebekreftelse-mottatt-2026-10-13). De seks dokumentene er merget gjennom [PR #76](https://github.com/fredrik-stack/kreative-norge-crm/pull/76) på `9407828f2b8f27215828d16b6a4691eabf4cc895`, med main-CI `38457842425` success. Dette er dokumentasjon, ikke ny stagingdeploy.

**Historisk 6A.2-leveransestatus før staging 2026-10-14:** Godkjent mekanisme for eksplisitt domenebinding og første legacyassignment er lokalt implementert med dry-run/apply, databasebundet batchregister, smalt ORM-/PostgreSQL-vern og kontrollert sletteavvisning. Skrivebeskyttet review 2026-10-14 fant ingen blokkerende funn; kode er publisert i [PR #77](https://github.com/fredrik-stack/kreative-norge-crm/pull/77) på `feat/phase6a2-legacy-domain-backfill`, med grønn CI på gjennomgått head. Kontrollert kode-merge uten deploy er bestilt 2026-10-14. Faktisk siste head, merge og CI følger GitHub og SESSION WRAP-UP. Ikke deployet eller anvendt på reelle data. Mapping er datert inventargrunnlag, ikke apply-tillatelse. Vanlig profilredigering består; assigned profiler/tenants får godkjent midlertidig slettebegrensning ved senere backfill. Shared tilgang og neste etappe er ikke startet. Se [runbook](operations/LEGACY_DOMAIN_BACKFILL.md).

**Gjeldende 6A.2-stagingstatus 2026-10-14:** Kode `63743441a173d2c1b4c71d9f9011b93fbadd2ca4` er deployet API-only, 0034 er anvendt, og tekniske bevarings-/pre/post-checkpoint-/isolerte restorekontroller er grønne. Fersk read-only dry-run foreslår 578 endringer med `writes:0` og null batchregistrering; ingen backfill eller deling er utført. **STAGING VERIFIED / OWNER-CONFIRMED innen avtalt API-/schema-/lesescope:** prosjekteier har bekreftet eksisterende Editor-/admin-/PUBLIC-lesing uten feil. Maskinell ekstern HTTPS møtte Cloudflare-challenge; dette er adskilt fra eiers manuelle lesebevis. Dry-run er produsert, ikke eiergodkjent; senere apply krever separat fersk godkjenning og gyldige driftsporter. Vinduet er avsluttet og timere/API-policy gjenopprettet. Se [6A.2-evidens](status/STAGING_PHASE_6A2_SCHEMA_DRY_RUN_2026-10-14.md). Skrivebeskyttet dokumentasjonsreview er fullført uten kritiske eller viktige funn. Dokumentasjonen er publisert og PR-reviewet uten blokkerende funn i [PR #79](https://github.com/fredrik-stack/kreative-norge-crm/pull/79). Kontrollert dokumentasjonsmerge er bestilt 2026-10-17; faktisk merge/head og CI følger GitHub og SESSION WRAP-UP. Ingen ny drift eller applygodkjenning inngår.

## Leserekkefølge

1. `status/PROJECT_STATUS_CURRENT.md` – kort nåstatus
2. `status/ROADMAP.md` – strategisk rekkefølge
3. relevant dokument under `architecture/` – hvordan systemet faktisk er bygget
4. relevant dokument under `features/` – produktkrav og ønsket brukeropplevelse
5. `decisions/` – viktige arkitekturvalg
6. `operations/` – aktive og forberedte driftsprosedyrer
7. `development/FREDRIK_DEVELOPMENT_SYSTEM.md` – prosjektets utviklingsplattform
8. `development/` – arbeidsflyt, Skill Pack, eksempler, testing og deploy

## Grunnregel

Kode, migrasjoner, aktive API-ruter og verifisert staging-adferd er teknisk fasit. Dokumentasjon skal skille tydelig mellom:

- implementert
- delvis implementert
- planlagt
- historisk
- uavklart

## Vedlikehold

- Codex oppdaterer teknisk status etter større implementeringsøkter.
- ChatGPT og prosjekteier avklarer arkitektur, prioriteringer og beslutninger.
- Større implementeringer skal bygge på et godkjent ADR.
- Ingen feature regnes som ferdig før relevant dokumentasjon er oppdatert.
- Eldre dokumenter beholdes til gyldig innhold er kontrollert og flyttet.

Se også `development/DOCUMENTATION_RULES.md`, `development/WORKFLOW.md` og `development/FREDRIK_SKILL_PACK.md`.

For kontinuitet mellom ChatGPT og Codex, se `development/CHATGPT_SESSION_CONTINUITY.md` og `development/CHATGPT_SESSION_SUMMARY_TEMPLATE.md`.

Operativ safety-kontrakt finnes i `operations/PUBLIC_IMAGE_SAFETY_LEDGER.md`. Safety-ledger, dedikert off-server anchor og restore-gate fra 3E.1A er `ACTIVE` i staging. 3E.1B.1–3E.1B.2-materialisering og 3E.1C kontrollert Django/Nginx-serving er også `ACTIVE`. Fase 3E.2 er `CLOSED / SHADOW VERIFIED`, og fase 3E.3 er `CLOSED / ACTIVE`: target-API, PUBLIC, canonical, Open Graph/Twitter og production fallback v1 bruker samme projection i staging. Fase 3E.4 er `CLOSED / ACTIVE` etter ledger-v2-upgrade, permanent syntetisk deny, rollback, mediarestore, sikker republisering, restart og backup/restore. Fase 3F og hele fase 3 er `CLOSED / VERIFIED` etter legacyinventar, typed Import-kontrakt, no-network, restore og orphan-gate; `IMPORT_IMAGE_DECISIONS_ENABLED` er fortsatt av i shared staging. Hele [ADR-010](decisions/ADR-010-INTERNATIONAL_PHONE_IDENTITY_AND_NORMALIZATION.md) fase 4A–4H er implementert og [teknisk stagingverifisert](status/STAGING_PHASE_4H_PHONE_TECHNICAL_VERIFICATION_2026-08-26.md) med additiv telefonidentitet, Editor, Import, kontrollert backfill og full backup/restore. Tre funn fra første owner-smoke er [rettet og teknisk reverifisert i staging](status/STAGING_PHASE_4_OWNER_SMOKE_REMEDIATION_2026-08-29.md). Tre UI-polishpunkter fra andre owner-smoke er [implementert og teknisk stagingreverifisert](status/STAGING_PHASE_4_OWNER_SMOKE_UI_POLISH_2026-08-29.md). Prosjekteier [godkjente siste manuelle kontroll 2026-08-29](status/PHASE_4_OWNER_APPROVAL_2026-08-29.md). `PHASE 4 = CLOSED / VERIFIED`, og ADR-010 er implementert innen avtalt fase-4-scope. Fase 5A er fullført som read-only planleggingsgrunnlag. [ADR-011](decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md) og [ADR-012](decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md) er godkjent målarkitektur for henholdsvis canonical sharing og provider-nøytrale steder/actor-only kart. ADR-011 er delvis teknisk implementert gjennom6A/6B, med delings-/kontaktgater av; ADR-012 er ikke implementert. Aktiv legacytenantmodell og fritekststeder gjelder fortsatt. PersonPlace er strukturert målmodell uten kart. Ingen produksjonssetting er utført. Full ADR-005 er fortsatt ikke lukket: relasjonsspesifikk kontaktpublisering er teknisk implementert/inaktiv i 6B; global `PersonContact.is_public` med aktørspesifikk `publish_person` er fortsatt aktiv mellommodell frem til godkjent mapping/cutover. Kode- og eksempelstandardene for runtime-/write-gater er fortsatt konservative; de aktive 3E-gatene finnes bare i ignorert stagingkonfigurasjon. Staging har fire release-aggregater og ni delivery-filer; den denied releasen har ingen originfiler. Se [3E.2-evidensen](status/STAGING_PHASE_3E2_SHADOW_2026-08-24.md), [3E.3-cutoverevidensen](status/STAGING_PHASE_3E3_CUTOVER_2026-08-24.md), [3E.4-takedownevidensen](status/STAGING_PHASE_3E4_TAKEDOWN_2026-08-24.md), [3F-evidensen](status/STAGING_PHASE_3F_LEGACY_IMPORT_2026-08-25.md), [4B-evidensen](status/STAGING_PHASE_4B_PHONE_BASELINE_2026-08-25.md), [4C-evidensen](status/STAGING_PHASE_4C_PHONE_NORMALIZATION_2026-08-25.md), [4H-sluttevidensen](status/STAGING_PHASE_4H_PHONE_TECHNICAL_VERIFICATION_2026-08-26.md), [owner-smoke-remediationen](status/STAGING_PHASE_4_OWNER_SMOKE_REMEDIATION_2026-08-29.md), [siste UI-polish](status/STAGING_PHASE_4_OWNER_SMOKE_UI_POLISH_2026-08-29.md), [endelig owner-approval](status/PHASE_4_OWNER_APPROVAL_2026-08-29.md) og [fase 5 impactgrunnlaget](status/PHASE_5_SHARING_DOMAIN_IMPACT_2026-08-30.md).
