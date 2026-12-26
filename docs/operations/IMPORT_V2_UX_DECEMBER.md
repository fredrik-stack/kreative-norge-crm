# Import 2.0 i Editor, 7A–7C

Eierbestillingen 25. desember 2026 erstattet stoppunktet fra 6. desember.
Neste visuelle eiergjennomgang er bestilt i staging. Disse kontrollene er
lokale. De gir ingen visuell sluttgodkjenning og aktiverer ingen funksjoner
i staging. Leveransen bygger på ADR-013 og UX v6 revisjon 4 med O-24.

## Referanser og arbeidsmåte

Godkjent HTML på 200 869 byte har SHA-256
`938a40ea725772d96a70fb660a228652070047e3d1d6b3eeebe24aa324499628`.
Filen ble åpnet i Chromium på Mac. Alle elleve visninger ble gjennomgått
med prototypens egne funksjoner. Nettverkskall fra HTML-filen var sperret.
«Før» kjører den sikrede lokale koden fra 6. desember (`470bee1`).
Begge appene brukte isolert lokal API og PostgreSQL 16. Den tidligere
eiertesten ble stående urørt.

Sammenligningene viser samme fase og bredde, med 100 % zoom og hele sider.
Prototypen har sine egne eksempeltall og eget skall. Appen viser innlogget
Editor, syntetiske jobbdata og faktisk serverstatus. Eksempeljobben i
prototypen og testjobbene i appen har ulikt antall rader. I analysebildene
er navn i listen over nylige jobber erstattet med «Eksempeljobb».
Oppgaver venter der på oppstart av arbeideren. Ingen privat fil eller
virkelige profilverdier følger bildene.

| Skjerm | Avvik og endring | Handling og konsekvens |
| --- | --- | --- |
| newimport | Checkin lå på toppnivå, historikk tok plass ved opplastingen. Tre kildekort, Checkin under egen fil og egen importoversikt. | Velg fil, se navneforslag, velg kontor og reviewer. Filbytte respekterer overskrevne og bevisst tømte navn. |
| packagecheck | Det manglet et klart skille mellom strukturkontroll og innholdsavklaring. Pakkestatus og rader er samlet med ett tips. | Gyldig standardpakke går direkte til jobbregler. Kildeavklaringer følger jobben videre. |
| sheets | Eget kort og forklaring om kopi. Tidligere versjon hadde ingen Sheets-reise. | [7E viser nå tilkobling, fanevalg og lagring](IMPORT_V2_SHEETS_UI.md). Google-svarene i den lokale testen er simulerte. |
| mapping | Tidligere åpnet et felt automatisk. Nå står eksempler, tolkning og behov for valg på korte, lukkede rader. | Avklar tvetydig telefon og sted. Bekreft alle feltene samlet. Retur uten endring bevarer regelsettet. |
| rules | Løse kontrollfelt er samlet i fire lukkede grupper med virkning i sammendraget. Filtrert liste viser bare treff. | Frosset utvalg inkluderer også treff etter rad 50. Stedsverdier og berørte profiler telles separat. Tre kort forklarer hvert berikelsesnivå. Sluttfeltet samler omfang, kontor og faktisk berikelse per profil, med bilderegel. |
| analysis | Teknisk oppstart og doble delsteg er erstattet av jobbnavn, oppgavestatus og delsteg fra serveren. | Ved pågående analyse står «Etter analysen» ved delstegene. Nylige jobber vises på oversikten etterpå. Manglende bilde stopper ikke analysen. |
| dashboard | Aktiv jobb stod spredt mellom status, arbeid og lister. Innhold og nylige jobber ligger i høyre kolonne. | Fire grupper viser fordelingen. Start eller fortsett i samme kø. |
| review | Topptekst og varsler tok plass over detaljene. Kompakt fremdrift, individuelle rullefelt, sammendrag, relevante gule valg og fast handlingsrad. | Se CRM-kort ved tilgang og sammenlign felt. Bevar posisjon ved avhengigheter og arbeid med tastaturet. |
| finalcheck | Fantes bare i prototypen ved denne sammenligningen. | Serverberegnet plan og retur til retting hører til 7D. |
| publiccheck | Fantes bare i prototypen. | Komplett offentlig virkning og samlet bekreftelse hører til 7D. |
| result | Fantes bare i prototypen. | Kvittering, rapport, gjenåpning og etterarbeid hører til 7D. |

## Godkjent v6 rev. 4, før og rettet app

