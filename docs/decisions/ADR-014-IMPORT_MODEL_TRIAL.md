# ADR-014 – avgrenset modellprøve i Import 2.0

**Vedtatt 29. desember 2026, oppdatert etter PR #229.** MUSIKKONTORET AS
har bekreftet avtalene og godkjent **Global gjennom hele stagingperioden**
for det avgrensede grunnlaget nedenfor. Denne beslutningen erstatter
tidligere krav om europeisk behandling, Zero Data Retention (ZDR),
én bestemt modell og et delbudsjett på 0,50 USD. Ordinær videreutvikling
innenfor mandatet krever ingen ny avklaring av Global. Vurder nye datatyper
og vesentlige endringer av formålet separat før bruk.
[Driftsvilkårene](../operations/IMPORT_MODEL_TRIAL.md) må være oppfylt.

## Begrunnelse og valg

Søk etter virksomheter gir ujevne beskrivelser og sosiale profiler.
Mål nytten av å velge blant dokumenterte kilder på samme grunnlag som
reglene. Ikke bruk fritekstgenerering, verktøy, nettleser, historikk eller
automatisk profilvalg. I ordinær import får én aktør høyst ett kall totalt i sin analyse.
Ordinær arbeider henter en særskilt godkjent oppgave ved gjennomgang.
Dette er et tillegg til den fryste analysen og krever egen tillatelse
uavhengig av Brave. Sideoppdatering leser utfallet. Uventet svar, feil
kilde, ny revisjon eller utløpt tilgang gir ingen brukbare feltvalg.

Bruk standard Responses API på `api.openai.com`, strengt skjema og
`store=false`. Eget API-prosjekt og egen servernøkkel for Import 2.0,
med deling til modelltrening avslått. La eldre importnøkkel være urørt.
Eier aksepterer at europeisk behandling ikke er garantert og at
[leverandørens misbrukslogger](https://developers.openai.com/api/docs/guides/your-data/)
kan inneholde forespørsler og svar i opptil 30 dager, med dokumenterte
unntak for blant annet lovkrav og vern mot skade. `store=false` fjerner
ikke disse loggene. Bevar muligheten for senere europeisk behandling.

Tillat bare særskilt klarerte, selvstendig innhentede offentlige
virksomhetsfakta i egne tekster og kontrollerte alternativer med lokale
ID-er. Ingen personopplysninger, kontakter, kundedata, CRM-uttrekk,
interne opplysninger, søkeresultater, avledede Brave-signaler,
miniatyrer eller bilder. Dette gjelder også testgrunnlag og fasit.

## Prøver og stopp

1. Isolert blind tekstprøve med ti klarerte virksomheter. Flere kall
   per virksomhet tillates bare her for å sammenligne tilgjengelige
   modeller. Inntil 100 forsøk og **2 USD innen 10 USD** samlet for
   OpenAI. Brave Search beholder eget tak på 25 USD. Bruk modellspesifikke
   Global-priser uten regionalt tillegg. Sammenlign GPT-5.4 mini, GPT-6
   Luna, GPT-6.1 Terra, GPT-6.2 Sol (foreløpig hovedkandidat) og GPT-6.3
   Astra (kvalitetsreferanse). Kontroller også nyere egnede alternativer
   og dokumenter prosjektets reelle tilgang og kompatibilitet.
   Regler og modeller får samme tillatte belegg. Vurder uten kjennskap
   til metode etter [prøveplanen](../status/IMPORT_KI_PROEVE.md).
   Registrer riktige avståelser og feil separat.
   Stopp hvis forbedringen i brukbare beskrivelser uten redigering er under
   ti prosentpoeng eller feilraten øker.
2. Kun ved oppfylt kvalitetskrav, verifiserte driftsvilkår og godkjente
   kilder kan én ny jobb i Nord motta forslag for inntil fem virksomheter.
   Fem plasser avsettes i hvert av trinn 2 og 3. Kombiner oppgavene i
   samme kall per aktør. Identitet gjelder kildebevis for juridisk virksomhet og
   validerte lenker. Redaktøren avgjør CRM-identitet og velger eventuelle
   felt i utkastet. Ingen fullføring i delt staging eller publisering.
3. Eieren har godkjent egne faktatekster fra fem virksomheters offisielle
   nettsider for prøveformålet. Oppbevar grunnlag og fasit separat fra
   GitHub og fra hverandre. Hold sluttprøven utenfor kalibreringen.
   Hver oppgave trenger eget målegrunnlag før modellens nytte kan
   fastslås. En større prøve med 300 saker, bildevurdering og
   fritekstgenerering ligger utenfor mandatet.

Reservér øvre kostnad atomisk, tell ukjent utfall fullt og unngå
automatiske omforsøk. Varsle ved 75 prosent og steng ved oppbrukt
ramme. Slett midlertidig materiale etter vurdering og senest innen
24 timer. Bare godkjente summer og kostnad kan beholdes fra isolert
prøve. Stopp ved personvernbrudd, feil virksomhet, påstand uten dekning,
urettmessig bruk, dobbeltbelastning, tapt valg eller offentlig endring.

## Før produksjonssetting

Ingen produksjonsaktivering. Før produksjonssetting må eieren ta en
[egen samlet beslutning](../development/STAGING_AND_DEPLOYMENT.md#obligatorisk-beslutning-før-produksjonssetting)
om europeisk behandling, ZDR, personvern, modellvalg og endelige
driftskostnader. Staginggodkjenningen kan ikke overføres.

## Tilbakeføring

Slå av modellbehandling uavhengig av Brave. Bekreft at arbeideren har
stanset trafikken og gjør opp reservasjoner. Sperr sene svar. Behold
regnskapet. Ikke reverser migrering 0076 med innhold. Bruk forrige
kompatible kode, eller rett fremover. Slett arbeidsmateriale etter
fristen også ved tilbakeføring.
