# Editor – aktørkort, søk og registeroppslag

## Omfang og driftsstatus

Denne delen av eierbestillingen fra desember 2026 gjelder den ordinære
Editor-reisen før aktivering av felles profiler. Den endrer ingen modell,
migrasjon, funksjonsbryter, publiseringsregel eller PUBLIC-stil. Koden er
prøvd lokalt. Stagingdeploy, kontroll av faktisk registertrafikk fra staging
og visuell eiergodkjenning må dokumenteres separat.

I den alternative reisen for felles profiler følger ordmerket samme
navigasjonsregel. Fritekst der normaliseres også. Det separate skjemaet for
felles profiler har fortsatt et begrenset sett godkjente kjernefelt.
Registeroppslag, oppretting og aktørmodal i den reisen krever videre
integrasjon innenfor den delte skrivekontrakten. Den ordinære API-ruten skal
fortsatt stenges når felles skriveautoritet overtar.

## Slik brukes Editor

- Klikk **Editor CRM** for å gå til Aktører uten søk og filtre. «Bli her»
  beholder utkastet og søket. Vanlig retur fra detalj beholder filtrene.
  Innlogging beholder valgt rute og nettleserens historikk.
- Søk i Personer og trykk på en aktør. Aktørkortet åpner over listen.
  Lukk med krysset, Escape, klikk i bakgrunnen eller Tilbake.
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
  Kontrast mot hvitt er 5,43:1. Kategorier mot hvit tekst og underkategorier,
  redaksjonelle og interne tags mot svart tekst har minst 4,8:1.

Ved én brikke og en teller reserverer nettleseren plassen telleren trenger.
Teksten forkortes ved behov. Dette bevarer telleren på samme linje også
ved endret skriftbredde.