- Ny importjobb · [1366 × 768](../status/evidence/import-ux-2026/newimport-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/newimport-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/newimport-1920.webp)
- Pakkekontroll · [1366 × 768](../status/evidence/import-ux-2026/packagecheck-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/packagecheck-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/packagecheck-1920.webp)
- Mapping · [1366 × 768](../status/evidence/import-ux-2026/mapping-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/mapping-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/mapping-1920.webp)
- Jobbregler · [1366 × 768](../status/evidence/import-ux-2026/rules-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/rules-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/rules-1920.webp)
- Jobbregler med åpne seksjoner · [1366 × 768](../status/evidence/import-ux-2026/rules-open-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/rules-open-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/rules-open-1920.webp)
- Analyse · [1366 × 768](../status/evidence/import-ux-2026/analysis-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/analysis-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/analysis-1920.webp)
- Importoversikt · [1366 × 768](../status/evidence/import-ux-2026/dashboard-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/dashboard-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/dashboard-1920.webp)
- Gjennomgang · [1366 × 768](../status/evidence/import-ux-2026/review-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/review-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/review-1920.webp)
- Gjennomgang med åpen identitet · [1366 × 768](../status/evidence/import-ux-2026/review-open-1366.webp) · [1440 × 900](../status/evidence/import-ux-2026/review-open-1440.webp) · [1920 × 1080](../status/evidence/import-ux-2026/review-open-1920.webp)

## Lesbarhet og funksjon

Chromium DevTools rapporterte samme faktiske reservefont i innlogget Editor
og Import. Vanlig brødtekst er IBM Plex Sans, 14 px, vekt 400 og linjehøyde
20,3 px, rendret som Avenir Next. Støttetekst i Import er 12/17,4 px.
Feltetiketter i begge er 12/16,8 px, vekt 600, rendret som Avenir Next
Demi Bold. Importens sidetittel bruker Space Grotesk med IBM Plex Sans som
neste valg, 23/28,75 px i vekt 700, rendret som Avenir Next.
Paneltitler bruker den eksisterende Editor-familien i vekt 700,
16 px i Import og 20 px på den målte aktøroversikten.
Skjemafelt på smal mobil er 16 px. Skallet og fontvalgene følger UI-6.

Ingen vannrett dokumentrulling ved 1366, 1440, 1920, 390 eller 683 CSS-piksler
(tilsvarer tilgjengelig bredde ved 200 % på 1366). På 390 og 683 viser
gjennomgangen fremdeles beskjed om behov for større skjerm. På 1366 × 768
ender handlingsfeltet innenfor skjermen med søk og filter synlige.
Funksjonsprøvene inkluderer lange navn og Alt + piler.

51 Django-tester for start, dashboard og gjennomgang, 104 Vitest-tester,
TypeScript og Vite-bygg besto. 21 Playwright-prøver besto med ekte API og
isolert PostgreSQL 16. Eksempler inkluderer dobbeltklikk, tapte svar,
versjonskonflikt, null treff, 100 og 500 kandidater, avklaring av Vik,
privat bilde og gjenåpning. En lokalt målt kjøring ga 134 ms for å åpne
køen med 500, 373 ms ved godkjenning med tapt svar, 388 ms for feltlagring,
139 ms for bildevalg og 764 ms for gjenåpning av kandidat med bilde.
Dette er enkeltmålinger på utviklingsmaskinen.

Eierens XLSX ble også valgt først i en ny økt. Filformat, navn, lagring
og retur til mapping ble kontrollert. Et isolert gjennomløp med telefon
som aktørtelefon og distrikt som sted ga seks kandidater etter arbeid i
den separate analyseprosessen. Ingen profiler ble importert. Eksterne
tjenester var deaktivert. Resultatet sier ingenting om kvaliteten på
levende treff.

## Rettet etter separat gjennomgang

Etter samordning med navneforslagene i #165 ble 61 tester for oppstart,
navn, matching og gjennomgang kjørt. En kilde med «DAMA DI AS» treffer
den eksisterende skrivemåten «dama Di AS» og bevarer originalen og
CRM-navnet. «Virksomhetsnavn» foreslås som aktørnavn.

Vanlig SETTINGS fra en eldre fane avvises etter første lagrede valg i
gjennomgangen. En uendret navnverdi sender ingen kommando når fokus
flyttes. Innstillingene er låst under gjennomgang. Ny analyse for en
ny revisjon etter påbegynt gjennomgang krever et uttrykkelig
`new_analysis: true` i innstillingskommandoen og en egen oppstart.
Nettleseren sender aldri dette ved automatisk lagring. Uendrede
feltvalg kan hentes frem igjen. Godkjenninger arves ikke.

## Datagrense

«Mobil / kontor» kan eies av én profiltype eller avklares per ikke-tom
kilderad. Serveren krever samsvar mellom fysiske radnumre og radvalg og
avviser dobbel mapping til samme telefonfelt. Ved en felles stedsverdi
for aktør og person kreves eksplisitt eier eller kildens referanse.
Uendrede rådata og referanser blir liggende i privat kilde og utkast.
Etter første lagrede gjennomgangsvalg på revisjonen avviser serveren
endring av mapping, omfang, regel og utelatelse fra analysen.
Feil og tomme oppslag gir status uten valgbare felt.

Ingen databasemigrasjon i denne leveransen. Ved feil stans nye jobber
og behold eksisterende utkast, kilder og revisjoner. Ny mapping med
telefoneiere må kunne leses også etter en kodeendring.
