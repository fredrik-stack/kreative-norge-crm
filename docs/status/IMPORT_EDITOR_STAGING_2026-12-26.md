# Import 2.0 og Editor til staging

Senere samme dag ble [delt Editor gjenopprettet og kontrollert](EDITOR_RESTORE_2026-12-26.md)
på `38cf8ed6` med skjema 0068. Oppføringene her gjelder den tidligere
importleveransen og dens driftskontroller.

Eierbestillingen 25.–26. desember 2026 viderefører ADR-005, 007–009 og
011–013, UX v6 revisjon 4 med O-24 og UI-6. Den erstatter stoppunktet
etter lokal 7C. Målet er én operativ Import i Editor for eier, fra egen
kilde til rapport og gjenåpnet profil. Visuell sluttaksept gjenstår.
Produksjon og valg om publisering av virkelige opplysninger ligger utenfor.

| Del | Omfang og kontroll | Ved oppstart |
| --- | --- | --- |
| A | Editor-navigasjon, autoriserte tags, kontaktvisning, BRREG, grønn profilfarge #017954 | Under arbeid |
| B | Felles bildevalg, nettside og eierbegrenset Brave, nye kvadratiske sett med lesbar og sperresikker eldre historikk | Under arbeid |
| C | Relasjonstitler, kontrollert datamapping, reversibelt kontorarkiv og separat rydding av bekreftede tester | [Lokal etterføring av redaksjonelle tags](../operations/SHARED_EDITORIAL_TAGS.md) krever nytt komplett godkjent grunnlag |
| D | Prototype, 7A–7C, atomisk fullføring og PUBLIC-differanse i 7D, versjonert kopi fra Sheets i 7E | Lokal 7C-retting er utgangspunkt for sammenligning |
| E | Worker, retensjon og restore, rettigheter og avtale, verifisert overgang fra gammel import med lesbar historikk og Eksport | [Worker og driftskrav](../operations/IMPORT_V2_ANALYSIS_WORKER.md) |

## Utgangspunkt før endringer

GitHub main på 865f3e9 etter #163, grønn push-CI og ingen åpen PR.
Den lokale endringen 470bee1 bygger på denne og er sikret separat.
Rekonstruert syntetisk API-kilde er kontrollert mot denne revisjonen.
Frontend på loopback serverte index-DHO3vpX8.js. Den bruker lokale
bildeforslag. Godkjent HTML på 200 869 byte har samme SHA-256 som i
[UX-spesifikasjonen](../features/IMPORT_2_0_UX_SPEC_V6.md).

Staging 26. desember før tiltak har 265959f7 i utsjekken, samsvarende
API-stikkprøver og index-Cx_LD_ni.js. Skjema 0062 med 94 tabeller og tom
videre plan. 129 aktører, 178 personer, 201 koblinger og 263 kanaler.
Én aktør og 21 personer mangler domenebinding. Det er 76 eldre tagger mot
62 kilder ved forrige mapping. 53 gamle jobber, hvorav 38 uferdige. Ingen
tilgjengelige kildefiler målt via gammel lagringskontrakt. Ingen v2-jobber.
24 relevante funksjonsvalg er fortsatt avslått. Avtale og medlemskap
mangler. Eldre kartlegging kan ikke brukes til å aktivere delt skriving.

## Leveranse og vern

Hver kodeleveranse krever egen kontroll av diff, tester, separat review og
grønn PR- og main-CI. Ved deploy varsles skrivepausen før ny baseline.
Sammenlign objektverdier, relasjoner, private filer, bildehistorikk,
sikkerhetsjournal og PUBLIC. Fullverifiser backup før og etter, og prøv
begge i nettverksisolert PostgreSQL 16. Ingen restore over levende data.
Etter nye skrivinger kreves kompatibel fremoverretting. Behold råevidens,
avtaler og personopplysninger utenfor Git. Eieren aksepterer avtalen selv.

## Eierbeslutninger 26. desember 2026

