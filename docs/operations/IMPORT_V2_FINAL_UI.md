# Sluttkontroll og resultat i Editor

Denne delen av 7D bygger på ADR-013 §5, UX v6 revisjon 4 og
[den lokale sammenligningen av 7A–7C](IMPORT_V2_UX_DECEMBER.md).
Kontrollen gjelder den lokale nettleseren, API for fullføring og isolert
PostgreSQL 16. Den aktiverer ingen funksjoner i staging.

## Reise og feiltilstander

1. Ansvarlig reviewer åpner «Samlet sluttkontroll» fra oversikten eller
   gjennomgangen. Serveren beregner listen for hele jobben. En uavklart
   kandidat kan åpnes direkte, også utenfor tidligere søk eller utvalg.
   Bruk tilbakeknappen i gjennomgangen for å hente planen på nytt.
2. Uten offentlig endring tilbyr planen «Fullfør import». Ved offentlig
   endring vises alle aktørsider og personvisninger. «Se før og etter»
   åpner sammenligning på samme rad. «Endre» åpner årsaken til endringen.
   En avkrysning gjelder hele den viste versjonen. En endret plan krever
   ny gjennomgang av listen og ny bekreftelse.
3. Ved ukjent lagringsutfall leser Editor resultatet først. Hvis kvittering
   mangler kan samme operasjon prøves igjen. Vanlig gjenåpning av en
   fullført jobb gir direkte resultat, også fra eldre lenker til review.
4. Kvitteringen viser godkjente og utelatte, faktisk opprettede og
   eksisterende profiler, offentlig virkning og lenker til Editor. En
   eksisterende profil telles som eksisterende også når ingen felt endres.
   «Se rapporten» viser godkjente handlinger og utelatelser på skjermen.
   «Last ned rapport» henter privat JSON fra tilgangskontrollert endepunkt.
5. Rapport og offentlig bildelevering er separate oppgaver. Etter lagring
   starter Editor dem én gang. Ved gjenåpning vises eventuelt gjenstående
   arbeid med egne knapper. En feil her utløser aldri en ny profilimport.
   Utgåtte arbeidsdata har egen visning for minimumskvittering uten
   filnavn, profilopplysninger eller rapport. Se
   [retensjonsbeslutningen](IMPORT_V2_RETENTION.md).

## Skjermkontroll på Mac

Sammenstillingene viser godkjent HTML, siste tilgjengelige steg i gammel
lokal app og ny app med syntetiske data. Førversjonen 470bee1 stoppet
ved gjennomgang. Sluttkontroll, offentlig kontroll og resultat manglet.
Eksemplet i prototypen har andre tall. Editor beholder eksisterende skall
og typografi. Hvert bilde viser 100 % zoom i Chromium.

| Skjerm og kontrollert forskjell | 1366 × 768 | 1440 × 900 | 1920 × 1080 |
| --- | --- | --- | --- |
| Sluttkontroll med fire nøkkeltall, åpne enkeltoppføringer og kontroll før lagring | [Vis](../status/evidence/import-ux-2026/finalcheck-1366.webp) | [Vis](../status/evidence/import-ux-2026/finalcheck-1440.webp) | [Vis](../status/evidence/import-ux-2026/finalcheck-1920.webp) |
| Offentlig kontroll med tre aktører og person hos én aktør, alle synlige | [Vis](../status/evidence/import-ux-2026/publiccheck-1366.webp) | [Vis](../status/evidence/import-ux-2026/publiccheck-1440.webp) | [Vis](../status/evidence/import-ux-2026/publiccheck-1920.webp) |
| Fullført resultat med reelle antall, fire profillenker, rapport og bekreftede endringer | [Vis](../status/evidence/import-ux-2026/result-1366.webp) | [Vis](../status/evidence/import-ux-2026/result-1440.webp) | [Vis](../status/evidence/import-ux-2026/result-1920.webp) |

## Isolert verifikasjon

Fem Chromium-prøver i `frontend/tests/e2e/import-completion-live.spec.ts`
besto mot Django, migrasjon 0063 og en tom lokal PostgreSQL 16-database
med fire syntetiske jobber fra `scripts/import_completion_e2e_fixture.py`.
Testen krever eksplisitt `IMPORT_COMPLETION_E2E=synthetic-only`, separat
testdatabase på port 55446 og lokal klient på 4283. Testene fullfører
jobber og må gjentas på et nytt testgrunnlag. Kildedata, bildelagring og
sikkerhetslogg var egne lokale testområder. Aktiverte funksjoner fulgte
`crm/test_import_completion.py`. Bildeprøven brukte samme lokale
testklient for sikkerhetsloggen som den filen, med syntetisk anker.
Ingen eksterne søk, eierdata eller endringer i staging inngikk.

Prøvene dekket uavklarte oppføringer, direkte retur, fire offentlige
oppføringer, bortfall av bekreftelse, dobbelklikk, tapt svar etter reell
lagring, rapportfeil, ny innlasting, nedlasting, profillenker, privat
fullføring og opplasting av egen syntetisk logo. For logoen viste
sluttkontrollen privat 512-pikslers miniatyr. Etter simulert avbrudd ble
bare bildeleveringen gjentatt. Rapporten var fortsatt tilgjengelig.
Sidene hadde ingen vannrett dokumentrulling ved 390, 683, 1366, 1440
eller 1920 CSS-piksler.

Sju Vitest-prøver dekker også en personvisning utenfor filen, avvist
planversjon, ny innsending av samme operasjon, gjenåpning etter
utløpt arbeidsgrunnlag og kontroll av gjentatte kall i StrictMode.
