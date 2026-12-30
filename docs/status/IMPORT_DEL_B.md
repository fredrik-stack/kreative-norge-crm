# Import 2.0 del B – fra navn til dokumentert felt

**Mandat 30. desember 2026.** Prosjekteier ber om bedre automatisk
kildeinnhenting, med kvalitet, riktig virksomhet og redaksjonell tid som
mål. Bare staging. Ingen produksjon, skriving i etablerte profiler,
fullføring av eierjobber, endring av PUBLIC eller fordeling mellom kontorer.
Se [ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
og [ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md). Global står ved lag.
Nye søkeverktøy, nye kallplasser og nye feltformål krever egen beslutning.

## Førmåling og avvik

Main etter #231 er `43eb1ee`. Staging har `bba1a9e` og skjema 0077.
Forskjellen er dokumentasjon. Den innloggede gjennomgangen i skrivebordsappen
viste treff og klikkbar kilde på fem kort. På fire kort var hovedkategori
tom og underkategorien skjult. På det siste var begge synlige. Køen teller
alle uavklarte avhengigheter mens aktivt kort trekker fra blant annet
entydige stedsforslag. Direkte Chrome viste innlogget kontor før Del B.
Ved ny økt svarte ikke nettlesertjenesten. En ny serverkontroll bekreftet
uendret utkast, fem aktive forslag og uendrede tellere. Ingen gjenkjøring.

Den gamle prøven brukte en forhåndsklarert adresse, tekst og alternativer.
Instruksen krevde også juridisk belegg for lenkevalget. Uten søkeverktøy
kunne modellen aldri oppdage en ukjent kilde. Fire avståelser sier derfor
lite om kvaliteten på nettsøk. Et uavklart driftsselskap og en uavklart
merkevare må vurderes separat.

## Avgrenset feilretting under eksisterende mandat

Den syntetiske førprøven med kontrollert HTML ga både en arrangementsside,
en privat LinkedIn-lenke og en sponsor i et sidefelt som virksomhetsprofiler.
Også det simulerte sosiale søket slapp gjennom arrangementssiden.
Kontroller plattformens profilformat og lenkens sammenheng ved ny innhenting.
Behold tidligere valg, manuell registrering, kildegrenser og kontortilgang.
En gyldig adresseform dokumenterer ikke eierskap. Redaktøren må fortsatt
kontrollere at virksomheten faktisk eier profilen.

Tilbakeføring er forrige kompatible kode. Ingen datamigrering for denne
rettelsen. Ikke gjenta betalte søk ved tilbakeføring.

Før rettelsen feilet tre nye tester med simulerte profiler. Etter rettelsen
bestod de samme tre og en ny kontroll av avsnitt og kontaktsti i en
sponsorseksjon. Uavhengig gjennomgang avdekket at et skjult ikon i en
synlig lenke også skjulte lenken, og at en partneroverskrift uten klassenavn
kunne slippe gjennom en uvedkommende profil. To nye regresjonstester
gjenskapte avvikene og bestod etter retting. Ny gjennomgang avdekket også
at en underoverskrift eller indre seksjon kunne avslutte en ytre
sponsorliste for tidlig. Begge er gjenskapt og dekket av samme regresjonstest.
Lokal PostgreSQL 16 med
syntetiske data ga 96 beståtte
tester i `test_import_source_profiles`, `test_import_enrichment_round2`,
`test_import_model_trial`, `test_import_site_search`,
`test_import_search_selection`, `test_import_v2_enrichment`,
`test_brave_trial` og `test_import_link_review` i crm.
De åtte kontrollene av prøveprotokollens måltall og format bestod separat.
Dette dokumenterer verken automatisk research eller tidsbesparelse.

## Foreløpig kildevalg før ny prøve

| Felt | Startpunkt og grenser |
|---|---|
| CRM-identitet | Lokal matching innen tilgang. Redaktøren avgjør tvil. |
| Juridisk enhet | BRREG. Krev dokumentert kobling mellom merke og enhet. |
| Nettsted | Uavhengig offisiell adresse. Bevar relevant underside ved presentasjon. |
| Sosiale profiler | Se først på virksomhetens side. Nettadresseformat og fravær av partnermerking er bare filtre. |
| Generell kontakt og sted | Bruk kilder med kjent betydning. Ikke overfør en privat mobil eller anta at arenaen er et kontor. |
| Tekst og kategorier | Tidligere modellprøve valgte blant gitte alternativer. Ingen påvist effekt av nettsøk eller ny tekst. |
| Foto og logo | Hold midlertidig visning adskilt fra opptak og rettigheter. Ingen modellvurdering av bilder. |

[Braves standardvilkår punkt 3.2](https://api-dashboard.search.brave.com/terms-of-service)
avgrenser lagring og avledet bruk og forbyr bruk av treff i KI-evaluering.
Search er bekreftet av eier uten ekstra lagringsrett. Planlegg separat
redaksjonell kontroll uten deling av data, rangering, feil eller fravær med
KI-prøven. Et nytt oppslag på samme spor skaper ikke en uavhengig kilde.
Ingen direkte vinner kan kåres på grunnlag av de tidligere prøvene.

[OpenAIs nettsøk](https://developers.openai.com/api/docs/guides/tools-web-search)
krever synlige klikkbare sitater ved gjengivelse. En liste over besøkte
adresser er ikke belegg for et felt. Global og `store=false` fjerner ikke
[reglene om misbrukslogger](https://developers.openai.com/api/docs/guides/your-data).
Se også [Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol),
[verktøypriser](https://developers.openai.com/api/docs/pricing) og
[Brave Search](https://api-dashboard.search.brave.com/app/plans?tab=normal).
Kontrollert 30. desember 2026. Se egen beslutning før utvidelse.

## Ny kontroll i Chrome og gjennomføring etter eierbeslutning

Den direkte fanetjenesten svarte ikke ved ny kontroll. Chrome på Mac var
tilgjengelig gjennom appens tilgjengelighetsgrensesnitt. Hos Nord åpnet
operatøren fem eksisterende grupper og leste feltene uten valg, lagring eller
nye søk. Alle hadde beskrivelse og forslag til hovedkategori med klikkbar
kilde. Ett av fem viste også underkategori. En foreslått hovedkategori var
ikke nødvendigvis valgt i feltet. Ett kort viste ett valg mot køens 13.
Sjekksum over historikk, utkast og tilbud samt forbruk var uendret.

Køen talte også avhengigheter som gruppehandlingen løser og entydige steder.
Regn ut gjenstående valg før filter og paginering. En syntetisk prøve med
2 og 52 grupper ga samme antall databasespørringer. Dette måler ikke ventetid
i staging. Et annet funn var ventende godkjenning under rask mellomlagring.
Kontroller at kilder og valg fortsatt stemmer før klikket får virkning.
Ved endring må redaktøren se det oppdaterte grunnlaget.

Den lokale kryssprøven hadde nettsted i fire av fire syntetiske grunnlag.
Krav om både juridisk avklaring og sterkt belegg ga ett valgt nettsted.
Vurdering av nettsted separat ga to. Server og kort viste alle valgte
verdier. Begge avstod ved de to svake grunnlagene. En separat simulering
med fem forsinkede operasjoner à tre sekunder ga første bildestart etter
15,15 sekunder mot 0,15 uten forsinkelse. Det kan forklare en opplevd
ventetid. Årsaken til et bestemt redaksjonelt tilfelle er ikke bevist.

### Forhåndsbestemt måling

Åtte kalibreringssaker og 32 adskilte saker, fire grupper med lik fordeling.
Fire med og fire uten offentlig sted per gruppe i den låste delen. Separate
fem hos Nord venter på avtalt start. Offisielle sider ga en privat fasit.
31 av 32 har et kjent nettsted. Én har en kommunal kilde og uavklart egen
adresse. Kontrollgrunnlaget dekker 69 sosiale lenker, 20 registeridentiteter,
32 hovedkategorier og 29 underkategorier. Ikke alle særtilfellene i ønsket
utvalg er dokumentert, blant annet utgått konto og dominerende sponsor.

Mål 90 prosent nettstedsdekning, 95 prosent presisjon og 75 prosent dekning
av verifiserte sosiale profiler, 85 prosent kategoritreff, alle gyldige par
og 10 prosentpoeng bedre tekst uten flere feil. Neste redigerbare kort har
mål under ett sekund i median og to ved p95. Regn aldri et fravær i
kontrollmaterialet som bevis på at et felt ikke finnes. Hold uavklart,
feil, manglende og teknisk avvist adskilt. Lik adresse er ikke i seg selv
belegg for eierskap eller faktapåstander. Skill modellens kandidater fra
anbefalte felt, visning, godkjenning og faktisk bruk uten retting.

### Lokale kilder og register

Ved separat tilgangsstyrt navnekontroll i CRM kom ingen treff på de åtte,
ett sannsynlig treff og 31 uten treff på de 32. Dette er en etterkontroll
med bare navn. Ingen treff gikk til en leverandør. Av 20 kjente nummer
ga alle 20 aktiv enhet hos BRREG. Ett avvik mellom merke og navn ble
kontrollert via identisk nummer på egen side. Tolv uten nummer er ikke
vurdert. Dette måler bekreftelse, ikke oppdagelse fra navn.

På 32 uavhengig oppgitte nettsider ble 53 sider forsøkt lest. 31 svarte,
én teknisk feil. Median 706 ms per virksomhet. Leseren fant 13 generelle
e-postadresser, ett merket sentralbord og 20 mulige tekstutdrag. Den fant
lenker for Facebook og Instagram hos 22 hver, YouTube hos åtte, TikTok hos
fire og LinkedIn hos én. Dette er mulige verdier før avsenderkontroll.

### Separat driftsrapport for Brave

Prøven brukte ikke KI-resultater. Den målte oppdagelse fra navn, uten
forhåndsutfylte sosiale kontoer. Fem av åtte kalibreringer gjennomførte
35 kall. Tre grunnlag stoppet lokalt før første kall. Alle 32 øvrige
gjennomførte 213 kall med median 991 ms per kall, maksimum 3 275 ms.
30 av 32 ordinære virksomhetssøk og ett alternativ ga minst ett treff
etter filter. For målrettede oppslag var tallene Facebook 18 av 19,
Instagram 28 av 31, YouTube 21 av 32, LinkedIn 6 av 32 og TikTok 8 av 32.
Allerede funnet kanal kunne hoppe over eget oppslag. 32 logosøk ga
bildekandidater. Ett separat fotosøk ga ingen ytterligere kvalifiserte
kandidater. Driftsmålene viser ikke logoens riktighet, brukstillatelse
eller kvalitet blant de første tre. Ingen treff til KI, varig lagring
eller direkte rangering mot modellene.

248 nye reservasjoner à 0,005 USD gir 1,24 USD, med historikk 1,295 av
25 USD. 4 741 plasser igjen. Betaling for større rettigheter anbefales
ikke før omfang og praktisk gevinst kan vurderes. Visuell KI-prøve og
OpenAI-bildesøk venter på separat rettighetsavklaring.

### Kalibrering før låsing

OpenAI Global, åtte virksomheter, fire varianter på samme oppgave i
vekslende rekkefølge. Én betalt forespørsel per variant. KN-R1 på
5bffe3a, deretter 5b6e8f2 med antall tillatte handlinger også i
instruksen etter de to første forsøkene. Ingen omkjøring. Ingen skjult
fasit i prosessen. Tallene nedenfor gjelder felt som passerte leseren,
før faktavurdering. De må ikke brukes som mål på hva modellen så.

| Modell og tak | Svar med lesbare felt | Søk | Åpning | Finn | Snitt / median / maks sekunder | Konservativ USD |
|---|---|---|---|---|---|---|
| Sol 1 | 0 av 8 | 8 | 0 | 0 | 7,47 / 7,29 / 10,27 | 0,328368 |
| Sol 8 | 8 av 8 | 27 | 7 | 1 | 13,62 / 13,79 / 18,01 | 0,822902 |
| Astra 1 | 0 av 8 | 8 fakturert | uavklart i én | uavklart i én | 8,08 / 8,35 / 8,53 for 7 | 1,015160 |
| Astra 8 | 8 av 8 | 16 | 8 | 2 | 13,54 / 13,63 / 19,66 | 1,520672 |

Første Astra-forsøk med én handling hadde flere hendelser enn grensen.
Forsøket stanset. Forbruksoversikten kl. 01.56 UTC viste to forespørsler
og fem fakturerte søk hvorav fire tilhørte Sol. Astra hadde 9 095 inn og
398 ut. Ett søk og ordinær pris ga 0,098680 USD. Regnskapet beholdt
opprinnelig reservasjon i historikken og sperret gjentakelse. Teknisk feil,
ikke avståelse. På øvrige enkeltsøk ble ingen felt godtatt. I observerte
svar fantes det likevel sitater. Dette viser en begrensning i behandlingen,
ikke at søkene var tomme.

Ved utvidet søk var det normalisert samsvar på 5 av 8 nettsteder for begge.
Ett avvik hver forble uavklart, to uten lesbart forslag. Sol og Astra ga
henholdsvis 5 og 7 like navn, 3 og 6 like steder, 2 og 3 av 6 kjente
registerkandidater og 2 og 3 av 8 hovedkategorier. På 27 kjente sosiale
adresser var det 16 og 15 samsvar. Kun Astra ga lesbare beskrivelser
(2). Ingen redaksjonell godkjenning. Adressene i kalibreringen ignorerte
store og små bokstaver i stien. Ett søk mot utvidet gir 5 flere lesbare
nettstedsamsvar per modell, men forskjellen kan ikke tilskrives
søkedybden alene.

Velg Astra med åtte som øvre grense til 32 nye, ut fra navn, sted og
bredde. Lås KN-R2 fra ed1de1d med kildeliste i tillegg til feltvise
sitater, bevar forskjell på store og små bokstaver i sti, tillat
kjente sporingsparametre uten dokument-ID og trim bare blanktegn i
sitatets ytterkant. Ikke bruk listen over besøkte sider som feltbevis.
Valget er en hypotese. Ingen automatisk åpning av andre jobber.

Etter rettingen får neste åpne og godkjente kort sitt bildeoppslag etter
det aktive bildet og før øvrige valgfrie kilder. Kallene forblir serielle.
I samme simulering med tre sekunders forsinkelse startet neste bilde etter
3,15 i stedet for 15,15 sekunder. Uten forsinkelse var begge 0,15 sekunder.
Ingen økning i antall kall. Avbrudd hos naboen utløste ingen gjentakelse.
Målingen gjelder oppstart av en forespørsel, ikke rendret bilde eller
lagring av utsnitt.