Disse beslutningene gjelder staging. Avtaletekst, juridisk referanse,
identiteter, kontaktvalg, tildelingsplan og sammenligninger per profil
ligger i lukket driftsgrunnlag utenfor GitHub.

* Eier skal ha Superadmin på alle sju kontorer, Nord som standardkontor,
  forvaltning av medlemskap og publisering av godkjente delingsavtaler.
  To ulike autoriserte kontoer skal ivareta forbudet mot selvutpekning
  og egne rolleendringer. Den særskilte medlemskapsfullmakten til
  driftsoperatøren gjelder bare etableringen og trekkes tilbake per
  kontor etter bruk. Ingen innlogging som den andre kontoen.
* Eier har bekreftet mandatet og godkjent en midlertidig avtale, versjon
  1. Bare eier selv kan akseptere den for egen konto. Produksjon krever
  senere ferdigstilling og kontroll av brukeravtale og personvernerklæring.
* Overgangen er godkjent ved uendret grunnlag og uendret offentlig innhold.
  Behold alle 307 profiler med opprinnelige ID-er og riktig bildeansvar.
  Kopier 12 notater med tekst og bevar 27 uttrykkelig tomme felt.
  Behold de 11 interne taggene innenfor eget kontor. Fullfør
  redaksjonell mapping med 14 nye kilder og 47 manglende koblinger.
  Bare identiske par av navn og slug kan bruke samme begrep.
* Bevar eksplisitt hver av 19 synlige flertydige titler. La fem skjulte
  koblinger stå uten tittel. Følg godkjent plan for øvrige koblinger.
  Bevar 213 offentlige kanalvisninger på 181 personvisninger.
  Ikke bruk den globale tittelen som kilde for nye koblinger.
* 215 entydige stedsforslag kan knyttes privat. 70 tvetydige og 22
  tomme felt får ingen automatisk kobling. Behold gammel tekst og
  utsett byttet til strukturert tekst som eneste grunnlag.
* [Retensjon](../operations/IMPORT_V2_RETENTION.md) og lesbar historikk
  for alle 53 gamle jobber er endelig godkjent. Behold original status
  og datoer, også for de 38 uferdige. Ingen konvertering, ny kjøring
  eller gjenopptak av gamle jobber.
* Reelle registeroppslag og eierbegrensede bildesøk er godkjent innenfor
  eksisterende rammer. Bruk BRREG og Brave også ved kontroll av
  automatisk bildesøk uten hjemmeside. Ingen ny betalt modelltjeneste
  eller høyere kostnadsgrense er godkjent.
* Tillatt skriveprøve er én gjenkjennelig upublisert prøve hos Nord.
  Ingen reelle profiler brukes til testskriving. Prøven beholdes
  upublisert til eier er ferdig, med kontrollert opprydding og revisjonsspor
  etterpå. Offentlig endring prøves på isolert grunnlag.
* Eget Google-prosjekt for staging er godkjent. Bruk
  [Google Sheets med lesetilgang](../operations/IMPORT_V2_GOOGLE_SHEETS.md).
  Innlogging og samtykke utføres personlig. Ingen synkronisering.

## Sikkerhetskopier og isolerte prøver

Ved kontroll 26. desember var ordinær Borg-rotasjon 14 daglige,
8 ukentlige og 12 månedlige. Den verifiserte Storage Box-katalogen
hadde 26 ordinære arkiver, datert 2. august til 25. desember. Eieren
kontrollerte i Hetzner-konsollen at daglig Cloud Backup var aktiv,
med sju tilgjengelige kopier. Den siste var omtrent ti timer gammel.
Ingen Cloud Snapshots var registrert. Automatisk Storage Box-snapshot
var av og manuelle snapshots var ikke brukt. Ingen innstillinger ble
endret under kontrollen.

