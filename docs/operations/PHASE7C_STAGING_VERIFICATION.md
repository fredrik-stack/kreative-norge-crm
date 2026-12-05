# Fase 7C – samlet teknisk stagingverifikasjon

7C etablerer redaksjonell gjennomgang av en varig importplan. Funksjonsreisen
ble prøvd med syntetisk tilgang og syntetiske data. I staging er alle 24
relevante funksjonsgater av, og reell import står på HOLD.

## Kode, reviews og CI

| Leveranse | Reviewet head | Ordinær mergecommit | PR-CI | Main-CI |
| --- | --- | --- | --- | --- |
| [Reviewmodell og API #161](https://github.com/fredrik-stack/kreative-norge-crm/pull/161) | `7fe59ab69f3227a5bdf0e8e422f6bf535ab8d6eb` | `9b00be91156d7976e4c1cfd864d4f23e067d3956` | [6/6](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/47452894630) | [6/6](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/47505139170) |
| [Integrert gjennomgang #162](https://github.com/fredrik-stack/kreative-norge-crm/pull/162) | `661d191d7f61a2011b63fea8035cc83cc7f27c6e` | `265959f7b37276e6519625d3cc4450055c4006bb` | [6/6](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/47458799323) | [6/6](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/47506607119) |

Separate reviewers kontrollerte kandidatbundet autosave, kilde- og CRM-stale,
kontaktkanaler, tenantprivate felt, avhengigheter, eksisterende koblinger,
UI og driftskontrakt. De siste kontrollene var bundet til eksakt kodehead og
samlet tre. [Implementert arbeidskontrakt](IMPORT_V2_REVIEW.md).

## Lokal, syntetisk funksjonsverifikasjon

57 målrettede PostgreSQL 16-tester og 97 frontendtester besto, sammen med
produksjonsbygg. To faktiske Chromium-reiser dekket 100 og 500 konsoliderte
kandidater. Prøvene omfattet O-21s gule innganger og O-22s søk, filter, kønabo,
avhengighetsretur og gjenåpning. Forsinket køsvar ble testet mens flere felt
på samme kandidat ble redigert. Et simulert tapt serversvar ble avstemt før
videre navigasjon. To autentiserte faner prøvde stale revisjon, eksplisitt
omvalg og gjenåpning. Syntetiske saker omfattet de fire kandidattypene og
uttrykkelig autorisert opprettelse/gjenbruk av et felles sted.

Den nettverksisolerte PostgreSQL 16-restoren sammenlignet alle 94 tabeller.
55 reviewrevisjoner, sju godkjenninger og fire private bildefiler ble
verifisert. Referansekjedene var intakte, og en korrupt testkopi ble avvist.
[Restorekvittering](../status/evidence/phase7c-local-restore.json).

| Lokal syntetisk måling | Resultat |
| --- | ---: |
| Første køside med 500 kandidater i Chromium | 125 ms |
| Riktig kønabo etter godkjenning med tapt svar | 373 ms |
| Feltvalg med serverkvittering | 142 ms |
| Privat bildebekreftelse med serverkvittering | 137 ms |
| Gjenåpnet privat bilde | 698 ms |

For 100 og 500 kandidater brukte første kølesing 41 og 40 SQL-kall og
returnerte om lag 7,4 kB. Median lokal servermåling var 24,7 og 51,1 ms.
Målingene beskriver denne syntetiske prøven. Tidligere 7B-median på 22–24 ms
måler den varige bildegodkjenningsoperasjonen uten Chromium-reisens øvrige tid.
[Målinger](../status/evidence/phase7c-browser-timing.json).

## Skjermbevis og egen gjennomgang

[Saniterte Chromium-bilder med leseveiledning](../status/evidence/phase7c-browser/README.md)
viser faktisk runtime med syntetiske data på 1366, 1440, 1920 og 390 px.
Eksisterende Editor-shell og typografistack består. Chromium rendret
Avenir Next i den målte instansen. Mobil beholder Editor og viser
laptop-/desktopgrensen for review. Teknisk UI-verifikasjon er gjennomført.
Visuell eiergodkjenning gjenstår. Se den [isolerte brukerreisen](IMPORT_V2_REVIEW.md#syntetisk-visuell-gjennomgang).

## Faktisk staging

API og web kjører `265959f7b37276e6519625d3cc4450055c4006bb`. Fersk baseline under skrivepause ble tatt
med 93 tabeller. Bare additiv `0062_import_review_revisions` ble anvendt.
Staging har 94 tabeller, tom videre migrasjonsplan og tom reviewtabell.
Alle 93 gamle tabellers radverdier, relasjoner og tidsstempler er bevart.
Alle 53 legacyimportjobber er fortsatt workflow-versjon 1. Sammenligningen
omfatter privat importlagring, media/static, Editor/PUBLIC, databasecontainer,
miljøkonfigurasjon og sikkerhetsjournal.

Pre- og postdeploy-arkivene ble fullverifisert og gjenopprettet i hver sin
nettverksisolerte PostgreSQL 16. Begge restorer hadde den forventede
skjemakontrakten og de eksakte arkiverte radverdiene. Skrivepausen var
175 sekunder. Ordinær redigering og driftstimere er tilbake.
[Sanitert deploy- og restoreevidens](../status/evidence/phase7c-staging.json).

Første timerstyrte Borg-backup etter filunntaket fullførte 02.36.08 lokal
5. desember med godkjent verifikasjonsstatus. Den effektive systemd-regelen
beholder `ProtectSystem=strict` og tillater skrivetilgang til akkurat den
eksisterende `.maintenance.lock` i importområdet. Bevar den godkjente
`10-private-import-lock.conf` ved reinstallasjon, og kontroller effektive
`ReadWritePaths`, `ProtectHome`, `PrivateTmp` og `NoNewPrivileges` på nytt.
[Ordinær backupkvittering](../status/evidence/phase7c-backup-timer.json).

Uavhengig runtimekontroll bandt kjørende API og frontend til mergecommiten
og bekreftet tom migrasjonsplan, alle 24 gater av, isolerte restorer og
bevarte drifts- og datagarantier. Chromium sjekket anonym Editor-innloggingsramme og
PUBLIC på tre skjermbredder samt eksakte HTTPS-assets. Den anonyme prøven
verifiserte kort, ruter, detaljtekst og representative bilder. Rå
indekstekst varierte i nettleserprøven. Den frosne PUBLIC-projeksjonen ble
sammenlignet separat i deploykontrollen. Nettleserprøven blokkerte
Cloudflare-bakgrunnskall og registrerte dem i kvitteringen.
[Runtime](../status/evidence/phase7c-staging-runtime.json).
[Chromium](../status/evidence/phase7c-staging-chromium.json).

## Gjeldende porter

`IMPORT_V2_REVIEW_ENABLED` er av sammen med de 23 tidligere relevante
funksjonsgatene og separat bildeinstrumentering. Ingen levende importworker
eller transient preview-mount er konfigurert. Den dedikerte tmpfs-kontrakten
ble tidligere verifisert isolert. Operativ mount, leases, tilgang og samlet
[retensjon](IMPORT_V2_RETENTION.md) krever egne avklaringer før reell aktivering.
7C skriver planvalg i den syntetiske reisen. Profil-, relasjons-, assignment-
og PUBLIC-commit samt endelig kvittering tilhører 7D ved separat bestilling.
