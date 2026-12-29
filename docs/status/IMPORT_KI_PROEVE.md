# KI-prøve for Import 2.0

**29. desember 2026.** [ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md)
godkjenner sammenligningen og betinget videreføring til én ny jobb i Nord.
[Driftsveiledningen](../operations/IMPORT_MODEL_TRIAL.md) beskriver tekniske
vilkår. [Prosjektstatus](PROJECT_STATUS_CURRENT.md) viser hva som faktisk er prøvd.
Det [tidligere kostnadsscenariet](https://github.com/fredrik-stack/kreative-norge-crm/blob/7040a924902b10fbbd6c1fd3481ed6c5ddbe97d1/docs/status/IMPORT_KI_PROEVE.md)
er historisk. Større utvalg og bildeprøve krever egen beslutning.

[Resultater fra første reelle sammenligning og femaktørjobben](IMPORT_GLOBAL_RESULTATER.md).

## Før første kall

- Kontroller separat Global-prosjekt, skjult servernøkkel, deling til
  trening avslått, `store=false`, strengt svarformat og ingen verktøy.
  Gjeldende stagingbeslutning krever verken europeisk behandling eller ZDR.
- Kontroller modelltilgang i prosjektet og faktisk støtte i Responses.
  Før opp tilgjengelige modeller, versjoner, eventuelle nyere egnede modeller
  og konkrete årsaker til utelatelser. Et treff i modellisten er ikke
  tilstrekkelig som bevis på et vellykket kall.
- Kontroller utgående data, kostnadsstopp, tidsavbrudd og avvisning av
  ugyldige svar med syntetiske prøver. Ingen eierjobber eller tidligere
  analyser brukes. Hold de fem sluttsakene utenfor sammenligningen.
- Bruk egne korte tekster fra de ti klarerte offentlige virksomhetskildene.
  Verifiser rettigheter og opphav for hvert alternativ. Utelat persondata,
  kontakter, CRM-uttrekk, interne opplysninger og bilder. Ingen rå eller
  avledede Brave-data, heller ikke nettadresser, testfasit eller signaler
  fra ny innhenting på et nettsted funnet gjennom Brave.

## Trinn 1 – isolert blind sammenligning av beskrivelser

1. Lås kildetekster, alternativer og fasit før kjøring. Oppbevar fasit
   separat. Ta med tilfeller der et utdrag gjelder feil virksomhet eller
   der kilden gir for svakt grunnlag. Identifiser hvilke valg som er
   korrekte og kan brukes uendret, og når det er riktig å avstå.
2. La reglene og alle tilgjengelige kandidater løse samme oppgave på
   samme grunnlag. Bruk identisk instruks og svarformat for modellene.
   Dokumenter tokenramme, resonnering og tidsfrist per modell. Gi rom for
   både resonnering og ferdig svar. Skill avkorting, teknisk avvisning
   og tidsavbrudd fra bevisst avståelse. Ved ufullstendige serier,
   oppgi dekning og sammenlign bare like tilfeller.
3. Skjul metode og modellnavn. Bland rekkefølgen og lås vurderingen
   før avblinding. Oppgi antall forsøk, gyldige svar og utelatte saker.
   Vurder i prioritert rekkefølge etter tabellen.
4. Krev minst **10 prosentpoeng høyere andel brukbare beskrivelser uten
   redigering** enn reglene på samme grunnlag og ingen økt feilrate.
   Følg også stoppreglene i ADR-014. En riktig avståelse teller separat
   fra en brukbar beskrivelse. Tidligere dekning fra metadata og parser
   kan ikke brukes som måling av kvalitet. Ti saker gir begrenset evidens.

| Prioritet | Måling |
|---|---|
| 1 | Kontroller fakta og belegg mot riktig kilde. Tell feil virksomhet og udokumenterte påstander. |
| 2 | Tell korrekte og feilaktige avståelser ved tvil eller feil virksomhet. |
| 3 | Tell hvor mange av de samme sakene som får en beskrivelse som kan brukes uendret. Oppgi både antall og nevner. |
| 4 | Vurder det valgte utdragets relevans, nøytralitet og norske språk. Prøven måler valg av tekst. |
| 5 | Mål ventetid per kall, median og p95. Mål tid til synlig forslag og aktiv redigering separat i arbeidsflyten. |
| 6 | Del samlet kostnad, inkludert mislykkede forsøk, på antall anvendelige forslag. Ved null forslag oppgis ingen enhetspris. |

GPT-6.2 Sol er foreløpig hovedkandidat og GPT-6.3 Astra er
kvalitetsreferanse. Ingen vinner er forhåndsvalgt. Prioriter dokumentert
kvalitet og spart redaksjonstid foran lavere kostnad.

## Global-priser og rammer

Standardpris i USD per million teksttokener ved kort kontekst, kontrollert
29. desember 2026 mot [OpenAIs prisliste](https://developers.openai.com/api/docs/pricing/)
og [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini).
Prisene er uten regionalt tillegg.

| Modell | Inn | Bufret inn | Ut, inkludert resonnering |
|---|---:|---:|---:|
| GPT-5.4 mini | 0,75 | 0,075 | 4,50 |
| GPT-6 Luna | 0,10 | 0,01 | 0,50 |
| GPT-6.1 Terra | 1,00 | 0,05 | 5,00 |
| GPT-6.2 Sol | 2,00 | 0,10 | 10,00 |
| GPT-6.3 Astra | 8,00 | 0,40 | 40,00 |

Kontroller satsene før kjøring. Reserver for øvre tokenmengde til
ordinær pris før hvert kall. Stans ved ukjent pris eller saldo, eller
hvis neste reservasjon kan overskride rammen. Avstem mot rapportert
bruk, tell ukjent utfall fullt og unngå automatiske omforsøk.

| Ramme | Tak | Varsel ved 75 % |
|---|---:|---:|
| Isolert sammenligning, del av OpenAI-totalen | 2 USD | 1,50 USD |
| OpenAI samlet | 10 USD | 7,50 USD |
| Brave Search, separat regnskap | 25 USD | 18,75 USD |

Den isolerte sammenligningen har eget aggregert regnskap. Den ordinære
arbeideren har ingen ekstra isolert kvote. For femaktørjobben kan
arbeideren reservere inntil 2 USD per trinn i trinn 2 og 3. Et samlet
kall telles én gang i høyeste valgte trinn. Resten av totalrammen
gir ingen tillatelse til flere saker eller omforsøk.

Hold materiale og fasit utenfor GitHub, logger og sikkerhetskopier.
Fjern midlertidig prøvemateriale etter vurdering og senest innen 24 timer.
Behold bare godkjente aggregater og kostnad fra sammenligningen.

## Trinn 2 og 3 – betinget prøve i den ordinære arbeidsflyten

Etter bestått trinn 1 og teknisk kontroll klargjøres én ny jobb hos
Nord med fem komplette aktørgrupper og syntetiske kontakter. Bruk
bare de fem særskilt klarerte virksomhetskildene. Samle oppgavene i
høyst ett kall per aktør. Kontroller resultatene separat per oppgave.

- **Trinn 2.** Kontroller virksomhet, nettsted og sosiale profiler mot
  uavhengig dokumenterte alternativer. Skill arrangør fra arena, profil
  fra arrangement og offisielt nettsted fra billettside. Modellen kan
  avstå. Redaktøren avgjør CRM-identitet.
- **Trinn 3.** Kontroller hovedkategori og underkategori mot gyldige
  par og kildebelegg. Sammenlign med reglene. Nye beskrivelser fra
  fritekst og bilder til modellen er utenfor mandatet.

Mål riktige førstevalg, avståelser, forslag klare ved åpning, valg brukt
uendret, korrigeringer og tidsbruk. Verifiser faktisk innlogget import,
automatisk berikelse, godkjenning i utkast og gjenåpning. Prøvejobben
skal ikke fullføres eller publiseres. La jobb 69, 73 og øvrige eierjobber
stå urørt. Vent med eiertest til hele arbeidsflyten er dokumentert.

Beskrivelsesprøven kan ikke avgjøre valg av modell for virksomhetsidentitet,
lenker, kategorier eller bilder. Vurder én felles modell mot spesialisering
bare der flere modeller har løst samme deloppgave på sammenlignbart
grunnlag. Oppgi manglende bevis og behov for separat beslutning ved
utvidelse. [Egen vurdering før produksjon](../development/STAGING_AND_DEPLOYMENT.md#obligatorisk-beslutning-før-produksjonssetting)
er obligatorisk.