I et eget midlertidig Borg 1.2.8-lager med syntetiske referanser ble
uavklart sletting og tap av lokal bekreftelse avvist. Bekreftet
gjenopptak, eksport og full verifisering besto. En eldre liste over
aktive kilder som inneholdt en slettet referanse ble avvist. Kall til
operatørcontaineren var simulert i denne prøven. En separat PostgreSQL
16-prøve uten nettverk verifiserte faktisk pg_dump og gjenoppretting
to ganger med én slettet og én bevart jobb. Det ordinære lageret og
driftsoppsettet må prøves og kontrolleres etter installasjon.

Den isolerte databasetesten av alle fem migrasjoner brukte en kopi av
den faktiske skjemastrukturen. Den bekreftet 94 til 103 tabeller og
nettverksisolert tilbakeføring. Ingen endring av staging følger av
de lokale prøvene.

## Verifikasjon før den samlede aktiveringen

Den første utrullingen av Editor er kontrollert på staging. API og web
gikk fra `265959f7` til `4f69b1e7` etter #164, #165, #166, #171 og #167.
Skrivepausen varte fra 02.27.14 til 02.31.12 norsk tid 26. desember,
238 sekunder. Kontrollene fortsatte på serveren da utviklingsmaskinen
mistet tilkoblingen i hvilemodus. Sluttvarselet ble derfor forsinket.
Kontroll av resultatet etter ny tilkobling bekreftet normal tjeneste
og aktive timere.

| Kontroll | Resultat på `4f69b1e7` |
| --- | --- |
| Skjema | Uendret 0062, 94 tabeller, 92 sekvenser og alle 9 167 rader identiske |
| Filområder | 925 mediefiler og to filer i privat importområde bevart |
| Offentlig visning | 123 publiserte aktører bevart. Uendret sikkerhetslogg på posisjon 259 |
| Sikkerhetskopier | Før- og etterkopi fullverifisert og gjenopprettet i hver sin isolerte PostgreSQL 16 uten nettverk |
| Funksjoner | 24 målte innstillinger fortsatt av. Ingen aktiv analysearbeider |
| BRREG | Ekte tjenestekall fra API-prosessen. Eksakt navnetreff på 348 ms og samme resultat ved nummeroppslag på 167 ms |
| Nettsted med logo og foto | Faktisk HTML etter 3 068 ms, liten WebP-logo etter 3 621 ms, WebP-foto etter 4 055 ms |
| Nettsted uten gjenkjent logo | HTML etter 616 ms. Seks forslag klassifisert som foto. Første WebP etter 1 176 ms |

Nettstedene ble lest én gang hver fra staging. Tidene er fra oppstart
til dekodet forhåndsvisning, målt fortløpende. Verken originalen eller
forslaget ble lagret. Dette viser transport, rangering og bildebehandling
i tjenesten. Klikk i innlogget Editor, søk gjennom Brave og lagring må
måles separat. Se også [sammenligningen av fem nettsteder](../operations/IMAGE_DISCOVERY.md).

## Eierbeslutning om visningsrekkefølge

Eieren godkjente 26. desember [norsk alfabetisk visning av personkort](../operations/CONTACT_RELATIONS.md)
som eneste unntak fra uendret PUBLIC ved overgangen. Sorter etter vist
navn med fornavn først. Hold e-post foran telefon og primærverdien først
innen hver type. Førmålingen på staging omfattet 123 aktørsider med
181 personkort og 213 kanalvisninger. 43 sider viste flere personer.
Sortering med `nb-x-icu` flytter 70 kort på 30 sider. Rekkefølgen i
eksisterende API blir den samme på dette grunnlaget.

Kontroll før den første skrivingen krever samme omfang og godkjent
datagrunnlag. Etter omleggingen sammenlignes hvert kort på sin kobling,
inkludert alle synlige tekster, attributter og lenker i riktig rekkefølge.
Også innholdet utenfor kortene og taksonomien skal samsvare. Et tidligere
tomt felt skal fortsatt stå tomt. Sammenligningen ser bort fra innrykk
mellom HTML-elementer. En separat syntetisk prøve på PostgreSQL 16 har
dekket alle 307 profilene og hele omfanget av offentlige visninger.

