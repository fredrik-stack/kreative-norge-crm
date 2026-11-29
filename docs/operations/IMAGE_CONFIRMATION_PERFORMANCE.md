# Bildebekreftelse – fase7-diagnose

## Mandat og status – 2026-11-29

Instrumenteringen fra PR #151 er ordinært merget med privat storage og 7A på
main`82e98419bd2e38ce3b6446b5478abb6a46a1e48d`. Under nytt eiermandat er
skrivebeskyttet driftsdiagnose og isolert faktisk Borg/SSH-måling gjennomført;
se den nye off-server-diagnosen nedenfor. Ingen levende profil-/ledgerwrites,
providerbruk eller bildeoptimalisering. Instrumenteringen er fortsatt defaultOFF,
og alle midlertidige måleprosesser er stoppet. De eldre lokale målingene er
bevart som daterte bevis med sin opprinnelige InProcess-avgrensning.

## Faktisk kjede og hypoteser

`OrganizationsPage.onApprove`:approve→complete(nårpublicruntimepå)→state→busyav.
Prosessering/fetch/dekoding av original og tre immutable renditions skjer normalt
før bekreftklikket. Approval validerer signertgrunnlag/revisjon/checksumdeny og
committer selection+append-onlyaudit. Complete tar snapshot, checksumguard,
reserverer release, binder DB, materialiserer/verifiserer tre varianter, sjekker deny
igjen, aktiverer og beregner readiness/PUBLIC-projeksjon. State gjentar relevant
readiness/projeksjon. Privatapproval er en annen varig grense enn offentlig levering.

Reserve og activate bekrefter hver ny safetyhead med synkront off-serveranker.
Normal nyhead bruker lokal Borgversjonskontroll og fem off-serverkommandoer:
info,list,create,list,extract. Det kan være ti off-serverkommandoer for én release.
Materialisering/checksum/fsync/readiness/projeksjon og bro-/livssykluslåser er også
synkrone målepunkter. **Dette er ikke bevis for årsaken til15–16sekundene.**

## Instrumentering

`IMAGE_CONFIRMATION_TIMING_ENABLED=true` slår på faste server-/hostspannavn.
Default er av; `capture()` samler samme sanitertformat i lokalt testharness.
Bare fast navn, duration_ms og ok/error skrives. Ingen arguments/payloads,
URL/path/checksum, bildebytes, identifikatorer, credentials eller exceptiontekster.
Instrumentering endrer ikke autorisasjon, transaksjonsgrense, immutablewrites,
ledger/deny, retry eller safetyanker. Nestedspans overlapper og kan ikke summeres.

Frontendflagget `VITE_IMAGE_TIMING_ENABLED=true` gir faste UserTiming-measures for
approval,completion,state og perceived_total. API-retur er varig serverbekreftelse;
perceived_total måler bekreftelseskjedens venting, ikke nettverksuavhengig bildepaint.
Faktisk thumbnail-load/decode og tid til synlig idle må måles separat i Chromium.
Ingen produksjonstelemetri eller utgående rapportering er innført.

## Syntetisk målegrunnlag

`scripts/benchmark_image_confirmation.py` krever eksplisittsyntetiskmodus, lokal
PG16 og tom navngitt måledatabase. Den bruker faktisk API,1800×1200syntetiskPNG,
Pillow, immutable lagring/materialisering og safetyledger med in-processanker.
Batcher:1,10,50,100valgtebilder. Bare valgt bilde behandles; kandidatfunn og større
arbeidssett i fremtidig7B må måles separat. Median rapporteres; p95 bare ved≥20
prøver. Resultatene er lokal kapasitet, **ikke reell SSH/Borg-/staginglatens** og
ikke årsaksbevis for eierens observasjon. Ingen nye ytelsesmål er fastsatt.

## Avgrenset anbefaling og senere7B–7D

Mål virkelig off-serverankring i et eget godkjent syntetisk driftsvindu før nye
latensmål eller endring av bildesystemet besluttes. Ikke flytt deny/anker asynkront
på grunnlag av kodeantall. En senere avgrenset UX-retting kan vise «Bildevalget er
varig lagret» etter approval og separat status for etterarbeid; den må bevare
read-back, retry og journalinvarianter og er ikke implementert her.

7B–7D skal gjenbruke gyldig godkjentbilde, beholde varigvalg gjennom restart/
navigasjon/gjenåpning, fullprosessere bare valgtbilde, holde bildekandidatsøk
uavhengig av profilberikelse og holde fetch/processing/providersøk utenfor atomisk
importcommit. Etterarbeidsoppgaver må kunne gjenopptas uten dobbelregistrering.
Image-home, rettigheter, ledger,deny/takedown,immutableartifacts ogrestore består.

## Første målte lokale kontroll

