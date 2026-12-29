# Forslag til avgrenset KI-prøve for Import 2.0

## Oppdatering 29. desember etter tredje brukertest

[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) fastsetter et snevrere,
betinget mandat enn kostnadsscenariet nedenfor. Se [driftsveiledning](../operations/IMPORT_MODEL_TRIAL.md).
Beregnet kapasitet for fremtidige trinn er ingen aktivering.

29. desember 2026 · Konseptet med 100 aktører har støtte fra eier.
Ingen aktivering, modelltrafikk eller budsjettbelastning er godkjent her.
[Prøven i staging](IMPORT_RUNDE_2_2026-12-29.md#aktiv-staging) gir grunnlag
for å prioritere tvetydig identitet, kildekvalitet og bildevalg.

## Hva modellen skal bidra med

Importarbeideren har ingen aktiv modelltransport. Første tekniske steg
etter godkjent ADR er en isolert serveradapter for
[GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
(`gpt-5.4-mini-2026-03-17`) via Responses med strukturert svar,
`store:false`, uten verktøy, nettlesing eller samtalehistorikk.
Før produksjonsnære data brukes må syntetiske tilfeller verifisere
filtrering, tidsavbrudd, kostnadsstopp og avvisning av ugyldig svar.

- **Identitet og treff.** Sammenlign offentlig navn, sted, tillatte
  registeropplysninger og kildebevis. Skill merkenavn, arrangør,
  hovedenhet og underenhet. Returner kandidat-ID, kilde-ID-er,
  motstrid og eventuelt «uavklart». Et avvik i bekreftet nummer
  sperrer forslag om sammenfall. Ingen kobling avgjøres av modellen.
- **Nettsted og sosiale profiler.** Ranger uavhengig innhentede
  kandidater etter avsender, sted og henvisning fra bekreftet nettsted.
  Skill profil fra arrangement, innlegg, billettformidler og katalog.
  Ingen konstruerte URL-er. Manglende uavhengig belegg gir tomt forslag.
- **Kategori og beskrivelse.** Tillat bare gyldige katalog-ID-er og
  forelder–barn-par. Start med valg av dokumentert utdrag. Prøv deretter
  kort nøytral tekst med bevis per påstand. Ingen antakelser eller
  interne tagger. Mennesket ser kilde og kan velge å avstå.
- **Bilder.** Sammenlign høyst tre godkjente, personfrie kildebilder
  per sak. Kombiner lokale mål på skarphet, størrelse og kvadratisk
  utsnitt med klassifisering av logo, kampanje, plakat og miljøbilde.
  Vurder årstall og om tekst kuttes. Avstå ved uklar identitet.
  Bruksrett må være avklart før oversending. Eksisterende godkjente
  bilder beskyttes. Modellen får aldri godkjenne rettigheter eller lagre.

## Prøveoppsett og kostnad

Bruk et kontrollert, separat utvalg av 300 offentlige virksomheter,
inkludert de første 100. Fordel utvalget mellom entydige, tvetydige og
svakt dokumenterte tilfeller. Ta med like navn, ulike juridiske navn
og manglende nettsted. Etabler fasit før kjøring. Sammenlign dagens
regler og modell på identisk tillatt grunnlag med tilfeldig rekkefølge
og skjult metode. Hold 150 nye saker utenfor til eventuell sluttprøve.

| Trinn | Maks kall | Inndata per kall | Utdata per kall | USD inkl. region |
|---|---:|---:|---:|---:|
| 1. Velg kildeutdrag | 100 | 3 000 | 400 | 0,4455 |
| 2. Identitet, nettsted og sosiale profiler | 300 | 6 000 | 700 | 2,5245 |
| 3. Kategori og dokumentert tekst | 300 | 5 000 | 900 | 2,5740 |
| 4. Bildekvalitet og rangering | 200 | 6 000 | 400 | 1,3860 |
| 5. Valgfri blind sluttprøve | 150 | 8 000 | 800 | 1,5840 |
| Samlet | 1 050 | | | 8,5140 |

[Modellens standardpris](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
er 0,75 USD inn og 4,50 USD ut per million tokener. Regnestykket
inkluderer 10 % regionalt tillegg, alle instrukser, bilde- og
resonneringstokener innen grensene. Kontroller gjeldende priser,
bildeberegning og eventuelle avgifter før start. Ingen betalte
verktøy. Brave har eget regnskap og inngår ikke her.

Foreslått samlet tak **10 USD**, inkludert første prøve med eget
tak 0,50 USD. 1,486 USD står som ubrukt margin. Reserver verste
mulige kostnad atomisk før hvert kall, avvis ukjent pris eller størrelse,
avstem mot faktisk bruk og tell ukjent utfall fullt. Varsle ved 7,50 USD.
Ingen automatiske omforsøk eller automatisk utvidelse. Stopp ved grensen
eller hvis neste kall kan overskride den. Egen nøkkel på server i separat
prosjekt, tilgang bare for eier i prøve, av-bryter og ingen nettverkstilgang
fra modellen. Ved feil beholdes dagens arbeidsflyt.

## Databehandling og beslutninger før aktivering

1. **Kilder.** Godkjenn en positivliste med selvstendige, lovlig
   innhentede virksomhetsopplysninger og avklar bruksrett per kilde.
   [Braves vilkår](https://api-dashboard.search.brave.com/terms-of-service)
   og dagens prøve gir ikke prosjektet avklart grunnlag for å sende
   søkesvar videre til modellprøven. Utelat også treffadresser, bilder,
   utdrag og avledede signaler fra Brave fra både test og fasit.
   Direkte vurdering av slike søkesvar krever skriftlig avtaleavklaring.
   Bruk separat innsamlede kilder. Ingen eierjobber, CRM-uttrekk,
   kontaktfelt, personnavn, enkeltpersonopplysninger, private tjenester,
   skjermbilder eller bildefiler med personer eller metadata.
2. **Avtale og drift.** Godkjenn formål, databehandleravtale,
   underleverandører, oppbevaring, sletting og region. Anbefalt er
   [europeisk prosjekt med regional behandling](https://developers.openai.com/api/docs/guides/data-residency)
   via eu.api.openai.com. Bekreft tilgjengelighet, modellstøtte og
   vilkår for Zero Data Retention før start. Hold deling til trening av.
   [Datakontrollene](https://developers.openai.com/api/docs/guides/your-data)
   beskriver normalt opptil 30 dagers misbrukslogging og særregler for
   bilder selv med strenge innstillinger. store:false er ikke alene
   en slettegaranti. Utsett bilder dersom vilkårene ikke kan godtas.
3. **Kontroller.** Godkjenn filtrering før utsending og menneskelig
   vurdering av alle svar. Behandle kildetekst som ubetrodde data.
   Serveren avviser fremmede ID-er, instrukser, ugyldige katalogvalg
   og påstander uten bevis. Vis forslag i isolert prøve. Slett midlertidig
   innhold etter vurdering, senest innen 24 timer. Behold kun aggregerte
   tall og kostnad uten kildeinnhold. Ingen automatisk skriving til CRM.
4. **Ramme og videreføring.** Godkjenn modell, beløp og første trinn
   separat fra videre kjøring. Stopp straks ved feil virksomhet knyttet
   til et forslag, udokumentert påstand eller personvernbrudd. Krev
   minst 10 prosentpoeng høyere andel anvendelige beskrivelser uten
   redigering og ingen økt feilrate før videreføring. Vurder deretter
   hvert felt separat etter korrekt førstevalg, riktige avståelser,
   redaksjonell aksept, bilder blant de tre beste, aktiv tid, ventetid
   (median og p95) og kostnad per anvendelig forslag. Oppgi antall
   vurderte og utelatte saker. Ingen utrulling basert på treffvolum alene.