## Dokumentasjon og avgrensede prøver

- [Skjerm for skjerm med v6 revisjon 4, før og rettet app](../operations/IMPORT_V2_UX_DECEMBER.md),
  [sluttkontroll, offentlig virkning og resultat](../operations/IMPORT_V2_FINAL_UI.md)
  og [Google Sheets](../operations/IMPORT_V2_SHEETS_UI.md) har til sammen
  39 saniterte sammenstillinger. Avvik i faktisk rendret reservefont og
  mobilgrensen er dokumentert i sammenligningen.
- [100 og 500 aktører gjennom hele reisen](../operations/IMPORT_V2_VOLUME_DECEMBER.md)
  tok henholdsvis 24,48 og 174,22 sekunder i lokal Chromium. Begge prøvene
  hadde en offentlig endring med bilde på isolert grunnlag.
- [Arkivering og sletting](../operations/ORGANIZATION_ARCHIVE.md) er
  separate valg. Lesekontrollen av den konkrete ordinære aktøren med
  slettevern viste både en kontortildeling og en bildeutgivelse med
  PROTECT. Én aktiv personkobling er bevart. Bare eier avgjør denne
  arkiveringen i Editor.
- [Lagring og kontroll etter tapt svar](../operations/IMPORT_V2_COMPLETION.md),
  [worker](../operations/IMPORT_V2_ANALYSIS_WORKER.md),
  [retensjon](../operations/IMPORT_V2_RETENTION.md) og
  [gjenoppretting](../operations/BACKUP_AND_RESTORE.md)
  beskriver de operative kravene. Utgått arbeidsgrunnlag skal holdes
  borte også når sikkerhetskopien er eldre enn slettingen.

## Kontroll av den integrerte versjonen

Følgende 35 PR-er er flettet med ordinær merge i denne rekkefølgen.
Hver leveranse har egen gjennomgang og PR-kontroll. En kontroll mot
Git-historikken bekreftet begge foreldre på hver merge og at filene i
`b0fd57b3a9c8d7810345e20b4892b4b02fb33f66` på main var identiske med
det lokalt testede treet `e8a4840caa1adad2b265221aaa41959a74adaa02`.

| Etappe | PR-er i rekkefølge |
| --- | --- |
| Grunnlag og tidlig Editor | #164, #165, #166, #171, #167 |
| Import, profiler og bilde | #168, #170, #172, #177, #169, #185, #173 |
| Arkiv, bildevalg og sluttkontroll | #175, #178, #174, #193, #194, #192 |
| Retensjon, Sheets og PUBLIC | #183, #179, #190, #189, #196, #187, #184 |
| Historikk, endelig Editor og bildesøk | #176, #180, #186, #195, #197, #181, #182, #188, #191, #198 |

Den integrerte Django-prøven i PostgreSQL 16 gikk gjennom 1 209 tester
på 777 sekunder. 1 208 bestod og én var hoppet over. To tidligere
kjøringer ble påvirket av henholdsvis hvilemodus under en tidsprøve og
manglende migreringsdata i en gjenbrukt testdatabase. En ny database
og 41 avgrensede prøver bekreftet rett oppførsel. Ingen tidsgrenser
eller tilgangskontroller ble endret. Etter backendprøven ble bare
bildepanelet og de tilhørende frontendtestene endret.

138 Vitest-prøver og bygg bestod på samlet kode og på ny eksport av
faktisk main. Hovedpakken er 523 kB før komprimering. Vite varsler om
størrelse. 108 Chromium-prøver bestod med separat PostgreSQL, PUBLIC
og testbro for bilder. 40 valgfrie prøver inngikk ikke i standardkjøringen.
Første lokale forsøk manglet PUBLIC-serveren og fire prøver feilet
derfor med avvist forbindelse. Editor-prøver med simulerte svar gir
også meldinger fra utviklingsproxyen for kall uten lokal tjener.

