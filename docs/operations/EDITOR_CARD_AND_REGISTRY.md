# Editor – aktørkort, søk og registeroppslag

## Omfang og driftsstatus

Etter aktivering av delt skriveautoritet bruker Editor tildelte profiler
og kontorets egne data. Eldre redigering forblir stengt. Se
[regresjon og verifikasjon](../status/EDITOR_RESTORE_2026-12-26.md).

## Felles aktør- og personkort

Hele aktørkortet åpner lesekortet. Navnet er kortets eneste tastaturstopp.
«Vis kort» og direkte redigering fra navnet er fjernet. Velg **Rediger**
på kortet. Personer starter med «Finn en person». Treff vises i tabell
med personnavn, aktører, kontakt, sted og kategorisering. Velg person-
eller aktørnavnet for å åpne tilhørende kort over søkeresultatet.
«Ny person» kan brukes uten en aktør. Legg eventuelt til koblingen etterpå.
Resultatlenker fra fullført import til `/organizations/{id}` og
`/people/{id}` går også til redigering.

Kortene åpnes over samme søk og filter. Lukk med krysset, Escape,
klikk utenfor, «Lukk» eller nettleserens tilbakeknapp. Lenker som
`/people?openOrg={id}` åpner også kortet ved direkte inngang.
Knappen «Editor CRM» nullstiller filtrene når navigasjonen godtas.

Arbeidslisten bruker bare profiler tildelt aktivt kontor. Hovedsøket
og «Søk tag» sammenligner bokstavstørrelse, mellomrom og Unicode på
samme måte. Fritekst inkluderer egne notater og interne tags.
Stedsnavn er tilgjengelige med lesetilgang til Steder.
Arkiverte aktører skjules også i personsøk og koblinger.
Oppretting av en aktør med navn som finnes i arkivet krever ulike
organisasjonsnumre når et treff ellers er tvetydig.

6B må være aktivt for å vise kontaktkanaler og koblinger på kortene.
Hver kobling vises med sin egen tittel og rolle. Offentlig merking
krever synlig aktør, aktiv og synlig person på aktøren og valgt kanal
på akkurat denne koblingen. Private kanaler forblir tilgjengelige
i den autoriserte arbeidslisten. En redigerer kan velge «Rediger»
og deretter kontaktpersonen for å endre opplysningene.

Kontrollert med fiktive data i Chromium ved 390 og 1366 piksler.
En egen prøve med bygd Editor, lokal Django, PostgreSQL 16 og
syntetisk 6B-overgang kontrollerte innlogging, forskjellig tittel
hos to aktører, kanalvalg, arkivering og gjenoppretting. Tre kanaler
og alle koblingene besto. Gjenoppretting publiserte ikke aktøren.

## Oppretting og register i felles profiler

- Velg aktivt musikkontor og «Ny aktør». «Hent fra BRREG» og «Bruk valgte
  felt» er tilgjengelig ved både oppretting og redigering. Et valgt
  kommunenavn blir et forslag til søk i Steder. Velg riktig sted før du
  lagrer, eller fortsett uten sted. Ved redigering går forslaget videre
  til aktørens egen stedsvisning. Det gamle kommunefeltet endres aldri.
- «Opprett aktør» lagrer en upublisert aktør med tilknytning og bildeansvar
  hos det valgte kontoret. Navn, beskrivelse, offisiell e-post, org.nr,
  nettside og valgte felles tags er felles. Interne tags og notat tilhører
  bare dette kontoret. Et valgt primærsted er privat fra start.
  [Godkjent bildevalg](IMAGE_DISCOVERY.md) lagres med aktøren. Offentlig
  bruk krever separat bekreftelse og publisering.
- Knappen «Åpne lagret aktør» går til resultatet. Ved tapt svar bruker
  Editor operasjonens UUID for å kontrollere om aktøren ble opprettet.
  Hvis utfallet fortsatt er uavklart, bruk «Kontroller lagret status»
  før du vurderer ny oppretting.

De to POST-rutene under
`/api/tenants/{id}/managed-profiles/organization/` krever aktive
tilganger, avtale og delt skriveautoritet. `brreg/` kontrollerer retten
til oppretting eller endring av aktuell aktør både før og etter registerkallet.
Kallet ligger utenfor databasetransaksjonen. `new/` bruker de eksisterende
skriverne for identitet, tilknytning, profil, tags, sted og bilde i én
transaksjon. Utløpt bildevalg, utdatert stedsrevisjon, ugyldig
organisasjonsnummer eller duplikatnummer i samme delingsdomene avviser
hele opprettingen. Nye steder opprettet i Steder lagres separat.

Krever den utvidede skrivekontrollen fra 0063 og bildekvitteringen fra
0064. Kategorier og sosiale lenker i delt Editor krever også 0068. Utvidet
revisjon kan kreve ny innlesing av en allerede åpen profil. Ved driftsfeil
stans berørt skriving og bevar lagrede data, kvitteringer og bildeansvar.
Lokale PostgreSQL-prøver dekker tilbakeføring, avtale- og rollekontroll,
nye felt, privat bilde, sted og kvittering. Chromium-prøvene bruker
kontrollerte svar og dekker blant annet feltvalg, opplasting og tapt svar.

## Forhåndsvisning