Ekte API/PG16/Pillow,1800×1200PNG,161sekvensielle bildevalg på samme syntetiske
aktør (kumulativ replacementhistorikk), lokal ledger/in-processanker:

| Valgte bilder i batch | Varig approval median/p95 ms | Offentlig etterarbeid median/p95 ms | Statuslesing median/p95 ms | API-kjede median/p95 ms |
|---|---|---|---|---|
|1|24,8/–|66,7/–|18,1/–|109,5/–|
|10|23,7/–|65,9/–|18,8/–|109,6/–|
|50|26,9/30,4|100,5/125,1|31,7/40,3|159,7/193,7|
|100|34,1/38,6|176,0/235,2|62,5/85,8|274,5/359,8|

Historikken vokser mellom batchene; årsaken til tidsøkningen er ikke isolert. Dette er ikke normal bulkimport med én ny aktør per bilde. En separat bulkscenario bruker
nye syntetiske aktører. Tallene inneholder ikke reell socket/SSH/Borglatens eller
faktisk nettleserpaint. p95 for1/10samples rapporteres ikke. Målingen kan ikke
forklare eller avkrefte eierens observerte15–16sekunder på staging.

### Bulk med én ny syntetisk aktør per valgtbilde

Samme faktiske lokale API-/PG16-/Pillow-/ledgerløp, nå161nyeaktører overbatchene:

| Batch | Approval median/p95 ms | Etterarbeid median/p95 ms | Status median/p95 ms | API-kjede median/p95 ms |
|---|---|---|---|---|
|1|24,3/–|64,8/–|16,3/–|105,4/–|
|10|22,6/–|65,5/–|18,8/–|108,1/–|
|50|25,9/28,3|96,4/119,9|29,6/38,0|152,6/185,5|
|100|33,8/37,7|179,0/228,2|64,4/86,9|278,6/350,5|

Global safetyhistorikk vokser også i dette scenariet. Begge målinger har lignende
tidsøkning; årsaken er ikke isolert til aktørens replacementhistorikk.
[Sanitert bulkdata](../status/evidence/phase7-image-bulk-timings-2026-11-29.json) og
[replacementdata](../status/evidence/phase7-image-replacement-timings-2026-11-29.json).
Dette er sekvensielle batcher, ikke målt parallell kapasitet eller et nytt mål.

En liten mulig oppfølging er å måle en samlet `authorize_many` for de tre
PUBLIC-variantene i enkelprofilprojeksjonen, som i eksisterende katalogløp.
Før en slik retting må regresjon bevise samme tenant/release/variant-scope,
deny/fallback og ukjent brostatus. Dette er et forslag; ingen kall er fjernet
eller samlet i denne PR-en. Synkron safetyankring består.

### Faktisk Chromium – lokal API/PG16

Én faktisk Chromiumreise med tre syntetiske, ferdigprosessert bildevalg er bestått.
UserTiming måler approve/complete/state. En MutationObserver starter ved det
faktiske DOM-klikket og stopper når Editor har frigitt busy; Playwrights forberedelse
av klikk inngår ikke. Ingen mock av HTTP/API, renderer eller database; bare
safetytransport/anker er den eksplisitte in-processfixture.

Median fra3prøver: serverbekreftet approval viaHTTP **65,1ms**, etterarbeid viaHTTP
**100,8ms**, statuslesing **33,4ms**, faktisk klikk→Editoridle **201,5ms**.
Ingen p95 med3prøver. [Sanitert råmåling](../status/evidence/phase7-image-browser-timings-2026-11-29.json).
Dette er lokal måling, ikke stagingens15–16sekunder. PUBLIC-originthumbnailbytes/
decode er **ikke målt**: lokalDjango har ikke nginxensX-Accel-delivery. Backendens
bekreftede readiness/materialisertefiler er kontrollert, men det er ikke et løfte
om faktisk ekstern thumbnailtilgjengelighet eller painttid.

Reproduksjon krever eksplisittnavngitt tom lokalimagebrowserDB og
`scripts/serve_image_confirmation_benchmark.py`, lokalVite4174 med opt-inflagget
og `IMAGE_CONFIRMATION_LIVE_E2E=synthetic-only` for den særskiltePlaywrighttesten.
Ingen reelle bildevalg eller stagingdata inngår.

## Reell isolert off-server-diagnose – 2026-11-29

Tre komplette Chromium-prøver bruker normal upload/approve/complete/state gjennom
lokal API, isolert PG16 og nginx, faktisk Unix-socketbridge på stagingverten og
Borg1.2.8/SSH til Storage Box. Egen ledger, media og Borgcache. Eksisterende
kryptert generell backuprepo er brukt bare for syntetiske image-safety-UUID-arkiver;
produksjonens safetyrepo/config er aldri brukt. Ekstra SSH streamlocal-hopp,
forskjellig repo/cache og lokal HTTP betyr at dette ikke er en eksakt måling av
prosjekteiers stagingreise. Ingen p95 eller bulkkapasitet utledes fra tre prøver.