En separat tester gikk fra vanlig innlogging gjennom Editor og Import
med én ny Excel-pakke på lokal PostgreSQL og arbeider. Manuelle
opprettingsutkast ble forkastet. Bare fullføring av import opprettet én
upublisert aktør med godkjent bilde. Rapport, gjenåpning og visning på
laptop og mobil ble kontrollert. Prøvene dekket null, ett og to viste
forslag, duplikatvern og bevaring av eksisterende bilde. Utgående
tjenester og sikkerhetsbro i denne prøven brukte simulerte svar.

## Kode og skjema i staging

Alle 35 ordinære merger fikk grønn kontroll på sin faktiske mergecommit.
[CI for den samlede versjonen](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/51908071805)
bekreftet alle seks jobber, inkludert bildevern og sikkerhetskopiering.
Bygg på verten og forhåndskontroll ble gjennomført separat før aktivering.

Skrivingen ble stanset 07.38.03 og frigitt 07.42.30 norsk tid
26. desember 2026. Etter 267 sekunder kjørte API og web på `b0fd57b3`
med hovedfil `index-bdVjblBi.js`. Migrasjonene 0063–0067 opprettet ni
tomme tabeller og fem tekniske migreringsrader. Skjemaet hadde 103
tabeller uten gjenstående migrasjoner. Maskinell kontroll av de 94 gamle
tabellene og 92 sekvensene bekreftet alle de 9 167 opprinnelige radene
og ingen endring i applikasjonens tellere.

Begge kopiene bestod fullverifisering og fullstendig sammenligning av
arkiverte filer ved nettverksisolert gjenoppretting. Databasecontainer,
konfigurasjon, avhengigheter, mediefiler, statiske filer og historisk
bildelogg ble bevart. Bildesikkerheten bestod gjenlesing av blandede
formater. PUBLIC beholdt data og eldre bilder med kontrollert kvadrat
i delingsmetadata. Importområdet var privat, med tilgang bare fra API,
og timerne var i drift igjen. Alle 24 kontrollerte funksjonsvalg var på
dette tidspunktet fortsatt av. Arbeideren var heller ikke startet.

## Etablering av eiertilgang i staging

Ved utpakking av privat driftsgrunnlag hadde filene lokalt eiernummer.
Kontrollen stoppet før skriving. Filinnholdet ble verifisert mot pakken
før drift satte riktig eier i den lukkede rotkatalogen. Ny utpakking
bruker serverens eier. Kontrollene av tilgang og private filrettigheter
er uendret.

Et eget skrivevindu fra 07.45.54 til 07.50.17 norsk tid varte 263
sekunder. 9 172 eksisterende rader ble bevart. 38 nye rader dokumenterer
den godkjente etableringen. Kontroll mot kjørende API og etterfølgende
uavhengig lesekontroll viser følgende.

- Sju aktive Superadmin-medlemskap, Nord konfigurert som standardkontor.
- Åtte varige fullmakter hos eier. Sju midlertidige fullmakter ble
  tilbakekalt etter hvert sitt medlemskap. Ingen aktive fullmakter
  hos den midlertidige operatøren.
- Én publisert avtaleversjon for staging. Ingen aksept ble registrert
  ved etablering. Eier må selv åpne **Tilgang og avtale** og akseptere.
- Begge kopiene ble fullverifisert. Hver isolerte gjenoppretting samsvarte
  med datagrunnlaget på sitt tidspunkt. Timerne ble startet igjen. De to
  siste vinduene ga fire forskjellige sikkerhetskopier med verifiserte
  kvitteringer.
- Tilgangsadministrasjon var aktiv. Streng delt tilgang, Import 2.0 og
  analysearbeideren var fortsatt av. Alle 53 eldre jobber var bevart.

Offentlig Chromium-prøve via HTTPS kontrollerte to reelle aktørsider
ved 1 440 og 390 piksler. Begge viste sitt eget kvadratiske bilde,
identisk med delingsbildet, uten vannrett rulling. Kontrollen fant ingen kort med
telefon før e-post. Prøven krevde ingen innlogging.

