# Import 2.0 etter første brukertest

Første brukertest ble ikke godkjent. Eiers nye gjennomgang gjenstår.
[Beslutning](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
og [brukerveiledning](../features/IMPORT.md). Ingen fordeling mellom
Musikkontor, produksjonsendring eller omlegging av PUBLIC.

## Førmåling og diagnose

Ved start var main `f20d90d1656f` og aktiv staging `148577005729`,
skjema 0070. API og arbeider brukte samme bilde `180dbce81c93`.
Web brukte `a9d8e7ebfe19` med `index-DPC80k8w.js`. Kontroll av
innstillinger og tilgang viste aktiv import, søk, geografiske råd og
delt tilgang. Tidligere stagingrapport er et øyeblikksbilde. Google-kopi
ble siden prøvd med samtykke før denne rettingen.

Tre uferdige jobber i samme kontor er kontrollert skrivebeskyttet.
Alle hadde tilgjengelig kilde og ingen fullføringskvittering.
Filkontroll bekreftet riktig pakke. Det finnes både godkjente
HTTP-svar på enkeltvalg og avviste kall til aktør (400) og sted (409).
Loggene identifiserer ikke felt, operasjons-ID eller årsak til hvert
avslag. Verken en bestemt URL, tidsavbrudd eller en konflikt er bevist
som årsak i den faktiske jobben. Behold siste lagrede valg og kontroller
dem ved gjenåpning. To andre jobber krever korrigert feltvalg i ny
revisjon før videre analyse. Eksisterende jobber skal ikke konverteres
automatisk. Ingen originalfiler, navn, kontakter eller rå forespørsler
følger rapporten.

Den eldre tolkningen av generiske navn som aktører ga et reelt
personvernavvik ved automatisk bildesøk. Søket er uavhengig av
berikelsesnivå. Eier er varslet separat for oppfølging. Sperren i
[#221](https://github.com/fredrik-stack/kreative-norge-crm/pull/221)
gjelder også eksisterende planer. Oppfølgingsendringen sperrer tidligere
midlertidige treff på uklart grunnlag. Godkjente bildevalg beholdes.

## Isolert teknisk kontroll

Med lokal PostgreSQL 16 og Chromium ble samme feil gjenskapt med begge
berikelsesnivåer. Nettverksoppslag mot eksterne tjenester var sperret.
Første avvik var PUT med FIELD, website uten protokoll. Før retting ble
brukeren møtt av en generell melding. Ulagret tekst sperret neste valg.
Etter retting står teksten i fokus med konkret hjelp og feildetaljer
uten feltverdien. Endre teksten eller forkast det ulagrede utkastet.

| Prøve | Kort referanse | Forventet → observert revisjon | HTTP og resultat |
| --- | --- | --- | --- |
| Før, ingen berikelse | 65dba807 / 9d05f57f | 0 → 0, 0 → 1 | 400 INVALID_REVIEW_COMMAND uten lagring, full URL 200 |
| Før, utvidet | 6c64c8f5 / 26411440 | 0 → 0, 0 → 1 | Samme feil og retting |
| Etter, ingen | 465d0ca1 / d9fe286c | 1 → 1, 1 → 2 | 400 med felthjelp, full URL med sti 200 |
| Etter, utvidet | e7380fc5 / bb45c4b9 | 1 → 1, 1 → 2 | Samme feil og retting |

| Prøve | Status | Miljø og observert resultat |
| --- | --- | --- |
| A1 full størrelse | Bestått | Django og PG16, 57 kandidater. 13 nye aktører, 14 nye personer, 14 koblinger, 16 stedsvalg og 16 kontakter. Samme kvittering ved gjentatt kall. Ingen offentlig effekt. |
| A1 nettleser | Bestått | Fire arks minipakke, Alta bekreftet med ett klikk. Én ny aktør, én ny person med to kontakter, én kobling og ett sted. Bilde, gjenåpning, sluttplan og profil fra kvitteringen. |
| A2 forslag | Bestått | Isolerte registersvar, manglende og feil nummer, kontroll av virksomhet, flere treff, feil, sperrer og kvote. [Begrensninger og oppslag](../operations/IMPORT_SITE_SEARCH.md). |
| A3 bilde | Bestått | Fem komponentmålinger med syntetiske svar og fem servermålinger. Lokal opplasting, utsnitt, manuell rettighetsbekreftelse, gjenåpning og levering. [Målinger](../operations/IMPORT_SITE_SEARCH.md). |
| B1 | Bestått | Chromium med filvelger og slipp. Sju kolonner, rad 2–30, 29 personer, 58 kontakter, ingen aktør. H2, H30, tom mellomkolonne og doble overskrifter avvist. |
| B2 | Bestått | CSV i Chromium. Før ga gammel mapping 11 aktører. Etter ble 11 personer opprettet, 22 kontakter, 11 valgte steder og ingen aktør eller kobling. Begge tagfelt beholdt fokus ved 800 ms forsinkelse. Tre fellesmerker per person. |
| C | Bestått | Google-tjenester simulert i Chromium. Én kopiering, gjenåpning og 12 nye personer med 24 kontakter, ett manuelt sted, ingen ny aktør eller kobling. Den eksisterende kopien hadde 12 deltakerrader. |
| D | Bestått | [Feltvalg](../features/IMPORT_FELTVALG.md), [steder](../features/IMPORT_STED.md) og regresjonsprøver for aktør, blandet liste, eksisterende treff, navnelikhet og flere kontakter. |
| E | Bestått | API, Chromium og komponenter. Sen respons, feil felt, tapt svar, foreldet revisjon, dobbeltklikk og innlogging. Med styrt klokke ble samme valg lest etter 25, 130 og 1900 sekunder. Etter utløpt testøkt ved to timer og ny innlogging ble én kvittering funnet. |
| F | Bestått | Isolerte publiseringsvalg, tastatur, mus og urørt tilstand. Ingen offentlige profiler i nettleserprøven. Bakgrunnene er beholdt med hvit tekst etter uttrykkelig eiervalg. Blå 2,63 og grønn 4,30 mot hvitt er under 4,5 for liten tekst. Interne tags har svart tekst. |
| Ny personlig Google-økt og nye eksterne svar i aktiv staging | Ikke prøvd | Krever egne bevis etter aktivering. Tidligere tjenesteresultater er ikke en prøve av ny kode. |

Nettleserprøvene A, B2 og C gikk fra ny jobb gjennom pause og
gjenåpning til sluttkontroll, fullføring, kvittering og gjenåpnet profil.
Ingen oppdaterte eller utelatte profiler. Alle tre kildesjekksummene
var gyldige etterpå. B1 gjelder innlesing og feltvalg. Se
`crm/test_import_journeys.py`, `crm/test_import_field_mapping.py`,
`crm/test_import_profile_places.py`, `crm/test_import_registry_search.py`
og `ImportReviewWorkspace.test.tsx`. Syntetiske skjermbevis beholdes lokalt.

## Etter uavhengig kontroll

Rettelser omfatter eksplisitt bekreftelse før tømming av eksisterende
tags, bevaring av ubeslektede merker ved «Fjern», og tegnvis inntasting
av flere ukjente merker og navn med sitert komma. Kildens kanalnøkler
bindes til den ferdig redigerte kontaktlisten per person. Like
normaliserte verdier på én person peker til samme kanal. Et enkelt
delt telefonnummer eller en delt e-postadresse mellom personer med
ulike navn krever aktivt identitetsvalg for hver av dem. Begge tilfeller
er prøvd til ferdig lagring. Sterkere signaler og ufullstendige
trefflister forblir sperret. Primærkonflikter peker til kontaktfeltet.

Ved sideoppdatering husker fanen aktivt filter og kønummer, avgrenset
til innlogget bruker, kontor, jobb og revisjon. Bare filterkode og
plassnummer lagres i fanens øktlager. Søketekst og feltverdier holdes
utenfor. Ved sperret øktlager gjelder minnet bare frem til siden
lastes på nytt. Chromium beholdt kandidat nummer to og filteret
«Ikke gjennomgått» etter ny innlasting. Ugyldig nettadresse og
felthjelp var samtidig synlige ved 1366 × 768.

Google-kopiering, nettleserinnlogging og midlertidige søkeresultater
har ulike levetider. Den lagrede filkopien brukes etter Google-samtykke.
Google-dialogen må gjennomføres på to minutter. En utløpt liste med
forslag krever egen handling. Hverken et lukket vindu eller et utløpt
forslag opphever et lagret profilvalg. Ulagret tekst må sikres i fanen.
