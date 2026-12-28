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
| Eiers nye samlede brukertest | Ikke prøvd | Stagingkontrollen nedenfor er teknisk. Eier avgjør om arbeidsflyten fungerer i praksis. |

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

## Innlogget kontroll i staging

Aktiv versjon 28. desember kl. 21.59 norsk tid er
`8cc838bbc2628293d8cc829657f25565d9189d6d`. Skjema 0071, API og arbeider
`ce5c5e5c7751`, web `4f26614829eb`, startfil `index-Dp6jdon0.js`.
[Import](https://staging.northernsound.no/import) ble kontrollert i
Chrome med eiertilgang hos Nord. Bare egne kontrollutkast fikk nye data.
Ingen av de tre påbegynte eierjobbene ble endret, analysert eller fullført.

| Leveranse | Godkjent revisjon | Ordinær merge | Kontroll av pull request og main |
| --- | --- | --- | --- |
| [#221](https://github.com/fredrik-stack/kreative-norge-crm/pull/221) | `9d5cddfa1f2d` | `187107b42149` | [PR](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52369707531), [main](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52374016471) |
| [#222](https://github.com/fredrik-stack/kreative-norge-crm/pull/222) | `80f8fd0e3d96` | `8cc838bbc262` | [PR](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52373520759), [main](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52378376534) |

Uavhengig gjennomgang godkjente rettingene. Alle seks kontroller var
grønne på begge godkjente revisjoner og på begge mergecommitter før
deploy. Innholdet på main var identisk med gjennomgått kode etter
hver merge. Første main-forsøk feilet i hver sin Playwright-prøve.
«Bildeansvar» ble ikke funnet innen fem sekunder. I den eldre
aktørprøven dekket en dialog «Publiser telefon». De samme prøvene
besto henholdsvis 10 og 12 lokale gjentakelser og ny kjøring av
nettleserjobben i GitHub uten kodeendring. Årsaken til variasjonen
er ikke fastslått. Lokalt besto også 229 Django-prøver av Import,
179 komponentprøver og 32 nettleserprøver av Editor.

### Databevaring

- Skrivepause fra 21.53.43 til 21.59.49, 366 sekunder. Sikkerhetskopier
  før og etter skjemaendringen besto kontroll og isolert gjenoppretting.
  Køen var i ro. Arbeideren ble kontrollert og tidsstyrte oppgaver startet igjen.
- Fra 104 tabeller og 11 179 rader til 105 tabeller og 11 180 rader.
  Den nye tabellen var tom. Eneste nye rad var migreringshistorikk.
  Skjemaendringen ble også prøvd frem, tilbake med tom tabell og frem
  igjen på isolert PostgreSQL 16 før deploy.
- 60 importjobber ved overgang, derav 53 eldre, 130 aktører, 178 personer,
  201 koblinger og sju medlemskap. Kontrollsummer for de eksisterende
  radene og 134 private, 415 offentlige og 379 leverte mediefiler ble
  kontrollert etter eksternprøven. Alle var bevart.
  Samme offentlige API og identisk HTML for 123 sider med 181 personkort.
  Både HTTPS og avvisning uten tilgang ble kontrollert.

### Ekte eksterne tjenester

Egen CSV med to offentlige virksomhetsnavn og tomt nettsted ble
lagret med målrettet berikelse. Aktørtype ble bekreftet før analysen.
Ingen deltakeropplysninger, private søkeord eller profilskriving.
Ved ett eksisterende treff måtte identiteten avklares før bildevisning.
Bare identitetsvalget i kontrollutkastet ble lagret. Ingen bilder fra
søket ble godkjent eller publisert.

| Prøve | Status | Resultat i innlogget staging |
| --- | --- | --- |
| A2 BRREG | Bestått | Tomt nummer. Navnesøk viste ti muligheter på 839 ms. Første tilbud kunne utvides til tre feltvalg. Ingen virksomhet ble automatisk valgt. |
| A2 Brave Web | Bestått | To domener på 1 198 ms. Én ny reservasjon, tre av 20 brukt totalt. Ingen overføring av treff til varig felt. |
| A3 Automatisk bildesøk | Bestått | Begge virksomheter ga treff uten oppgitt nettside. Fire lesbare treff for den første, seks for den andre. Flere fra samme søk, større visning og zoom ble prøvd. |
| A3 Justert søk | Bestått | Ett justert logosøk med seks treff. Svaret kom etter 2 048 ms, første lesbare bilde etter 2 403 ms. Ett søk igjen for kandidaten. |
| A3 Sikker logo i disse treffene | Ikke prøvd | Ingen entydig logo å godkjenne. Logohåndtering er prøvd isolert. |
| A3 Gjenåpning av tidligere levert prøvebilde | Bestått | Upublisert kontrollprofil. Kvittering uten ventende leveranser. Miniatyr og godkjent bilde var byteidentiske med tidligere godkjent utsnitt i alle seks kontroller ved 1 366, 390 og 320 px. Alle var 512 × 512. Ingen ny lagring. |
| Ny profillagring fra ekte treff | Ikke prøvd | Fullføring, rettigheter, levering og gjenåpning ble prøvd isolert. Ingen fullføring på delt staging i denne runden. |

For første arrangør hadde treff 1, 2 og 3 tydelig arrangementstilknytning.
Treff 2 hadde et gjenkjennelig motiv som kunne egne seg i kvadrat.
Treff 4 var et mer generisk publikumsbilde. For den andre var treff
4 et mulig konsertmotiv. Ingen av de seks hadde tilstrekkelig sikker
tilknytning. De ble vist som usikre. Justert søk ga heller ingen
sikker logo. Velg eget godkjent bilde når dokumentasjonen er for svak.
Ingen økning av søkebudsjett eller automatisk nytt forsøk.

To automatiske Brave-bildeforsøk brukte 1 706 og 1 654 ms fra
transportstart til fullført forsøk, inklusive håndtering av svaret.
Det gir median 1 680 ms og maksimum 1 706 ms. Ved åpning av allerede
hentede resultater var første lesbare bilde klart etter 636 og 356 ms
(median 496, maks 636), flere bilder etter 431 og 376 ms (median 403,5,
maks 431). Valg, forstørring og zoomkommando brukte 56 og 57 ms.
Tallene er fra én prøve per aktør. De måler ikke bildegodkjenning
eller levering. Se [separate målinger](../operations/IMPORT_SITE_SEARCH.md).

Ved «Fjern» er navn følsomme for store og små bokstaver. Manuell
kontroll av begge tagtyper viste at «jazz» lot «Jazz» stå, mens
«Jazz» fjernet bare ønsket merke. Se over endringene før godkjenning.

### Google og videre bruk

Kl. 22.04 var klienten kontrollert i den nye webversjonen, og personlig
Google-samtykke i kontrollvinduet gjensto. **Ikke prøvd** med ny
personlig økt ved denne målingen. Et etterfølgende resultat føres på
dokumentasjonens pull request. Den tidligere virkelige kopien og de
simulerte 12 radene dokumenterer hver sin avgrensede prøve. Ingen
automatisk oppdatering eller skriving til Google.

- Standardpakken kan gjenopptas direkte. Kontroller sist lagrede
  kategorier, merker, nettadresse og sted før godkjenning.
- Den tidligere Checkin-listen og den lagrede Google-kopien krever
  [ny revisjon i samme jobb](../features/IMPORT_FELTVALG.md). Velg
  «Personer» og kontroller kanaler og konsekvenser. Før videre analyse
  skal begge være uten aktører og koblinger. Kontroller jobbreglene på nytt.
- Filen med tom formatering ytterst til høyre må startes som egen
  Excel-fil. Sammenlign med sju kolonner og 29 deltakerrader.
- Stopp i «Samlet sluttkontroll» ved uventet antall, treff, kanaler,
  steder, tags eller offentlig effekt. Ingen fordeling mellom kontorer.