## Historisk kontroll før aktivering av delt skriving og Import

**Status 26. desember kl. 07.54 norsk tid.** Kode og kontoetablering er
verifisert i staging. Den uavhengige kontrollen bekreftet 336 filer i
API-et, 36 filer på web, alle seks aktive pakkefiler og uendret database
mot etterkopien. Alle 103 tabeller og 101 sekvenser stemte. 123 aktører,
181 personkort og 213 kanalvisninger var bevart. Bildeloggen var fortsatt
på posisjon 259. Tre timere var aktive. Anonym tilgang til administrasjon
av medlemskap ble avvist med HTTP 403.

Den separate isolerte kontrollprosessen krevde samme eksplisitte
vertsnavn som staging. Første forsøk stoppet i innstillingskontrollen.
Etter at prosessen arvet godkjent vert fra kjørende API, bestod den
skrivebeskyttede kontrollen av grunnlaget for alle 307 profiler og de
123 offentlige sidene. Kontrollen bekreftet også 30 sider og 70 kort
med forventet endring i rekkefølge. Det er fortsatt et førmål.

## Kontrollert overgang 26. desember 2026

Etter eiers personlige aksept av versjon 1 kontrollerte drift gyldig
avtale, kontor og fullmakter før overgangen og på nytt med stengt
skrivetilgang. PR #199 oppdaterte dokumentasjonen. Den [grønne kontrollen
av hovedgrenen](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/51914680327)
gjaldt `6e1e6694`. Staging brukte fortsatt `b0fd57b3` og skjema 0067.

Førmålingen etter stans omfattet 9 212 rader i 103 tabeller. Drift
kontrollerte nye rader og endringer i enkeltfelt mot de private planene.
Ingen av de 307 profilene skiftet identitet. Datoer, gamle tekster,
kontaktverdier, bildehistorikk og publiseringsvalg ble bevart.

| Område | Verifisert på staging |
| --- | --- |
| Kontor | 22 manglende tilknytninger etterført. Bildeansvar registrert for alle 129 aktørene |
| Private felt | 39 notatfelt fordelt på fem aktører og 34 personer. 12 med tekst, 27 tomme. Alle 11 interne tagger bevart |
| Redaksjonelle tagger | 14 nye felles begreper og 47 koblinger. 76 tidligere tagger svarer til 72 felles begreper |
| Kontakter | 201 personkoblinger og 263 kanaler kontrollert. 213 eksplisitte valg viderefører tidligere offentlig visning |
| Steder | 28 steder og 216 private koblinger på 215 profiler. Opprinnelig stedstekst er fortsatt grunnlag for offentlig visning |
| Testhistorikk | To bekreftede tester arkivert i egen operasjon. Ingen fysisk sletting. Åtte bildevalg og fem utgivelser bevart |

Etter arkiveringen var det 10 341 rader. Begge operasjonene er avsluttet.
Ved avvik skal drift beholde kvitteringene og rette fremover. Den gamle
skriveveien kan ikke gjenåpnes over det nye grunnlaget.

### PUBLIC etter overgangen

Alle 123 aktørsidene ble rendret på nytt. Sammenligning av innhold og
HTML-attributter per kobling bekreftet at bare rekkefølgen på 70 kort
fordelt på 30 sider ble endret. Alle 181 personkort og 213 kanalvisninger
samsvarte med førmålingen. Kontrollen omfattet også innholdet rundt
kortene, taksonomi og det ene tomme kontaktfeltet. Postgres brukte
`nb-x-icu` med samsvarende installert og faktisk versjon.

En anonym nettleser åpnet de samme to aktørsidene igjen ved 1 440 og
390 piksler. Den målte samme kontaktrekkefølge, kvadratiske bildefil,
ramme og delingsbilde som før. Ingen av sidene hadde vannrett rulling.

### Sikkerhetskopier, tjenester og gjenåpning

