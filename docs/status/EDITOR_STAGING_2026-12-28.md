# Editor og Import 2.0 i staging 28. desember 2026

[Mandat og designreferanser](EDITOR_IMPORT_2026-12-27.md) ·
[Import](https://staging.northernsound.no/import) ·
[Aktører](https://staging.northernsound.no/organizations) ·
[Admin](https://staging.northernsound.no/forvaltning)

Eiers visuelle godkjenning og egen gjennomgang av hele importen gjenstår.
Private skjermbilder, søketreff, kontodetaljer og kildedata er utelatt.

## Versjon og databevaring

Ordinære merger etter uavhengig gjennomgang og seks grønne kontroller
per PR. Alle 16 mergecommiter ble også kontrollert på main.

| PR | Leveranse |
| --- | --- |
| #204–206 | Designregel, rangering av bilder og vedtak i ADR-011 til ADR-013 |
| #207–209 | KI-prompt, veiledning, telefonland, nettsøk og berikelse |
| #210–213 | E-post per kobling, navigasjon, stedsråd, kategorier og tags |
| #214–217 | Lagringstjenester og fire skjemaer for person og aktør |
| #218–219 | Søkegrunnlag, vern av private verdier og avklaring av navnelikhet |

[Levert kode](https://github.com/fredrik-stack/kreative-norge-crm/commit/1485770057299cbdc628c76cfc99db05061eb488)
og [main-kjøring](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52204381319).
Nettleser `index-DPC80k8w.js`, web `a9d8e7ebfe19`, API og arbeider
`180dbce81c93`, skjema 0070. Produksjon er utenfor leveransen.

- Førkontrollen fant én nyere redaksjonell tag med revisjonsspor.
  Den opprinnelige sammenligningen mot eldre tagger stoppet før
  skrivepausen. Kontrollerte alle publiserte tagger mot delt katalog
  og tok med den nyere verdien i dagens kontrollgrunnlag.
- Skrivepause kl. 03.18–03.24 norsk tid, 361 sekunder. Verifiserte
  separate Borg-kopier før og etter, begge gjenopprettet isolert.
  Tjenester og tidsstyrte jobber er tilbake. Ingen historiske jobber kjørt.
- Prøvde migrering 0068 → 0070 → 0068 → 0070 i isolert PostgreSQL 16.
  På staging gikk 0069 og 0070 fremover i én transaksjon. 10 399
  eksisterende rader i 103 tabeller ble bevart. Bare to rader i
  migrasjonsloggen kom til under deploy. Ny tabell for søk startet tom.
  Nye valg av e-post per kobling startet uten verdier. Etter bruk av
  de nye feltene kreves fremoverretting med bevaring av nye data.
- Før prøvene var det 129 aktører, 178 personer, 201 koblinger og
  53 tidligere importjobber. Kontrollerte media, privat lagring, arkiver,
  bildeansvar, medlemskap, valg, rettigheter og revisjonsspor. Samme HTML
  på 123 aktørsider, 181 personkort og 213 kanalvisninger. Samme
  offentlige API og kontroll av HTTPS, aliaser og seks bildevarianter.

## Innlogget i delt modus

Eier hos Nord. Aktiverte og leste tilbake versjon 1 av alle 16 områder
i ADR-012 for sju kontorer med tjenestens revisjonskontroll. Geografien
gir råd. Den flytter ingen profiler eller tilganger.

Den nedlastede KI-prompten var identisk med referansen i UTF-8, 13 310
byte, revisjon 2026-12-28.1. Åpnet de fem trinnene, lukket med Escape og
kontrollerte fokus, jobbnavn og rekkefølgen på telefonland. Gjentok tomt
jobbnavn med den oppgitte Excel-filen. Feltet fikk feilmelding og fokus.
Kildebytte beholdt fil og nytt navn. Den private filen ble ikke lastet opp.

### Editor

- Åpnet oversikter, begge lesemodalene og alle fire skjemaene i Chrome
  ved 1366, 390 og 320 CSS-piksler. 24 førbilder og 24 etterbilder uten
  vannrett sideoverløp. Fra filtrerte Personer ga Escape fra aktøren
  samme søk, rulleposisjon og fokus. Kontrollerte lagringslinjene uten
  å lagre ekte profiler. Kategori og underkategori står ved siden av
  hverandre også på smal mobil etter eierens valg. Teksten i lukket felt
  kan bli avkortet. Avtalt lav kontrast på lyseblått er uendret.
- Aktørkortene målte 148 px med 90 × 90 px bilde ved laptopbredde.
  Ved 1920 px hadde de sju første kortene ingen avkortede merker i
  målingen. Prøvde begge aktørsøk med intern tag, merket og Admin.
  Django og innloggingen der ga fortsatt 403. Ved direkte oppslag fra
  mobil på Import, Eksport og Admin kom henvisning til datamaskin.
  Kart var utilgjengelig. Et jobbnavn overlevde bytte til mobil og tilbake.
- BRREG svarte på navn, nummer og nummer på en eksisterende profil.
  Kontrollerte ugyldig nummer, forhåndsvisning, valgt nummer og
  overføring av nettside uten å erstatte et manuelt navn ved konflikt.
  Ingen av prøveoppslagene ble lagret på en eksisterende profil.

### Bildevalg

Ved Ny og Rediger prøvde vi både med og uten registrert nettsted.
De seks sammenlignbare oppslagene ga to riktige logoer fra egne
nettsteder og et relevant konsertfoto via Brave etter feil på nettstedet.
Ett artistfoto og ett generisk bilde krevde en redaksjonell vurdering.
Begge søkene uten nettsted ga usikker tilknytning. Et feilaktig logoforslag
fra førmålingen ble borte. Manglende logo må fortsatt løses manuelt.
Eksisterende valg var bevart under alternativsøk. Visningstid fra klikk
til første lesbare forslag var 1,32–3,89 sekunder før og 1,74–7,23 etter.
Enkeltmålinger med varierende eksterne kilder gir ingen hastighetsgaranti.

I CSV og i utvidet Excel-analyse viste gjennomgangen et faktisk
Brave-treff uten nettsted. Åpnet, valgte, justerte fokus og zoom og
byttet til egen opplasting. Forslagslisten ble skjult med mulighet for
retur. Tidligere godkjent bilde kunne beholdes. Ingen eksterne bilder
ble godkjent. For en identifisert aktør med godkjent bilde og nettsted
ble gjeldende bilde beholdt uten nytt automatisk søk.

### Tre berikelsesnivåer

Egen CSV og Excel med samme seks offentlige aktører og seks stedsrader.
Begge ga fire kolonner, 12 kandidater og ingen sperrer etter mapping.
Excel ble først kjørt målrettet og så utvidet på en ny revisjon av
samme jobb. Antall registrerte transportforsøk i arbeideren følger
nedenfor. Omdirigeringer innen ett forsøk telles ikke separat.

| Nivå | BRREG | Offisiell profilside | Nettside for bilder | Brave-bilder | Modell |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ingen | 0 | 0 | 1 | 3 | 0 |
| Målrettet | 3 | 6 | 1 | 3 | 0 |
| Utvidet | 3 | 6 | 1 | 3 | 0 |

- De tre bildesøkene per analyse var på forskjellige aktører. Ingen
  nye automatiske søk ved gjenåpning. Ingen manuelle fornyelser ble brukt.
  Én separat, uttrykkelig valgt nettforespørsel til Brave ga fire domener
  etter 1,21 sekunder. Ett tittelutslag. Ingen automatisk tillit eller
  lagring av nettsted. Ett av 20 nettsøk i prøverammen ble brukt.
- Ved begge berikede nivåer ga tre organisasjonsnumre tre registertreff.
  Fire offisielle startsider ble undersøkt, én av dem med to ekstra
  forsøk ved forbindelsesfeil. En side bekreftet i registeret ga
  Facebook og Instagram. Instagram ble valgt og lest tilbake i utkast
  etter oppdatering. Profilen ble ikke endret. Navn og sted alene
  ga ingen automatisk profilberikelse. Oppgitt nettsted uten nummer
  ble undersøkt først med støttende identitet i CRM.
- Utvidet ga ingen ekstra felt i denne prøven. Ingen egnet underside
  var tilgjengelig fra de vellykkede oppslagene. Etterkontroll viste
  forbindelsesfeil på én registervert, for mange omdirigeringer på
  en annen og for stor HTML på en tredje. I en separat lesetest
  i arbeideren ga det registrerte CRM-vertsnavnet for det første
  eksemplet både beskrivelse og sosiale lenker fra to sider.
  Registervarianten prioriteres ved analyse med organisasjonsnummer.
  Ingen økning av grensen på 1 MB, antall hopp eller søkebudsjett.
- Ingen musikklenke eller sikker klassifisering i denne gjennomgangen.
  Musikklenker kan vises til kontroll, men mangler eget lagringsfelt.
  Modellstøtte er ikke aktivert. Prøvde søk i køen, stedsvalg fra
  eksisterende register, forslag om Nord og filtrering uten kontorbytte.

### Én lagring fra KN_IMPORT/1

Bekreftet fravær av prøveprofilen før opprettelse. En egen pakke med
én aktør og ingen eksterne oppslag ble analysert og kontrollert.
Brukte eget geometrisk motiv med dokumentert opphav. Prøvde logo og
foto og lagret sistnevnte med fokus 0,51 og zoom 1,01. Utsnittet var
byteidentisk med den isolerte prøven før rettighetsbekreftelse.
Behandling tok 363 ms og bildegodkjenning 230 ms.

Sluttplanen viste bare opprettelse av én profil med bilde. Ingen
offentlig effekt, nye personer, stedskoblinger eller personkoblinger.
Én fullføring, svar etter 440 ms. Rapporten var levert etter 0,13 s
og bildet etter 31,86 s fra registrert kvittering. To parallelle
lesekontroller fikk 503 under levering. Ny lesing ga komplett kvittering
uten ventende leveranser. Ved forsinkelse skal man la etterarbeidet bli
ferdig og lese resultatet på nytt. Unngå å starte en ny import.

I ny fane med samme innlogging åpnet vi kvittering, kort og bildet
i Rediger. Miniatyr og godkjent bilde var identiske med det kontrollerte
utsnittet på 512 × 512 ved alle tre bredder. Etter prøven var alle
tidligere rader og 925 eksisterende mediefiler intakte, og alle 123
offentlige sider og API-svar uendret. Det er én ny upublisert prøveaktør.
CSV- og Excel-jobbene skal ikke fullføres.

Fra Importoversikt var tre nye jobber tilgjengelige ved kontrollen.
Åpnet gjennomgangen igjen med samme søk, og hentet kvitteringen fra
oversikten. Under Tidligere importhistorikk hadde Nord 38 av 53 gamle
jobber. Ingen handling for å gjenoppta disse. Oppslag på prøveaktørens
ID ga 404 både i PUBLIC og offentlig API.

## Isolerte kontroller og gjenstående eierprøver

Brukte separate bygg med syntetiske data. Historisk referanse for
Ny og Rediger var `265959f7`, kontrollert mot `865f3e9a`. Oversikter
og lesemodaler ble sammenlignet med `38cf8ed6`. Kontrollerte
1920, 1440, 1366, 1024, 390 og 320 samt en bredde tilsvarende
200 % zoom. Skjermbilder er kandidater til eierens sammenligning.
Stagingkontrollene brukte Chrome med endret visningsbredde. Fysisk
telefontastatur og visuell eiergodkjenning er egne kontroller.

Isolert med PostgreSQL ble skjemaene lagret og lest på nytt, inkludert
flere kontorer, to forskjellige titler og private e-postvalg for én
person, seks personlenker, kontaktvalg, koblinger, konsekvensdialog
og konflikt. Se [felt og designavvik](EDITOR_IMPORT_2026-12-27.md).
Testet kontorråd, tvetydig grunnlag og avhengigheter uten å flytte
profiler. De fire filvariantene ble prøvd isolert til fullføring,
med simulert Google-kilde. Se [blandingsliste og fasit](../features/importproeve/README.md)
for den separat konstruerte pakken, manuelle avklaringer og forventede tall.

Ved kontrolltidspunktet trengs fortsatt følgende bevis.

- **Google Sheets.** Personlig samtykke i det egne nettleservinduet.
  Avbrudd, bevart jobbnavn, ny tilkobling frem til samtykke og tidsgrensen
  er prøvd i staging. Klargjort et separat prøveark med to syntetiske
  faner. Kontroller lesetilgang og hent bare én. Lagre kopien, endre
  kilden utenfor CRM og gjenåpne den opprinnelige kopien. Manglende
  tilgang er prøvd med simulert Google. [Rutine](../operations/IMPORT_V2_GOOGLE_SHEETS.md).
- **Ny innlogging.** Les kvitteringen og godkjent bilde i en helt ny
  eierøkt i tillegg til kontrollen i en ny fane.
- **ChatGPT og Claude.** Filstøtte krever tilgjengelig personlig økt.
  De to uendrede modellfilene er ikke generert eller prøvd. Kjør hver
  gjennom inspeksjon, kandidater, opplasting, gjennomgang og fullføring
  separat på isolert grunnlag. Ingen CRM-uttrekk til modellene.

Etter eierprøven skal prøveprofilen identifiseres fra kvitteringen og
kontrolleres for nye tilknytninger eller redaksjonell bruk. Ved uendret
grunnlag kan den arkiveres gjennom Editor. Avbryt bare de identifiserte
åpne prøvejobbene etter avklaring med eier. Følg vedtatt retensjon for
arbeidsdata, kvitteringer og bilder. Bevar revisjonsspor og kontroller
PUBLIC og eksisterende data på nytt. Ingen direkte sletting fra databasen.
