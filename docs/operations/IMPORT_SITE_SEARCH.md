# Register, nettsteder og bildevalg i Import

Bestilling 28. desember 2026 §6, referanse 01 og 02 og
[eierbeslutningen i ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md).
Se [kontroll med reelle oppslag i staging](../status/IMPORT_BRUKERTEST_2026-12-28.md#innlogget-kontroll-i-staging).
De tidligere målingene nederst gjelder den forrige versjonen.

## Bekreftet nettsted og nye forslag i runde 2

[ADR-013 av 29. desember](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
gjelder ved målrettet eller utvidet berikelse. Ved CRM-treff velger
redaktøren først identitet. Ved konkurrerende nettadresser må valget
avklares i nettsidefeltet. Et nytt treff etter analysen utløser samme
kontroll. «Bekreft nettside og hent forslag» viser hvilken adresse som
skal brukes. Kontroller nettstedet fra en uavhengig kilde før du bekrefter.
En ny virksomhet uten CRM-treff kan få samme valg.

Forhåndsgodkjenning av et navn ved utvidet søk gir ingen fullmakt til å
følge en adresse fra filen. Gruppeoppslag for selve nettstedet krever
valgt identitet med uendret offentlig CRM-adresse. Lik adresse i filen
og på en upublisert profil gir ingen slik tillatelse. Ved ny åpning av
jobben må du velge «Fortsett godkjente gruppeoppslag». Heller ikke en
annen oppretter kan bruke den valgte gjennomgårens søketilgang. Fra HTTPS-roten kan
systemet følge kjente stier til informasjon, kontakt og musikk på samme
vert. Det sender ingen personopplysninger fra andre felt, private
notater, spørringsparametere eller vilkårlige stier til nettstedet.
Analyse og etterfølgende oppslag deler grensen på to sider ved målrettet
og fire ved utvidet søk. Manuelt oppslag har fem sekunders tidsbudsjett
per side. Sene svar forkastes. Venting på nettverk og navneoppslag kan
gi lengre opplevd ventetid.

Forslag viser kildelenken. «Bruk forslag» velger ett enkelt felt i
gjennomgangen. «Avvis» skjuler et forslag i det åpne kortet og kan
angres. Musikklenker er kun til kontroll. Ingen side publiseres av et
oppslag. Beskrivelse og profillenker kommer fra avgrenset uthenting av
metadata og lenker. Ingen OpenAI-modell er aktivert eller testet her.
Eventuell nytte må prøves mot de samme kontrollerte kildene og dagens
feltforslag før et separat forslag om modellbruk og pris kan vurderes.

### Drift og etterprøving

Migrering 0072 oppretter den tomme tabellen `crm_importofficiallookup`
uten å skrive om eldre analyser. POST til `review/{ordinal}/official-site/`
under jobbens API krever `revision`, `expected_revision`, identisk
`website` og `confirmed=true`. Samme stagingeier må være bestiller og
gjennomgå jobben. Kontroller tilgang, aktiv revisjon, valgt profil og
nettside på nytt før hvert oppslag og etter svar. Hver side reserveres i
en kort transaksjon før henting, med samme samtidighetsgrense som
arbeideren. Tapt svar bruker også en plass. Gjenåpning og parallelle
faner skal aldri bestille samme side på nytt.

Tabellen beholder status, tidsgrense, nøkkel for side og identitet,
kildelenke og avgrensede feltforslag fra den bekreftede siden. Den
inneholder verken rå HTML eller treffliste fra Brave. Aktiv reservasjon
sperrer sletting. Ordinær retensjon fjerner radene før analysen.
Ved feil, stans oppslag med `IMPORT_V2_SITE_SEARCH_ENABLED`, bevar
reservasjoner og behold skjemaet. Stans eldre retensjonskode som mangler
støtte for tabellen. Kontroller migreringsplan, sikkerhetskopi, tom
tabell ved etablering og at tidligere kvotebruk overlever gjenoppretting.

Prøvene i `crm.test_import_enrichment_round2` bruker lokale testsvar.
De dekker blant annet deltakere i alle filveier, eldre oppgaver, blandet
fane, sent svar, endret CRM-treff, samtidige faner og skillet mellom
forhåndsgodkjent navn og bekreftet nettsted. Ekte relevans og tid til et
brukbart forslag må måles separat på staging.

### Bilder ved gjenåpning

Midlertidige bildeforslag utløper 30 minutter etter henting. Et åpent
kort følger samme frist som serveren. Et valgt, lagret bilde og
godkjent bearbeiding har egen levetid. «Hent nye bildeforslag» krever
et aktivt valg når tidligere forslag har utløpt. To eller ett gjenstående
forsøk vises i kortet. Ved null gjenstår opplasting eller direkte
bildelenke der tilgangen tillater det. Statuslesing koster ingen nye
søk. Bildeprøvene i `crm.test_import_v2_image_preparation` og
`ImportPrivateImagePanel.test.tsx` kontrollerer utløp etter 31 minutter,
gjenåpning neste dag, forsinkede svar og gjenværende forsøk.

## Identitet og matching

Se [CRM-treff](../features/IMPORT_MATCHING.md) om navnevarianter,
oppdaterte forslag, manuelle valg og kontroll av eldre utkast.

Med gyldig organisasjonsnummer følger arbeideren nummerplanen som før.
En registerlenke fra et arrangementssted etablerer ingen aktøridentitet.
Ved manglende nummer kan eieren velge «Søk på navn i BRREG» ved
målrettet eller utvidet berikelse. Ugyldig nummer må rettes.
Ved treff i CRM kreves ett uendret offentlig treff med samme navn og
uten nummer. Et kjent nettsted alene sperrer ikke navnesøket.

Import gjenbruker Editor-oppslaget i
[Enhetsregisterets API](https://data.brreg.no/enhetsregisteret/api/dokumentasjon/no/).
Det brukes høyst ett kall for hovedenheter og ett for underenheter,
hver med navn og høyst fem treff. Ingen omdirigeringer eller nytt
forsøk ved tapt svar. Bare aktive treff vises. Se også
[Brønnøysundregistrenes beskrivelse av åpne data](https://www.brreg.no/bruke-data-fra-bronnoysundregistrene/apne-data/beskrivelse-av-tjenesten-data-fra-enhetsregisteret/).
Navnetreffene finnes kun i svaret og i det åpne kortet i høyst to
minutter. Et nummeroppslag med slettedato eller nedleggelsesdato gir
beskjed og ingen feltvalg.

Sammenlign navn, nummer, kommune og enhetstype i kortet. «Bruk BRREG-data»
viser hvert endret felt med gammel og ny verdi. Velg feltene enkeltvis.
Et valgt navnetreff gir en vanlig feltendring i utkastet. Ved nummeroppslag
beholdes også kildehenvisningen og eventuell bransjestøtte. Valg av
nummer endrer verken festivalnavn, CRM-kobling eller godkjenning. Eksisterende
kontroll av revisjon, CRM-felt og sluttplan gjelder.

## Kjerneopplysninger

Et tomt nettsidefelt kan foreslå HTTPS-adressen fra et nummeroppslag.
Velg adressen først etter kontroll av virksomhet, vertsnavn og sti.
En adresse uten protokoll kan foreslås med HTTPS. Det bekrefter ingen
identitet. Spørringsparametere og fragment fjernes. Stien i forslaget
utvider ikke arbeiderens tillatte henting av nettstedet.

Kun eieren som både startet analysen og gjennomgår den, kan bekrefte et
offentlig virksomhetsnavn og trykke «Finn mulig nettside». Kontroller at
navnet er offentlig og gjelder virksomheten. Avstå ved personnavn eller
interne opplysninger. Serveren henter navnet fra aktøren i kilden og
krever identisk bekreftelse. Jobbnavn, stedsopplysninger og andre felt
brukes ikke i spørringen. Valget er utilgjengelig ved ingen berikelse,
personer, kildekonflikt eller kjent bekreftet nettsted. Begge navnesøk
krever aktørarket i KN_IMPORT/1 eller en eksplisitt aktør- eller blandet
fane med en virksomhetskolonne som «Aktørnavn». «Navn» alene er tvetydig.
Navnekontrollen kan gjenbrukes mellom seksjonene for samme kontor,
jobb, analyse, kandidat og virksomhetsnavn. Manuelle oppslag krever eget
knappetrykk. Ved utvidet analyse kan eieren godkjenne et utvalg på
forhånd. Hvert oppslag kontrolleres på nytt på serveren.

[Brave Web Search](https://api-dashboard.search.brave.com/api-reference/web/search/get)
gir inntil fem treff. Editor viser domener og om navnet står i
sidetittelen. Ved utvidet søk etter sosiale profiler kan også en
kontrollert profilsti vises som tekst. Treffene forsvinner ved lukking
eller etter to minutter. Nettstedet
må kontrolleres separat og fylles inn manuelt. Ingen automatisk
nettlesing, kildegodkjenning, profilskriving eller publisering.
Etter [Braves standardvilkår](https://api-dashboard.search.brave.com/terms-of-service)
og [informasjonen om lagringsrettigheter](https://brave.com/search/api/)
kreves egen dekning for å lagre søkeresultater. Slik rett er ikke
dokumentert for prøven. Norske registerforslag og egne kilder kan
derfor brukes direkte, mens nettsted fra nettsøk må verifiseres fra
en uavhengig kilde og skrives inn derfra.

## Drift

Standard er av. Aktivering av manuelle oppslag krever
`IMPORT_V2_SITE_SEARCH_ENABLED` i API, staging som `PUBLIC_SITE_ORIGIN`,
`IMPORT_V2_ENRICHMENT_ENABLED`, `IMPORT_V2_ENRICHMENT_FETCH_ENABLED`,
aktive tilgangskontroller og samme eier som bildesøk. Brave krever
dessuten gyldig API-nøkkel. Slå av med
flagget og behold skjema og kvote. Kontroller gjeldende bruk i
crm_importsitesearch før drift og ved gjenoppretting. Ved usikker
kvotestatus må flagget forbli av. Den opprinnelige Brave-prøven gir høyst
20 nettsøk totalt. Se [felles prøvebudsjett for Brave](BRAVE_BUDGET.md)
om utvidet stagingprøve med tre ulike nettformål, felles tak for
bilder og nett på 25 USD, og sikker stans.

0069 oppretter én tom tabell. Ingen tilbakefylling. En kort transaksjon
reserverer før utsending og deler kapasitet med arbeider og manuelle
bildekall. Avbrudd tar en plass. Behold tidspunkt, status, plassnummer
og kontrollsummer for å hindre gjenbruk innen analysen. Ingen treff,
klartekst eller fremmednøkkel til importjobb. Ved tilbakeføring av
applikasjonen beholdes tabellen. Reversering av migrering er bare
utprøvd med tom tabell i isolert testmiljø.

Samme navn og samme organisasjonsnummer deler kvote per analyse.
Ved CRM-treff må det være nøyaktig ett uendret, offentlig treff med samme
navn og uten nettside. Andre navn på samme profil gir ingen ekstra oppslag.
Endringer i identitet eller nettsted, utelatelse og ferdig godkjenning
stopper søket. Bekreftelsen gjelder vist revisjon av kandidaten.
Påviselig sammenfall med personnavn, kontaktfelt, interne verdier og
jobbnavn kontrolleres før reservasjon. Det er fortsatt eieren som må
bekrefte at virksomhetsnavnet er offentlig.

### Egen reservasjon for BRREG-navn

Migrering 0071 etter 0070 legger til en tom tabell
`crm_importregistrysearch`. Ingen eksisterende rader skrives om.
Ta verifisert sikkerhetskopi, stans API og arbeider og kontroller
migreringsplanen. Migrer før ny kode, også når oppslag er av.
Kontroller tom tabell ved første aktivering, deretter normal lesing,
kø og retensjon. Avklar avvik før åpning.

POST til `review/{ordinal}/registry-search/` eller `site-search/` under
jobbens API krever `revision`, `expected_revision` og identisk
`public_name`. Begge bruker gjeldende tilgang og originalfil. Reservasjonen
for registeret bindes til analyse, kandidat og HMAC av normalisert navn.
Unike nøkler på kandidat og navn per analyse hindrer dobbeltkall.
En nummerplan med BRREG-operasjon får aldri et ekstra navnesøk.
Begge tjenester deler grensen på to samtidige eksterne operasjoner
og én per leverandør med arbeideren og bildefornying. Ved opptatt
kapasitet kan eieren prøve på nytt. Ved tapt svar brukes reservasjonen.
Kontroller før begge registerkall og før retur avviser tilbakekalt
tilgang eller endret gjennomgang. Ingen transaksjon holdes under transport.

Registerreservasjonen har status og tidsgrense, ingen treff eller
navn i klartekst. Aktiv reservasjon sperrer sletting. Ordinær retensjon
fjerner raden før analysen. Stans manuelle oppslag ved driftsfeil.
Behold 0071 og historikken ved kodefeil. En eldre retensjonsjobb
kjenner ikke den beskyttede fremmednøkkelen. Hold den stanset til
kompatibel kode er på plass. Etter bruk skal ingen reservasjoner
nullstilles ved tilbakeføring eller gjenoppretting. Migrering 0071
er prøvd ned og opp på tom tabell i isolert PostgreSQL 16.

## Berikelse og offisielle sider

Bestillingens 3B og 3C gjelder analyse og eksisterende kildekolonne i
gjennomgangen. I tråd med v6 revisjon 4 ligger forslag ved siden av
kandidaten og må velges. Nettsted, beskrivelse, entydige profillenker og
tydelig bransjestøtte er forslag. Lenker til Spotify og SoundCloud vises
til kontroll fordi det ikke finnes eget musikkfelt. Delingsknapper og
konkurrerende adresser for samme plattform skal ikke velges automatisk.
Ingen ny plattform eller publiseringsregel er innført. En valgt endring av
offentlig aktør vises i eksisterende sluttkontroll. Sosiale lenker er
fortsatt ikke nye kolonner i KN_IMPORT/1.

Målrettet kontroll avsluttes ikke lenger på grunnlag av kategori,
beskrivelse og en oppgitt URL alene. Ved sikkert nettsted, organisasjonsnummer
og utfylt kjerneinformasjon avsluttes den uten nytt oppslag. Manglende
identitetsgrunnlag gir fremdeles ingen automatisk henting. Registrerte
telefoner og personlige e-poster samles ikke inn fra fritekst.
Inntil to registersøk og to eller fire offisielle sider gjelder fortsatt.
Offisiell HTML leses med den samme øvre grensen på 1 000 000 byte som
ved bildesøk og en frist på fem sekunder. Det er tillatt med én HTTPS-
omdirigering på samme sted mellom vertsnavn med og uten www, eventuelt
med avsluttende skråstrek. Adressekontrollen kjøres på nytt.

Bildesteget avventer registertrinnene. Ved identisk normalisert navn,
organisasjonsnummer og ingen kildekonflikt kan det bruke nettstedet fra
registersvaret i samme analyse. Referansen kontrolleres ved behandling
av bildet. Uten profilberikelse kan bildeflyten fremdeles gå direkte
til sitt eget søk. Det gjør aldri en innlimt adresse til en bekreftet kilde.

## Bildevalg og målinger 28. desember

«Vis flere bilder» viser innhentede alternativer. Velg logo eller foto
og se det større før bearbeiding. For foto kan du endre fokus og zoom.
«Endre bildesøk» bruker først kvote når nytt søk sendes. Ved utløp kan
du fornye innen gjenværende ramme, laste opp eller oppgi en direkte
bildelenke. Ved tapt svar leses status uten nytt søk. Rettighetsbekreftelse
og eventuell kreditering gjelder som før. Gjenåpning viser lagret valg.
Se [bildekilder, grenser og separat fallback](IMAGE_DISCOVERY.md).

Lokal Chromium ved 1440 × 900 viste Import og Rediger person ved siden
av hverandre med syntetiske data. Rediger person har ingen bildevelger.
Det finnes derfor ingen sammenlignbar tid for personbilder. Ingen
personsøk ble gjort. Tabellen sammenligner i stedet samme Import-panel
før og etter. Fem forsøk per versjon med samme tre lokale prøvemotiver.
Playwright målte fra handling til lesbart bilde eller synlig bekreftelse.
Svar og bildefiler var simulert lokalt. Ingen tid hos eksterne tjenester,
ingen nye søk ved utvidelse eller gjenåpning.

| Handling | Før på f20d90d, median / maks i ms | Lokal endring, median / maks i ms |
| --- | ---: | ---: |
| Åpne til første lesbare bilde | 60 / 65 | 58 / 64 |
| Vis flere til tredje bilde | 67 / 68 | 67 / 70 |
| Velg tredje foto og juster zoom, nå også ett klikk for forstørring | 75 / 96 | 115 / 154 |
| Bearbeid til forhåndsvisning | 58 / 59 | 60 / 72 |
| Kryss av rettigheter og godkjenn til bekreftet lagring | 93 / 93 | 94 / 112 |
| Lukk og åpne til lagret forhåndsvisning | 85 / 87 | 88 / 92 |

Separat fem kjøringer av
`CompletionTests.test_prepared_private_image_resumes_without_reprocessing`
med Django, PostgreSQL 16, midlertidig fillager og lokal sikkerhetsbro.
Median / maksimum i ms for vellykkede tjenestekall var 58 / 73 for
bearbeiding av opplasting, 28 / 36 for bildegodkjenning, 118 / 132
for fullføring og 77 / 104 for vellykket bildelevering. Prøven
fremprovoserte en leveringsfeil og kontrollerte gjenopptakelse og
gjentatt kvittering uten ny behandling. Køtid, mislykket forsøk og
ekstern forankring inngår ikke i leveringstiden.

I [tidligere stagingprøve](../status/EDITOR_STAGING_2026-12-28.md)
tok første lesbare forslag 1,74–7,23 sekunder i seks Editor-oppslag
etter forrige endring. To egne logoer og et konsertfoto var relevante.
Treff uten kjent nettsted var usikre. Én import av eget motiv tok
363 ms for bearbeiding, 230 ms for godkjenning og 440 ms for fullføring.
Bildet var levert 31,86 sekunder etter kvitteringen, med to 503-svar
ved lesing underveis. Ingen meningsfull median fra den ene leveringen.
[Fem tidligere arrangørprøver A–E](IMAGE_DISCOVERY.md#sammenligning-med-fem-offentlige-arrangørnettsteder-26-desember-2026)
viser hvilke motiver som var brukbare per nettsted.
[Ny stagingprøve med to virksomheter](../status/IMPORT_BRUKERTEST_2026-12-28.md#ekte-eksterne-tjenester)
viser ventetid, motiver, usikker tilknytning og gjenværende kvote.
Den tidligere godkjente prøvefilen ble kontrollert på nytt i staging.
Ny lagring og levering med egen testgrafikk ble prøvd isolert.
Ved ny lagringsprøve må man bruke et motiv med avklarte rettigheter.
