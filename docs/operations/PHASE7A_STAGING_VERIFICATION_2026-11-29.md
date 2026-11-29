# 7A – samlet teknisk stagingverifikasjon, 2026-11-29

**Teknisk stagingverifisert. Reell import/aktivering er fortsatt stengt.**

## Kode, review og ordinære merges

| PR | Integrert head | Ordinær main-merge | Siste PR-CI | Main-CI |
| --- | --- | --- | --- | --- |
| [150 – privat storage](https://github.com/fredrik-stack/kreative-norge-crm/pull/150) | `0a5f21bbba0282030c9e55b8297e98ded6e251dd` | `8881df04f6075501afe3d390b2a262daec2c5eee` | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46294985625) | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46303233136) |
| [152 – 7A-start](https://github.com/fredrik-stack/kreative-norge-crm/pull/152) | `59d3d3ef1e0b006f2e1c17b0bb391997a6826726` | `b85c6d9793202c892a3c3352895050bc522bb054` | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46303287049) | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46304707079) |
| [151 – bildeinstrumentering](https://github.com/fredrik-stack/kreative-norge-crm/pull/151) | `dad21b828e6f77584779c874b896c9090b150bf7` | `82e98419bd2e38ce3b6446b5478abb6a46a1e48d` | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46304730057) | [grønn](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46306290799) |

152 ble retargetet til main etter 150; gjenværende diff og identisk whole tree ble
kontrollert på ny. 151 ble integrert med A+B ved ordinær merge; restdiffen er
byteidentisk med opprinnelig C. Separate backend-/UI-/driftsreviews og relevante
re-reviews er uten blokkere på de oppgitte heads. Ingen squash, force-push,
adminomgåelse eller sletting av basegrenen før retarget.

Integrert PR-CI: 1038 backendtester (ett etablert skip), frontend 97/TypeScript/build,
78 Chromium-regresjoner, 70 backup- og 65 safetytester samt stagingruntimekontroller.
Faktiske syntetiske 7A-reiser og 4-fil/87-tabellers restore er dokumentert i
[7A-kontrakten](IMPORT_V2_START.md). De bruker eksplisitte testmedlemskap/avtaler i
isolert PG16. Ingen slike poster opprettes i levende staging.

## Faktisk kontrollert staging

Fersk baseline under ny varslet skrivepause: 128 aktører, 157 personer og 53 legacyjobber,
84 tabeller. Bare 0055_private_import_storage og 0056_versioned_import_drafts ble
anvendt i én ytre atomisk transaksjon uten seed/post_migrate. Etterpå 87 tabeller og
tom migrasjonsplan. Alle gamle fullradverdier/relasjoner/timestamps er bevart;
ImportJob sammenlignes med bare det nye workflow_version-feltet unntatt, og alle
53 gamle jobber har eksplisitt verdi 1. Tre nye semantiske importtabeller er tomme.
Kjente eldre 500-tegn-URLfelt og to InternalTag-indekser er bevart i schemakontrakten.

Privat `/srv/kreative-norge/imports-private` er root:root med mode 0700, med filprobe med mode 0600,
kun API-mount og ingen web/static/mediaeksponering. Faktisk andre API-recreate
bevarer proben. HTTPprober avviser både råfilinnhold og annen uventet 200-respons;
nginxens kjente SPA-fallback godtas bare som eksakt index-HTML.

Samordnet backup er installert fra eksakt reviewet kode: backup.sh, verify.sh,
restore-smoke.sh, lib.sh, status.py, import_files.py, install.sh. Backup.env har bare
ny IMPORT_PRIVATE_ROOT; øvrige bytes, nøkler, systemd og 14/8/12 består. Manuelle
pre/postcheckpoints kjører uten prune/compact. Begge faktiske Borgarkiver består
fullverify og network-none PG16-restore med alle rader og målt schema. Postrestore
verifiserer også importroot/canary med checksum og permissions. Ingen fysisk
sletting av eksisterende brukerdata, bilder eller backuphistorikk.

122 publiserte aktører, API/HTML/alias, seks faktiske HTTPS-bildevarianter og ny
bundle er kontrollert før/etter. Autoriserte read-onlyEditor-/tag-/bilde-/Brave-
kontroller består. Media/static, DB-container, miljø/dependencies, Caddy og
levende ledgerhash/READY75 er bevart; bare godkjent mount/env-/backupdelta er tillatt.
API/frontendcommit er `82e98419`. Alle 16 gater og midlertidig instrumentering er OFF.
Timerne er gjenopprettet og skrivepausen avsluttet etter 220 sekunder.

[Sanitert stagingevidens og arkiv-/restorekvitteringer](../status/evidence/phase7a-staging-2026-11-29.json).
Operatørhelperne er separat reviewet og bundet til manifest
`2d8a05e75cf7e819978ec20a423163f82af0e1c143631ab5a78eaf1268e19dcb`.
Gjennomgåtte recovery-/schemakontraktfunn ble rettet/re-reviewet før utførelse;
code-onlyrollback beholder data/additivt schema og gjenstarter gammel API før
streng driftkontroll. Ingen rollback var nødvendig.

## Uavhengig anonym Chromium-kontroll

Faktisk desktop 1366×768 og mobil 390×844 verifiserer HTTP 200, eksakt ny JS-/CSS-hash,
ingen runtime-/konsoll-/HTTP-feil og ingen horisontal overflow på innloggingssiden.
Skjermbildene er visuelt reviewet. CSS-stacken er IBM Plex Sans/Avenir Next/Segoe UI;
Chromium tegnet faktisk Avenir Next-fallback. Overskrift 32px, kontroller 16px og
støtteetikett 11,52px er målt. Dette er ikke bevis på fontnedlasting, faktisk Space
Grotesk-render eller autentisert 7A i levende staging. Positive 7A-reiser er isolerte.
[Sanitert uavhengig UI-evidens](../status/evidence/phase7a-independent-ui-2026-11-29.json).

## Bevisgrenser og resterende porter

[Kilde/mapping/reviderteutkast/O-24](IMPORT_V2_START.md) er implementert; analyse,
worker, reviewgodkjenning, fullføringsplan/kvittering og7B–7E er ikke levert.
Privat lagringsgrunnmur og operativ hostmount er forskjellige kontrollpunkter.
Ingen reell upload, profil-/stedsbackfill, assignment, grant, bruker, medlemskap,
avtale eller skjult PUBLIC-endring inngår. Alle 15 tidligere gater ogIMPORT_V2_ENABLED
skal forbli OFF; teknisk deploy gir ingen implisitt legacy-/superuserbypass.

[Retensjonsproduktpolicy](IMPORT_V2_RETENTION.md) er vedtatt. Samlet retensjon,
varsling, DB-/revisjonspurge og avstemming mot senere slettinger i alle kopilag er
ikke implementert/verifisert. Varslingsfrist, unntak og kvitteringsvarighet er
fortsatt åpne. Reell upload er HOLD, og ingen eksisterende data/backuphistorikk
slettes under mandatet. Borg 14 daily/8 weekly/12 monthly består.

[Reell isolert bildediagnose](IMAGE_CONFIRMATION_PERFORMANCE.md#reell-isolert-off-server-diagnose--2026-11-29)
støtter synkron Borg/SSH-ankring som hovedkostnad i testoppsettet. Treprøver,
174,5 msapproval/18,898 setterarbeid/19,594 sklikk→idle; reserve+activate95–96 %.
Faktisk thumbnail-load/decode/render med styrt scrolling, ingen eksakt
stagingkausalitet/p95/bulkgaranti. Ingen større optimalisering eller flytting/
svekking av synkron anchor. Midlertidig instrumentering er stoppet.

IBM Plex Sans, Space Grotesk, eksisterende størrelser/vekter/fallbacks og UI-6
skal beholdes gjennom alle senere importetapper; UXv6rev4/O-24 består.
Dokumentasjons-PR-en skal følge review/ordinær merge/main-CI og skal ikke deployes.

## Neste avgrensede leveranse

Anbefalt neste produktleveranse er7B-analyse/berikelse/bildeforslag etter ADR-013
og5E, med vedvarende arbeidsreservasjon, restart/retry/stale-resultat og ærlig
status. Avklar først avgrenset varig-bildevalg/etterarbeidsstatus og gjenbruk av
samme immutable bildegrunnlag. Retensjon/tilgang/provideraktivering for reelle
data er fortsatt egne porter. Ny7B-bestilling kreves; denne økten starter ikke 7B,
Google Maps, eksport eller produksjonsutrulling.
