# Import 2.0 etter andre brukertest

**Status 29. desember 2026** · Brukertest 2 er ikke godkjent. Ny eierprøve gjenstår.
Utgangspunktet var main 61c4d82 og staging 8cc838b med skjema 0071.

## Aktiv staging

29. desember kl. 13.00.53–13.07.05 norsk tid ble [#224](https://github.com/fredrik-stack/kreative-norge-crm/pull/224)
rullet ut til staging. Web, API og arbeider kjører b0c34a9 med skjema
0075. #225 endret bare dokumentasjon. Eier godkjente ny SHA-256 for
`crm/services/import_v2/transient_image.py` kun ved samsvar med GitHub.
PR-versjon 459b550 og merge b0c34a9 ga begge
`ccafb35aad78ed51ac7b2e809ea0fe34fd03174d78c07ae224397f1b325abda9`.
Gammel kontrollsum gjelder fortsatt for gammel versjon. Øvrige
integritetskontroller ble beholdt.

Begge sikkerhetskopier besto isolert gjenoppretting. Alle 11 433
opprinnelige rader i 105 tabeller ble bevart gjennom overgangen.
Etter separat prøve var ingen tidligere rader endret eller borte.
139 private, 420 offentlige og 379 leverte mediefiler var uendret.
123 offentlige aktørsider med 181 personkort besto sammenligning.
130 aktører, 178 personer og 201 koblinger ble stående. Kontroll av
HTTPS, tilgang, kjørende versjoner, arbeider og backup-timer besto.

### Egen innlogget prøve

Én ny CSV-jobb hos Nord med fire offentlige aktørnavn og steder, ingen
personer, nettadresser eller numre i filen. Ett bekreftet utvalg i
«Utvidet beriket søk». Null Brave-reservasjoner etter analysen før
gjennomgang. Første kort startet oppslag for seg selv og neste kort.
Det tredje ble hentet ved overgang til det andre. Forslagene var klare
ved åpning av kort to og tre i denne prøven med tid til lesing.
Hurtig navigasjon kan gi venting.

| Formål | Forsøk | Tilbudte forslag | Målt tid per forsøk |
|---|---:|---:|---:|
| BRREG-navnesøk | 3 | 0, 0 og 10 | 730–788 ms |
| Nettside | 4 | 13 | 1 192–1 394 ms |
| Sosiale medier | 4 | 18 | 1 029–1 181 ms |
| Bildesøk | 3 | 18 | 1 977–2 135 ms |

Tidene gjelder de enkelte oppslagene på serveren. Alle 11 Brave-kall
ga treff. Beregnet reservasjon var 0,055 USD av 25 USD (0,22 %).
Ingen avstemming mot faktura. Terskel og stopp er beskrevet i
[driftsrutinen](../operations/BRAVE_BUDGET.md).

- Første domene stemte med uavhengig kjent nettsted for alle tre
  festivaler. Ett registersøk ga flere mulige enheter, også med
  samme nettsted. Navn og nettsted alene avgjør ikke juridisk identitet.
- Første bildepar ble sett for tre festivaler. Alle tre hadde relevante
  arrangementsmotiver. To hadde gjenkjennelige logoer, hvorav én
  fremsto uskarp i miniatyr. Én «Logo» var datert kampanjegrafikk.
  Utvidelse til seks bilder fungerte. Ingen bruksrett eller egnethet
  etter beskjæring ble godkjent. Sosiale treff krever kildekontroll.
- Fjerde kort med mulig CRM-treff utløste ingen forhåndssøk før
  identiteten ble valgt i prøveutkastet. Deretter kom nett- og sosiale
  treff. Eksisterende organisasjonsnummer og beskyttet godkjent bilde
  forklarer fraværet av nytt navne- og bildesøk. Ingen bekreftet
  nettside ble fastsatt for dette kortet. Nettleservinduet ble
  utilgjengelig etter identitetsvalget. Etterkontroll på server bekreftet
  utfall og bildevern. Ingen gjenbruk av råtreff eller automatisk publisering.
- Prøven står som utkast. Ingen gruppe ble godkjent eller fullført.
  Kvalitetsvurderingen er visuell og utvalget lite. Den gir ingen målt
  akseptrate, fullføringstid eller ny bekreftelse av alle tre importveier.

### Anbefalt tredje brukertest

1. Start en ny liten jobb med offentlig godkjente virksomheter, både
   kjente og nye, én navnekollisjon og én uten nettsted. Bruk syntetiske
   kontaktopplysninger og et rettighetsklarert bilde. Kontroller
   søkeradene i Jobbregler. Eldre analyser har ingen gruppegodkjenning.
2. Kontroller ett samlet kort med to kontaktpersoner, tittel, foretrukket
   e-post, lenker, bilde og synlighet. Bruk «Godkjenn og gå videre»
   én gang på en konfliktfri gruppe. Kontroller avvik separat.
3. Gjenåpne utkastet. Kontroller bevarte valg og offentlig virkning i
   sluttkontrollen. Stopp før skriving til CRM med reelle treff.
   Bruk isolerte kopier for fullføring og sammenligning med manuell føring.
4. Mål aktiv tid på fem like grupper og ventetid separat. Mål andel
   anvendelige forslag, forventede CRM-treff og faktiske rettelser.
   Målet er minst 30 % mindre aktiv tid uten tap, dubletter, feil
   identitet eller utilsiktet publisering. Eiers godkjenning gjenstår.

[Utvidet KI-prøve](IMPORT_KI_PROEVE.md) er et eget forslag før aktivering.

## Mandat

Prioriter gjenfinning, færre gjentatte valg og en samlet vurdering av aktør, tilknyttede
personer, steder, kontaktvalg, lenker og bilde. Bevar de fire arkene, kildereferanser,
historikk og eksisterende kontroll av tilgang, identitet og offentlig virkning etter
ADR-011 og ADR-013. En godkjenning skal bare gjelde utkast. Endring av CRM krever
egen sluttkontroll og uttrykkelig fullføring. Behold gjeldende typografi og design
utenfor de konkret bestilte rettingene. Kontorfordeling utsettes til godkjent brukertest.

Eierjobber undersøkes kun ved autorisert lesing uten endring eller søk. Ingen produksjon,
modelltrafikk eller endrede søkevilkår. Eiers presisering av ADR-013 gir
en egen stagingprøve av Brave med samlet stopp ved 25 USD. Private funn håndteres separat.
Isolerte prøver skal skille faktisk CRM-gjenfinning fra opprettelse av bare nye profiler.

## Verifisert leveranse og driftsstatus

[PR #224](https://github.com/fredrik-stack/kreative-norge-crm/pull/224) ble godkjent
av to uavhengige gjennomganger etter rettinger. Grunnlag 61c4d82 til 459b550.
Alle seks jobber besto i [PR-kjøringen](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52424451687)
og på [mergecommit b0c34a9](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52428313471).
Siste lokale frontendkontroll omfattet 195 tester, typekontroll og bygg.
PostgreSQL-seriene på 84, 24 og 21 prøver overlapper. Sistnevnte inkluderte
den separate, isolerte prøven med de fire arkene fra eier.

Tre kontrollerte forsøk på staging ble avbrutt før ny webversjon åpnet.
Hver gang ble ubrukte skjematillegg reversert, tidligere tjenesteversjoner
og tidsstyring gjenopprettet og eksisterende data og skjema kontrollert.
Skrivepausene varte i 176, 281 og 309 sekunder. Utgangspunktet var 105
tabeller, 11 433 rader, 130 aktører, 178 personer, 201 koblinger og
62 importjobber. Kontrollsummene for CRM-radene og innholdet på de 123
offentlige aktørsidene var uendret mellom første og tredje førmåling.

1. Driftskontrollen forventet gammel konfigurasjon. Den må kreve nøyaktig
   én vedtatt endring for den nye API- og arbeiderversjonen,
   `BRAVE_SHARED_BUDGET_ENABLED=true`. Gammel konfigurasjon gjelder ved retur.
2. Verifikasjon av isolert gjenoppretting må sammenligne PostgreSQLs to
   ekvivalente parentesformer for akkurat intervallet 0–2 på bildenummer
   etter 0075, i tillegg til intervallet 1–2 før oppdateringen. Begge grenser
   er bindende. Samme etterkopi besto ny isolert kontroll av rader, skjema,
   sekvenser, migrasjoner og filer. Neste forsøk besto begge gjenopprettingene.
3. Kontroll av arbeideren krevde fortsatt forrige utgave av
   `crm/services/import_v2/transient_image.py`. I b0c34a9 returnerer denne
   også opprinnelig utløpstid. Levetiden forlenges ikke. Begge filversjonene
   ble sammenlignet med GitHub og kontrollert uavhengig. En ny kontroll må
   fortsatt binde samtlige avhengigheter til riktig versjon.

**Historikk etter tredje forsøk, før godkjent utrulling** · Staging kjørte 8cc838b og 0071.
Arbeideren er frisk. HTTPS-kontroll av webpakke, 123 offentlige profiler,
mediefiler og avvist anonym API-tilgang besto. Import fra redaktørens
nettverk svarte HTTP 200. Aktivering av ny versjon ventet på uttrykkelig
godkjenning av endret kontrollsum i utrullingskontrollen. Ingen ny
innlogget prøve av den endrede løsningen eller betalte oppslag i denne runden.
Antall relevante eller brukte eksterne forslag og tid til første relevante
treff kan derfor ikke oppgis. Ingen treffkvalitet kan utledes av null forsøk.

## Feltmatrise mot aktiv Opprett og Rediger

| Område | Editor | Import etter retting |
|---|---|---|
| Aktøridentitet, nummer, navn | Opprett og rediger | Søk, se treff og forskjeller, velg eller opprett ved fullføring. Konflikt krever valg. |
| Beskrivelse, e-post, telefon og land | Se og rediger | Samme felt i Kjerneopplysninger. Bevar eller erstatt eksplisitt. |
| Personnavn, flere kanaler, primær og telefonland | Personkort | Identitet og personopplysninger, egne kontaktvalg og validering per verdi. |
| Nettsted, Facebook, Instagram, YouTube, LinkedIn og TikTok | Egne felt på hver profil | Les, legg til eller endre på riktig profil. Egen URL-kontroll. Ingen overføring mellom person og aktør. |
| Musikklenker fra kilde | Ingen tilsvarende felles målfelt | Vis kilde, ingen lagring som ny profilkolonne. |
| Sted | Knytt sted til profil | Velg, bekreft eller utelat. Offentlig sted for aktør kontrolleres separat. |
| Kategori, underkategori, redaksjonelle og interne tags, notat | Per profil og tilgang | Egen seksjon, jobbregel og valg på kortet. Private felt forblir kontoravgrenset. |
| Aktørbilde | Kilde, utsnitt, rettigheter | Gjeldende bilde, forslag, opplasting, bildelenke, zoom, kreditering og egen godkjenning. |
| Tittel, aktiv status, foretrukket e-post | På tilknytningen | Egen tittel, e-post og aktiv status per aktør. Historisk rolle bevares. |
| Synlighet | Aktørens publisering, telefon, sted, person og kanaler | Eget valg per verdi med forhåndsvisning og separat offentlig sluttkontroll. |
| Personbilde og frittstående yrkestittel | Mangler en helhetlig kontrakt | Utsatt etter eierbeslutning. Se [veikart](ROADMAP.md). |

## Teknisk prøvegrunnlag

- Isolert PostgreSQL 16 med fire ark. 13 aktører, 14 personer, 14 koblinger,
  16 kontaktverdier og 16 steder. 57 kandidater ble 13 kort. Fire eksisterende
  aktører og én person gjenbrukt med riktig ID, to nærliggende feiltreff valgt bort.
  Ni nye aktører, 13 nye personer og 13 nye forhold. Historisk rolle, tittel og
  skjult visning bevart. Ingen offentlige endringer. Gjentatt fullføring ga én kvittering.
- Delt person på to aktører ga 15 koblinger og fortsatt 13 kort. Utdaterte
  valg ble avvist etter identitetsbytte. Offentlig HTML og JSON viste bare valgt verdi.
- Lokal Chromium med syntetisk eksisterende aktør og person, egen lenke, tittel,
  foretrukket e-post, privat telefon, sted, utsnitt, rettigheter, fullføring og
  gjenåpning. Bildebehandling tok 207 ms og bildegodkjenning 116 ms for opplastet
  prøvebilde. Det måler ikke tid til første relevante søkeresultat.
- Lokal Chromium med 35 syntetiske grupper på samme maskin. 30 overganger
  fra klikk til nytt redigerbart kort. Median 343 ms og p95 363 ms med nærmeste
  rang. Ingen ekstern trafikk. Dette er ventetid uten menneskelig lesing.
- Tre tidligere prøvegrunnlag ble lest fra en isolert lokal testbase og
  tolket med lagret feltkobling på nytt. Excel ga henholdsvis 29 personer
  med 58 kanaler og 11 personer med 22 kanaler. Den lokale Google-kopien
  ga 12 personer med 24 kanaler. Ingen aktør eller kobling ble generert.
  Ingen ny OAuth-innlogging eller utgående trafikk i denne prøven.
- Skjemaprøve 0071 → 0075 → 0071 → 0075 med tomme tilleggstabeller.
  Fire nye tabeller og justert intervall på bildenummer. Ingen datamigrering.
  Null er første utsatte bildeforsøk, én og to er manuelle fornyinger.
  Ved tilbakeføring etter bruk, stans søk og bevar regnskap og revisjoner.
  Ikke rull tilbake skjema over nye data.

## Kilder, kvalitet og kostnad

En manglende nettadresse og et manglende nummer kan gi NO_BASIS selv ved
utvidet søk. Stedsbevis gir ingen juridisk identitet. Navnesøk og bilder har
egen autorisasjon. Ved nytt godkjent utvalg forberedes aktivt og neste kort.
Uavklart identitet må avklares først. Innlogging eller åpning alene starter
ingen ny runde. Hent kun det som er tillatt etter [søkeprinsippene](../operations/IMPORT_SITE_SEARCH.md)
og [prøvebudsjettet](../operations/BRAVE_BUDGET.md).

Oppstartens utvalg lagres per analyse. En reservasjon per aktør og formål
hindrer gjentakelse ved tapt svar. Registrer utfall, varighet, antall forslag og
eventuell redaksjonell vurdering. Antall forsøk er forskjellig fra antall faktiske
leverandørkall. Manglende vurdering betyr ukjent kvalitet. Sammenlign valgte
felt med revisjoner og valgte bilder med bildegodkjenning. Ikke logg søketekst.
Avstem faktisk faktura med Brave ved usikkert utfall. Ved 5 USD per tusen
er samlet ramme 5 000 nett- og bildeoppslag. [Braves standardvilkår](https://api-dashboard.search.brave.com/terms-of-service)
gir bare nødvendig kortvarig behandling av treff. [Brave tilbyr særavtale](https://brave.com/search/api/)
med lagringsrett etter tilbud. Ingen offentlig fast pris for dette tillegget.
Offisielle felt må ha en tillatt, selvstendig kilde.

## Modellforsøk som krever ny beslutning

Import 2.0 sin arbeider åpner ikke for reell modelltransport. Adapteren kan
velge tekstutdrag. Eldre importkode og en nøkkel alene aktiverer ingen modell.
Mål først om det gjenstår et problem med beskrivelsene etter register og
offisielle sider. Eksempel fra en oppdiktet offisiell side er «Scenen arrangerer
jazzkonserter året rundt.» Modellen kan foreslå utdragets ID med begrunnelse
eller avstå. Kontroller ID, ordlyd, kilde og riktig aktør på serveren.

Forslag til separat forsøk er [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
med strukturert svar uten verktøy, maks 3 000 inn- og 400 utdata-tokener
per aktør inkludert instruksjoner. Ved 0,75 og 4,50 USD per million blir
øvre tekstkostnad 0,405 USD for 100 aktører. Stopp ved 0,50 USD eller
100 forsøk, ett forsøk per aktør. Bruk et eget nøkkelprosjekt med serverstyrt
forbruksgrense, databehandleravklaring, godkjent region og sletting.
[OpenAIs datavilkår](https://developers.openai.com/api/docs/guides/your-data)
må kontrolleres selv med store=false. Vanlig misbrukslogging kan vare i
opptil 30 dager. Ingen rå Brave-treff, personnavn, kontakter, interne data
eller skjermbilder. Ingen valg av identitet, sammenslåing eller publisering.

Sammenlign de samme 100 godkjente offentlige virksomhetsutdragene blindt
med og uten modell. Mål korrekt kilde, feil aktør, akseptert uten retting,
tid og kostnad. Stopp ved feil aktør eller udokumentert påstand. Foreslått
videreføringskrav er minst ti prosentpoeng flere anvendelige beskrivelser
uten økt feilrate. Krever separat eierbeslutning om data, vilkår, beløp,
kvalitetskrav og aktivering. Ingen modellkall i denne leveransen.

## Samme fem grupper i tre arbeidsflyter, 29. desember 2026

Én sammenhengende måling per vei etter separat innkjøring. Lokal Chromium via Playwright, 1366 × 768, tre uavhengige PostgreSQL-databaser. Identisk syntetisk utgangspunkt med én eksisterende aktør, én eksisterende person og ingen koblinger. Fire nye aktører og fire nye personer. Ingen eksterne kall, bilder, stedsopplysninger eller publisering. Importene brukte tilsvarende ferdig utfylt XLSX-pakke med fem titler og fem e-postadresser, uten rolle eller status. Tid til å lage selve kildefilen, innlogging og etterfølgende verifikasjon av databasen er utenfor målingen. Ny versjon ble kopiert fra lokal arbeidsgren under utvikling og bygget separat. Main ble hentet fra lokalt git archive på 61c4d82e8e2f8e249d71cdad41aefd2315c2ad23. Arbeidsflytene kjørte etter hverandre på samme Mac.

| Arbeidsflyt | Klikk | Tekstfelt | Tegn | Listevalg | Filvalg | Handlinger | API-tid | Automatisert tid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Editor, Opprett og Rediger | 38 | 20 | 201 | 0 | 0 | 58 | 4,69 s | 7,15 s |
| Main til importkvittering, fem ekstra roller gjenstår | 31 | 6 | 46 | 7 | 1 | 45 | 5,03 s | 13,72 s |
| Main inkludert etterarbeid til likt resultat | 56 | 11 | 46 | 7 | 1 | 75 | 8,80 s | 18,84 s |
| Ny import til likt resultat | 14 | 1 | 11 | 2 | 1 | 18 | 3,82 s | 7,43 s |

- Start ved ferdig innlastet aktøroversikt. Editor oppdaterte en kjent person og knyttet personen til kjent aktør, opprettet fire aktører og brukte «Opprett ny kontaktperson» fra hver av dem. Slutt ved siste gjenåpnede person.
- Import omfatter valg av importmodul, jobbnavn, kontor, reviewer, fil, pakkekontroll, jobbregler, analyse uten berikelse, gjennomgang, sluttkontroll og fullføring. Main brukte 0,52 + 2,31 + 9,79 + 1,10 sekunder til kvittering. Ny import brukte 0,51 + 2,31 + 3,49 + 1,12 sekunder. Main krevde rolle og status per kobling. Fem midlertidige «Kontakt» måtte fjernes i Rediger aktør etterpå for å nå samme sluttresultat. Dette tok 5,12 sekunder ekstra i den automatiserte prøven. Ny import viste aktiv status med tom rolle og krevde fem godkjenninger mot femten på main.
- Klikk er eksplisitte Playwright-klikk. Feltutfylling, tømming, listevalg og filvalg teller én handling hver separat. Tegn er antall innskrevne tegn, medregnet søk og jobbnavn. API-tid er samlet tid med minst én pågående fullført lokal API-forespørsel uten dobbelttelling ved overlapp. Den inngår i totaltiden, kan overlappe med handlinger og inkluderer ikke mellomrommet mellom statusforespørsler ved analyse.
- Etterkontroll i PostgreSQL viste samme fem aktører, fem personer, fem e-postadresser og fem aktive koblinger med tittel «Produsent», tom rolle, ingen duplikater eller publisering i alle tre. Begge eksisterende ID-er ble bevart.
- Ny import krevde 69 % færre handlinger og 95 % færre innskrevne tegn enn manuell registrering. Automatisk totaltid var 0,27 sekunder lengre. Dette måler teknisk venting og arbeidstrinn i ett enkelt utvalg. Aktiv arbeidstid, vurdering av faglig kvalitet og målet om minst 30 % lavere aktiv arbeidstid gjenstår til en tidsmålt eierprøve. Forslag til eierprøve er å bruke samme starttilstand i separate kopier, ta tiden på lesing, valg og inntasting, føre venting separat og kontrollere alle fem gruppene før sammenligning.
