# OpenAI-regnskap i staging etter C1

## Tillegg for C2

Et eksplisitt godkjent, versjonsbundet manifest med `discovery` satt til
`name-only-v1` og heltall `rounds` fra 1 til 3 gjelder bare ny C2-prøve.
`batch` versjon 2 beskriver første intervall. For hver tilleggsrunde
forskyves plassene med antall opprinnelige saker. Kontroller hele intervallet
mot eldre bolker. Lås også ubrukte plasser. Det reserveres penger for ett kall
om gangen. Neste runde har egen plass og krever avstemt forgjenger.
Maksbeløpet i Editor inkluderer alle tillatte runder.

Klienten sender ingen fasit. Tillat bare navn og eventuelt offentlig sted
per virksomhet. Kontroller at arbeiderens `IMPORT_C2_DIRECTORY_HOSTS`
bare inneholder klarerte vertsnavn for direkte oppføringer, adskilt med
komma. Tom liste gir ingen katalogoppslag. Kontroller slettefrist, tilgang
og pris før oppstart. Stopp arbeid ved utløp og slett midlertidig materiale
senest innen 24 timer. Ikke slett regnskapsboken eller utkastkvitteringer.
Ikke kjør flere betalende arbeidere samtidig.

[Eierbeslutningen 30. desember](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md)
erstatter tidligere økonomiske tall i [driftsnotatet](IMPORT_MODEL_TRIAL.md).
OpenAI har et kumulativt tak på 250 USD og varsel ved 187,50 USD.
Brave har egen ramme og eget regnskap. Ikke overfør kapasitet.
En ny økonomisk ramme gir ingen ny datatillatelse.

## Før og etter hvert kall

- Kontroller bekreftet modellpris, klarerte virksomheter, versjon, eier,
  Nord, avtale, utløp og tidligere forbruk. Kontroller eldre
  `ImportModelBudget` mot 5 kall, 254 800 reservert, 5 bekreftet,
  9 904 avstemt og ingen stans. Avvik stanser trafikken.
  Eldre databasegrenser og gamle jobber beholdes. Grunnbeløpet er
  48 296 + 254 800 = 303 096 mikro-USD, inkludert hele reservasjonen.
- Bruk alltid eksisterende `/ledger/research-v1.sqlite3`. Bevar filen ved
  tilbakeføring og utløp. Ved manglende eller usikker bok stoppes arbeidet
  til drift har gjenopprettet og avstemt den mot leverandøren.
  Ingen ny initialisering. `BEGIN IMMEDIATE` beskytter kontroll og reservasjon.
- Astra, åtte handlinger og 8 192 utdata gir maksimalt 1 521 792 mikro-USD
  per kall ved gjeldende tariff. 60 slike reservasjoner er maksimalt
  91,307520 USD. Fem eierplasser trenger inntil 7,608960 USD.
  8 USD holdes av innen totalen, så tekniske bolker stanser ved 242 USD.
  API oppgir maksbeløpet for den klarerte C1-listen og null ved simulering.
- Verifiser både forbruk og reservasjoner. Varsel `C1_BUDGET_75` fra
  operatørprosessen eller arbeideren følges opp av drift overfor eier.
  Avstem bruk, verktøy og pris mot OpenAI-prosjektet i UTC. Ved ukjent
  kostnad, mulig dobbeltbetaling, `PENDING` eller `STOP` beholdes full
  reservasjon. Stans og avklar med drift. Ikke prøv samme kall på nytt.
  Aldri legg forespørsel, navn, svar eller nøkler i kostnadsboken.

## Tillatelser

Gamle plasser 1–45 berøres ikke. Plassene 46–105 krever
`research_campaign.run(index, web.ASTRA, 8, digest, c1=True)` i en
separat operatørprosess. Bruk en privat, skrivebeskyttet
`/grant/approved.json` med SHA-256 festet separat i `KN_RESEARCH_PIN`.
Filen bruker `version=research_web.VERSION`, `issued` og `expiry` i
UTC-sekunder, `office`, `owner`, `agreement`, `strategies=[[ "gpt-6.3-astra", 8, 8192 ]]`
og `cases` som objekt med plassnummer som tekst og utelukkende
`name` og `place` per plass. Bare særskilt klarert offentlig
virksomhetsnavn og eventuelt offentlig sted. Ingen personer, CRM-innhold
eller Brave-data. Følg driftsnotatets frister og slett innen 24 timer.

Plassene 106–110 tilhører den nye eierjobben. Avtal starttid først.
Bruk [eksisterende C1-oppsett](../status/IMPORT_C1.md) med samme
`IMPORT_C1_JOB_ID`, `IMPORT_C1_MODE` og `IMPORT_C1_SHA256` i API og arbeider.
Behold originalt format for `/run/kn-c1/grant.json` og samme jobb,
grunnlag, revisjon og godkjent utvalg hele veien. Live krever
`IMPORT_C1_PAID=owner` og egen nøkkel kun i arbeideren.
Simulering skal aldri ha tilgang til nøkkelen.

## Fremtidige særskilt godkjente bolker

For nye plasser fra 111 må en ny, tidsbegrenset og separat festet
tillatelse i samme filformat også ha et felt `batch`. Eksempel for en
teknisk operatørbolk utenfor Editor, uten aktivering av noen jobb

```json
{"version": 2, "kind": "operator", "first": 111, "last": 170}
```

For Editor brukes `kind="editor"` og maksimalt fem plasser i en ny
sperret jobb. En operatørbolk kan ha inntil 60. Bruk et nytt ubrukt
sammenhengende intervall. Begge grenser er inkludert. Hele intervallet
skal være dekket av unike plasser i `cases`. Bind den nye filens
SHA-256 separat som beskrevet over. Alle tidligere kontroller gjelder.
Første betalte reservasjon binder hele den nye bolken til filens
kontrollsum i `batch_v2` i samme transaksjon, også plasser som ikke
brukes. Bare den aktuelle plassen belastes. Overlapp, endret tillatelse
eller gjenbruk av en betalt plass avvises. Ikke slett bindingene.