| Fase | Median |
| --- | ---: |
| Browser approval | 174,5 ms |
| Browser offentlig etterarbeid | 18 898,0 ms |
| Browser state | 517,6 ms |
| Klikk → ledig Editor | 19 594,2 ms |
| Thumbnail load / decode / render fra klikk | 19 749,4 / 19 751,8 / 19 773,0 ms |
| API reserve / activate | 8 977,5 / 9 110,1 ms |
| API materialisering | 34,7 ms |
| Host lifecycle-låseventing | 0,009 ms |

Thumbnailen lastes/dekodes faktisk. Chromium ElementTiming observerer positiv
renderTime for riktig nye thumbnail i alle tre prøver, med teststyrt scrolling
opp til thumbnailen umiddelbart etter klikk. Dette er en eksplisitt synlighetsprøve,
ikke uendret staging-viewport. Bytestørrelse/transferkostnad og separat levering
av tre nye PUBLIC-varianter er ikke målt av denne harnessen. Dobbelt requestAnimationFrame
brukes ikke som paintbevis. Eksisterende staging-PUBLIC-varianter kontrolleres
separat ved deploy og skal ikke tilskrives den syntetiske målingen.

Seks målte reserve-/activateankre bruker median8 915,3ms peranker. Borg info
2 946,9ms, list1 368,6ms (to peranker), create1 574,9ms og extract1 478,9ms.
Disse nested-spanene overlapper; de skal ikke summeres med anchor_total.
Reserve+activate står i de tre individuelle API-prøvene for omtrent95–96 % av
etterarbeidet. Låseventing/materialisering forklarer ikke sekundersforsinkelsen.
Dette støtter sterkt hypotesen om synkron Borg/SSH-ankring som hovedkostnad i det
målte oppsettet og gjør den observerte stagingventingen plausibel; ulikt oppsett
hindrer en påstand om eksakt kausal fordeling av prosjekteiers15–16sekunder.

Én innledende prøve nådde testens gamle femsekundersgrense før Borg fullførte.
Serveroperasjonen fullførte sikkert; den er oppført som utelatt oppvarming, ikke
som en tapt/feilet datacommit. Testgrensen ble60sekunder; tre etterfølgende prøver
består. Ny ledger har8events og9beholdte syntetiske arkiver inklusive initialanker.
Alle eksisterende arkivnavn/ID-er og levende ledgerhash/helse er uendret. Ingen
prune/delete/compact/init eller live profil-/DB-write. Midlertidige host-/API-/web-
prosesser og instrumentering er stoppet, backup-/verifytimere gjenopprettet.

### Avgrenset anbefaling, ikke implementert

1. Første brukerforbedring bør skille «valget er varig lagret» fra «offentlig
   etterarbeid er ferdig». Approve er allerede et separat varig serversteg.
   Foreslå eksplisitt ventende/feilet/ferdig status og trygg idempotent retry/
   read-back for etterarbeidet, med revisjonsbinding og uten falsk PUBLIC-klarhet.
   Editor kan kvittere riktig etter approval uten å hevde at bildet er publisert.
   Avklar denne UX-/recoverykontrakten før endring; ingen worker eller flytting/
   svekking av synkron anchor er godkjent eller levert.
2. Bruk eksisterende authorize_many der samme readscope kontrollerer flere
   varianter/profiler. Unngå doble state/projectionoppslag i samme revisjon etter
   eksplisitt kontroll av deny-/readcursor. Dette kan redusere sekundærkostnad,
   men løser ikke den målte ankerkostnaden på rundt18sekunder. Ingen caching som
   skjuler ferske deny-/tilgangsendringer, og ingen omgåelse av readiness.
3. Gjenbruk samme godkjente immutable asset/renditionset og selection/revision
   gjennom senere importkandidat, gjennomgang og fullføring. Idempotent
   reserve/activate skal bruke eksisterende identitet, ikke lage nytt bildegrunnlag
   ved hvert trinn. Dette er et senere implementeringskrav, ikke bevist 7B/7D-flyt.
4. En endring i antall, plassering eller synkronitet for safetyankre krever ny
   arkitekturvurdering og uttrykkelig eiergodkjenning. Ingen slik optimalisering
   er implementert. Neste7B bør bygge analyse/berikelse/bildeforslag med dette
   skillet som avklart inngang, og fortsatt holde reell upload/providerporter lukket.

[Saniterte prøver, faser, bevaring og begrensninger](../status/evidence/phase7-image-offserver-2026-11-29.json).