Utkastet viser felt med etiketter, valgt telefonpublisering, kategorier og
felles tags. Lagrede offentlige stedskoblinger, offentlig bilde og publiserte
kontaktpersoner innenfor kontorets tilgang hentes separat fra profilen.
Hver kobling viser egne titler og eksplisitt valgte kanaler. Private bilder,
notater, interne tags og ikke valgte kanaler holdes utenfor. Ny aktør
lagres upublisert. Bildetjenesten med godkjent kvadratisk utsnitt erstatter
tidligere oppdatering fra Open Graph i skjemaet.

## Slik brukes Editor

- Klikk **Editor CRM** for å gå til Aktører uten søk og filtre. «Bli her»
  beholder utkastet og søket. Vanlig retur fra detalj beholder filtrene.
  Innlogging beholder valgt rute og nettleserens historikk.
- Søk i Personer og trykk på en aktør. Aktørkortet åpner over listen.
  Bruk «Lukk», krysset, Escape, klikk i bakgrunnen eller nettleserens tilbakeknapp.
  Fra et personkort går samme handling tilbake til personkortet, også når
  du startet i Aktører og åpnet en annen aktør fra kontaktpersonen.
  En direkte adresse som `/people?openOrg=<id>` bruker det valgte kontorets
  autoriserte liste. Uten en tidligere kortvisning lukkes kortet til Personer.
- På kontaktpersoner står e-postene først, deretter telefonene. Primærverdier
  står først innen hver type. Telefonlenker bruker fortsatt serverens
  oppringingsadresse og eksisterende formatering. En avvikende eldre
  telefonverdi vises som tekst når lenken gjelder en annen primærtelefon. Aktørens beskrivelse og
  interne notat har hvert sitt felt med «Vis mer» ved behov.
- Hovedsøket og «Søk tag» bruker samme normalisering av Unicode, store og små
  bokstaver og mellomrom. Fritekst inkluderer profilens interne tags.
  Særskilt taggvalg bruker fortsatt type og ID. Kontorbytte tømmer tidligere
  søk, kort og forslag også når neste innlasting feiler.
- Kortet fordeler plass mellom hovedkategori, underkategori, redaksjonelle
  og interne tags. Velg et av tallene **+N** for å se alle verdiene.
- **Hent fra BRREG** står over organisasjonsnummeret i både nytt og eksisterende
  aktørskjema. Fyll inn nummer eller la feltet stå tomt for å søke med
  aktørnavnet. Velg treff ved navnesøk, huk av endringene du ønsker og trykk
  **Bruk valgte felt**. Se over skjemaet før vanlig oppretting eller lagring.
  Endringer i sammenlignede felt forkaster utdatert treff og avbryter ventende
  svar. Kontaktdata, fritekst, tags og bilder endres aldri av registerknappen.

## API og datagrense

`POST /api/tenants/<id>/organizations/brreg/` krever skrivetilgang og godtar
akkurat én streng, `org_number` eller `name`. Nummeret valideres med eksisterende
Modulus 11-logikk. Det gjøres ett oppslag på enhet, med oppslag på underenhet
ved 404. Ved navnesøk sendes bare utfylt navn og treffgrense til
[Enhetsregisterets åpne API](https://data.brreg.no/enhetsregisteret/api/dokumentasjon/no/index.html).
Hver av de to samlingene gir høyst fem treff. Ingen automatisk detaljhenting
eller videresending følger. Svar begrenses i størrelse og markeres `no-store`.

Svarene inneholder enhetstype, organisasjonsnummer, navn og eventuelt kommune
og rotadresse for nettsted. Private notater, tags, persondata og bilder fra
CRM inngår aldri i forespørselen. Klienten får ingen rå registerrespons.
Ugyldig input gir 400, slettet eller nedlagt enhet ved nummeroppslag gir 410,
tom treffliste gir 200 og kildesvikt gir 502. API-et lagrer ingenting.

## Verifikasjon

- `crm.test_editor_brreg` og `crm.test_internal_tags` på isolert PostgreSQL 16
  dekket blant annet tilgang før utgående kall, avvisning av ekstra felt,
  underenhet, slettet enhet, feil og tomme resultater.
- Lokalt Chromium mot bygd Editor, Django og samme isolerte PostgreSQL gjorde
  et offentlig navnesøk etter Brønnøysundregistrene via den synlige knappen.
  Ti radiovalg ble vist, inkludert underenhet. Et separat nummeroppslag på
  `974760673` fylte bare valgt kommune. Eget navn besto. Gjenåpning etter
  oppretting og separat databasekontroll bekreftet et upublisert testkort
  uten nettsted. Ingen stagingdata ble brukt.
- `frontend/tests/e2e/editor-december.spec.ts` dekker modalretur og fokus på
  mobil og stor skjerm, lange navn, fire separate tellere ved 320, 389, 390,
  1366 og 1440 piksler med kontroll av halve pikselbredder, kombinert
  filtrering, kontorbytte, navigasjonsvern og
  selektiv bruk av registerverdier med forsinket svar.
- Editor bruker #017954 for ordmerke, handlinger og aktiv navigasjon.
  Kontrast mot hvitt er 5,43:1. På delte Editor-kort er teksten hvit på
  hovedkategori (7,94:1), underkategori (2,63:1) og vanlig tag (4,30:1).
  Intern tag har svart tekst (17,13:1). Hvit tekst på blått og grønt
  er under 4,5:1. Eier valgte disse fargene 26. desember 2026.
  Lesbarhetskonflikten står åpen til visuell vurdering.

Ved én brikke og en teller reserverer nettleseren plassen telleren trenger.
Teksten forkortes ved behov. Dette bevarer telleren på samme linje også
ved endret skriftbredde.