Skrivevinduet varte fra kl. 10.45.39 til 10.56.25 norsk tid, totalt
646 sekunder inkludert etterkontroll. Før- og etterkopi hadde hver sin
Borg-referanse. Begge bestod fullverifisering og nettverksisolert
gjenoppretting i PostgreSQL 16. Alle rader, 101 sekvenser, skjema,
migrasjoner, medier og private importfiler ble sammenlignet med
målestanden da hver kopi ble tatt. Ingen tilbakeføring over staging.
De fire skrivevinduene omfattet til sammen åtte slike gjenopprettinger.

Én [analysearbeider](../operations/IMPORT_V2_ANALYSIS_WORKER.md) med
samme avbildning som API-et bestod oppstart, helsesjekk og omstart.
API og arbeider deler 32 MiB privat tmpfs med `noswap`. Arbeideren
har bare lesetilgang til importlageret. Den daglige
[retensjonsjobben](../operations/IMPORT_V2_RETENTION.md) ble kjørt med
tom kø. Første krypterte bevisarkiv ble etablert og gjenlest.
Kontrollen omfattet reell Storage Box, uendrede eldre arkiver og
slettingskontroll ved gjenoppretting. Faktisk sletting av utgåtte jobber
og tilbakeføring fra en eldre kopi er prøvd på isolert testgrunnlag.

Ved første gjenåpning ventet driftskontrollen fortsatt HTTP 302 på
`/admin/`. Den fikk 403 og stanset web, arbeider og retensjonstimer.
Databasen samsvarte med etterkopien. [Tilgangsvernet](../../crm/managed_authority.py)
skal stenge admin etter overgangen, også for Superadmin. Drift rettet
forventningen i den private kontrollen og gjenopptok tjenestene uten
å gjenta dataovergangen eller initialiseringen. Både admin og adminlogin
ga 403 med `managed_admin_unavailable`, og gammel aktørinngang ga 403
med `managed_legacy_route_closed`. Alle tre svarene forbød mellomlagring.

Etter gjenåpning var fire timere aktive, og en separat kontroll bekreftet
at 103 tabeller og 101 sekvenser fortsatt samsvarte med etterkopien.
Kontrollen bekreftet 336 filer i både API og arbeider, 36 webfiler,
925 mediefiler og uendret bildelogg på posisjon 259. Av 25 kontrollerte
funksjonsvalg var 21 på. Kontroll over HTTPS bekreftet
alle fem JS- og CSS-filer, seks bildevarianter, to adresser med videresending
og avvist anonym tilgang til importkontekst, jobber og historikk.

### Importoversikt ved åpning

En intern lesekontroll med eiers tilgang viste tom ny kø, tilgjengelig
analyse og gjennomgang. Alle 53 tidligere jobber var bevart og 38 var
synlige for eier hos Nord. Kontorets antall og det samlede antallet
uferdige jobber er to forskjellige målinger. Bruk **Import → Importoversikt
→ Tidligere importhistorikk** for å lese egne tidligere jobber hos valgt
kontor. De opprinnelige kildefilene var utilgjengelige i staging.

På tvers av kontorene viste de ordinære listene 127 aktører og 178
personer. De to arkiverte testene var utelatt fra søk, lister og PUBLIC
og fra alle 14 kontroller av importtreff. Kontrollen leste sju tomme
eksportkøer. Eksisterende Eksport kan opprette og vise køoppføringer.
Filgenerering er fortsatt uferdig. Ingen eksportfil ble laget.

En første HTTP-forespørsel fra standardklienten i Python til `/import`
fikk 403. Verifikasjonsklienten og Chrome fikk 200. I anonym Chrome
viste `/import`, `/import-v2`, `/import-export` og `/export` vanlig
innlogging uten å røpe innhold. Ruting etter innlogging følger
[inngangene i Editor](../../frontend/src/App.tsx).

### Avgrensning ved gjenåpning

Den interne lesekontrollen erstatter ikke en innlogget prøve.
Ved gjenåpning gjenstod uavhengig kontroll av bildealternativer uten
nettside, offisielt nettsted, oppslag med BRREG-knappen og én upublisert
Excel-import fra kilde til rapport, lagret bilde og gjenåpnet aktørkort.
Kontroller tidligere rader, filer og hele PUBLIC på nytt etter prøven.
Hold prøveaktøren upublisert til eieren er ferdig med gjennomgangen.

[Google-oppsettet](../operations/IMPORT_V2_GOOGLE_SHEETS.md) manglet
offentlig klient-ID ved åpning. Eieren må selv logge inn og samtykke
før den virkelige prøven av konto, regneark, fanevalg og lagret kopi.
Visuell sluttgodkjenning tilhører eier. Ingen produksjonsendring.

## Google-klient på staging 26. desember 2026

Etter [PR #200](https://github.com/fredrik-stack/kreative-norge-crm/pull/200)
brukte staging fortsatt API og web fra `b0fd57b3`. Eieren gjorde
nettklientens offentlige ID tilgjengelig i en privat fil. Ved lesing
fjernet operatøren et adresseprefiks og validerte deretter hele feltet.
Det ble verken sendt forespørsler til denne adressen eller brukt en
klienthemmelighet.

Første forhåndskontroll manglet sammenligningsgrunnlaget for én privat
kontrollfil. En ny kontroll med riktig grunnlag oppdaget deretter
en ordinær innlogging siden aktiveringen. Drift bekreftet at endringen
omfattet én brukerrad med nytt innloggingstidspunkt og én sesjonsrad.
Ingen CRM-rader eller tellere var endret. Begge forsøkene stanset før
tjenestene ble berørt. Ny førmåling tok med den innloggede tilstanden.

Skrivevinduet varte i 270 sekunder fra kl. 11.27.42 til 11.32.13
norsk tid, med tidspunktene rundet til nærmeste sekund. Bare API-et
ble opprettet på nytt med offentlig klient-ID. Database, web og
analysearbeider beholdt sine containere og sin konfigurasjon.

- Begge sikkerhetskopiene ble fullverifisert og prøvd hver for seg
  i nettverksisolert PostgreSQL 16. Alle 10 341 rader, 103 tabeller,
  101 sekvenser, migrasjoner, mediefiler og private importfiler
  samsvarte med førmålingen. Drift kontrollerte sikkerhetsloggen
  for bilder separat på verten. Totalt har drift prøvd ti
  gjenopprettinger fordelt på fem skrivevinduer.
- Arbeideren kom tilbake med frisk helsestatus. Alle fire timere
  var aktive. HTTPS-kontrollen bekreftet uendret PUBLIC, webpakke,
  bilder og tilgangssperrer. Administrasjon og eldre skriveveier
  var fortsatt stengt.
- Det kjørende API-et hadde en formatgodkjent klient-ID i den
  autoriserte importkonteksten. Anonym tilgang ble avvist.
  Denne kontrollen sendte ingen data til Google. Prøven av
  [den virkelige Google-flyten](../operations/IMPORT_V2_SHEETS_UI.md)
  krever personlig pålogging og samtykke i nettleseren.

En ny lesekontroll av historikken bekreftet at alle 53 jobber tilhørte
eier, 38 hos ett kontor og 15 hos et annet. 15 var fullført, 18 ventet
på gjennomgang, 15 hadde statusen «Forhåndsvisning klar» og fem var
lastet opp.
Det var 1 504 lagrede rader. Ingen gamle kildefiler, forhåndsvisningsfiler
eller feilrapportfiler var tilgjengelige i staging ved kontrollen.

Kl. 11.41 ventet den uavhengige prøven fortsatt på personlig innlogging
i et eget Chrome-vindu. Verken ny kilde, lagret profil eller reelle
Brave-treff var påvist i denne prøven. Innlogging i en annen nettleserøkt
overfører ingen sesjon til prøven. Det gjenstod også å bekrefte personlig
Google-samtykke og en lagret kopi fra et faktisk regneark.
