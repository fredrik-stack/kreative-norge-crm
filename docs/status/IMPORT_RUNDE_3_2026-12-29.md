# Import 2.0 etter avbrutt tredje brukertest

**Eier har ikke godkjent arbeidsflyten.** Utgangspunkt 29. desember
var main 1dc126c etter #226 og staging b0c34a9 med skjema 0075.
Ikke start ny eiertest før hele kjeden er prøvd med lovlig aktiv modell.
Staging er oppdatert. Eiertesten avventer verifisert modellbruk.

## Aktiv staging

29. desember 2026. [PR #227](https://github.com/fredrik-stack/kreative-norge-crm/pull/227)
ble godkjent i separat gjennomgang av `1dc126c` til `32c08b2`.
Seks kontroller besto både [før merge](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52576882723)
og [på main](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52581015212).
Staging kjører `dbdc5a7322fd95d997c60735e1ff01e8ba1c1fee`.
Arbeiderkommandoen ble kontrollert mot begge godkjente GitHub-versjoner.
Kontrollsummen for bildebehandling og øvrige integritetskrav er bevart.

- Skrivepause fra 19.29 til 19.35 norsk tid, 376 sekunder. Verifiserte
  sikkerhetskopier med isolert gjenoppretting både før og etter endringen.
  Alle tidsstyrte oppgaver startet igjen. Ingen produksjonsendring.
- Migrering 0076 opprettet to tomme tabeller. Antall rader steg fra
  11 620 til 11 621 med én migreringsregistrering. Alle eksisterende rader
  og mediefiler var uendret. 130 aktører, 178 personer, 201 tilknytninger,
  53 historiske og 11 nyere importjobber. Begge undersøkte eierjobber
  står fortsatt som utkast. Ingen konvertering, omkjøring eller nye søk.
- HTTP- og HTTPS-kontroll, 123 offentlige aktørsider, 181 synlige personkort,
  offentlig API og bilder besto. Alle fem JS- og CSS-filer stemte byte for
  byte. Inngangssiden hadde i tillegg nettleverandørens nettleserkontroll.
  API og arbeider var i drift, køen var tom og utlogget tilgang til
  importdata ble avvist. Ingen innlogget nettlesertilgang til denne
  stagingversjonen under kontrollen.
- Brave er aktiv med 4 989 av 5 000 oppslag igjen. Ingen nye Brave- eller
  registeroppslag i staging under denne kontrollen. Google er konfigurert.
  Verifisering av fil, isolert Google-kopi og kontakter er lokal.
- Ingen modelltilbud eller belastning. Ti andre klarerte virksomheter
  passerte en lokal kontroll av tillatt utgående format, adskilt fra de fem
  sluttsakene. Ingen forespørsler ble sendt. Den daværende beregningen
  på høyst 0,04455 USD for ti kall gjaldt én modell med regionalt tillegg.
  Avtalene var bekreftet. Egen nøkkel manglet i arbeideren.
  Eieren har senere [godkjent Global](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md)
  for hele stagingperioden og erstattet den tidligere prisrammen.
  Se [driftsvilkår](../operations/IMPORT_MODEL_TRIAL.md).

Før ny eiertest må den isolerte analysen bestå målet for tekstkvalitet,
og den avgrensede femaktørjobben må være prøvd på innlogget staging med
reelle tjenester. Ikke gjenbruk eldre jobber for dette. Hold fullføring
av prøvejobben sperret.

## Hva stoppet redigering?

I den eldre eierjobben ved det berørte kortet var det én avvist
feltlagring (HTTP 400) og deretter fem vellykkede lagringer, også
kontakt og tilknytning. Ingen 401, 403, 409 eller tjenerfeil i dette
kontrollutvalget. Aktør, person og kobling var åpne med lagrede valg.
En avhengighet var uavklart. Den kan behandles i gruppen. På det andre
kontrollerte kortet fantes godkjent kobling selv om det ikke var et
synlig treff for personprofilen. Identitet og tilknytning er ulike.

I separat lokal prøve sperret en ulagret telefon i lukket underseksjon
navigasjonen uten forklaring. En anvendbar korrigering kunne også bli
avvist lokalt fordi et annet felt ventet på lagring. Det finnes ingen
nettleserspor fra selve hendelsen som fastslår årsaken. En låst
hovedtråd eller tidsavbrudd hos eieren er ikke påvist.

Utkastet mellomlagres per kandidat og felt. Gyldige raske endringer
venter på forrige kvittering. Et kort godkjennes først når den siste
lagringen er avklart og vist grunnlag fortsatt stemmer. Uavklart
utfall krever serverkvittering før samme operasjon eventuelt gjentas.
Avviste utkast kan rettes eller angres enkeltvis. Ingen nye lagre for
private kontaktverdier i nettleseren. Tidligere jobber beholdes uten
nye søk, feltvalg eller konvertering. Fortsett senere fra importoversikten
ved å kontrollere eksisterende profilvalg og tilknytning. Bruk «Ta senere»
for et uavklart kort. En ny ekstern prøve krever en egen jobb.

## Feltmatrise og lokale bevis

| Område | Verifisert på syntetisk grunnlag |
|---|---|
| Radbetydning | I utgangspunktet ga null, to og fem titler henholdsvis null, to og fem koblinger i flate lister. Etter bekreftet radvalg gjelder par også uten tittel. KN_IMPORT/1 følger ID-ene i fire ark. |
| Gruppe og kilde | Utvalg av fem fra seks via scripts/import_group_sample.py. Fem aktører, seks personer, seks koblinger, sju stedstilknytninger og åtte kontaktverdier. Samme resultat med omvendt rekkefølge, flat XLSX, CSV og Google-kopi. Fem kort etter ny åpning. Rettet Google-kopi gikk fra elleve til fem kort med samme kilde og ny revisjon. Ikke live Google. |
| Person | 29, 11 og 12 rene personprofiler med 58, 22 og 24 kontaktverdier. Ingen eksterne oppslag. Manuelt CRM-søk fjernet fra ordinær gjennomgang. Test av nytt treff etter feltendring, navnelikhet, eksisterende person, utdatert treff og gammel analyse. |
| Kontakt | To personer på samme kort, manglende telefon, rask retting, typebytte, tittel, primærvalg, ugyldig verdi, angre og ny åpning. Ingen påstand om telefoneierskap. Publiseringsvalg forblir separate. |
| Lenker og bilde | Nettside og fem sosiale felt per profil. Aktørens nettsted står bare i kjernen. Direktelenker før søk. Klasse, navn og kildesignal prioriteres før plakat, årstall, lav oppløsning og uegnet utsnitt. Dette måler ikke skarphet i piksler. Ingen modellbilder. |
| Lagring | Avbrutt svar, 401, 403, 409 og 503 før og etter lagring med simulert feil. Lokal Chromium på 1366 × 768 og 390 × 844 viste direkte telefonfelt og én godkjenning per konfliktfri gruppe. Sluttkontroll, kvittering, elleve profillenker og gjenåpnet aktør etter fullføring i isolert PostgreSQL. Ingen delt fullføring. |
| Modell | Separat syntetisk jobb. Samtykke i ordinær analyse, aktiv og neste gjennom arbeideren med simulert transport. Valgt beskrivelse sto i feltet etter gjenåpning. Ingen reell modelltrafikk. Bildeendepunkt var deaktivert i første lokale modellprøve. |

## Målinger og begrensninger

To lokale Chromium-serier med hver 30 kortbytter på nye syntetiske
analyser, rask dobbel endring i tittel og 30 sekunders pause midtveis.
Fra klikk på godkjenning til neste redigerbare kort var median og
95-persentil henholdsvis 503/552 og 503/1080 ms (avrundet, nærmeste
rang for p95). En separat analyse opprettet med den arkiverte koden fra #226
på 0075 ble deretter gjenåpnet på 0076. De samme 30 raske rettingene
og pausen ga 519/586 ms og alle byttene ble gjennomført.
Ingen registrerte lange oppgaver i disse seriene.
Målingene omfatter teknisk venting. [Tidligere sammenligning](IMPORT_RUNDE_2_2026-12-29.md)
ga 75 handlinger i eldre import, 18 med samlet godkjenning og 58 i
manuell Editor. Oppgavene i denne feilsøkingen har flere kontakter og
steder. Aktiv mennesketid og 30 prosent besparelse er ikke dokumentert.

[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) og
[driftsveiledningen](../operations/IMPORT_MODEL_TRIAL.md) skiller
isolert sammenligning fra den etterfølgende femaktørjobben. Ingen
godkjent effektmåling av modellen foreligger. Registrer for hver tjeneste
og hvert felt antall mangler, belegg, viste forslag, brukt uendret, rettet,
forkastet og riktig avståelse. Sammenlign samme grunnlag blindt, rapporter
korrekt førstevalg, brukbart bilde blant tre og andel klare ved åpning.
Før median og p95 separat for første nyttige forslag, bilde og neste
redigerbare kort. Ikke rapporter simulert kvalitet som observert nytte.
Eldre måling av 11 Brave-kall tilsvarer 0,055 USD av 25 USD, ikke nye
kall i denne prøven. Reelle nye kjeder fra kjent nettsted og fra navn
alene, samt verifisert effekt av KI, gjenstår.

## Etter uavhengig gjennomgang

Utkast til ulike personer bindes til revisjonen som var synlig ved
redigering. Et nyere svar for en annen person må sammenlignes før
overskriving. Prøvejobben sperres også ved tomt utvalg og fravalg.
Kildeadressen følger et eksplisitt valgt felt i utkastet etter fjerning av
tilbudet. Direkte mobilinngang begrenses til gjennomgangen for riktig
ansvarlig. I isolert Chromium viste fullført jobb, simulert annen ansvarlig
og uferdig feltkobling skrivebordsbeskjed. Eget kort ble åpnet på 390 px.

En separat lokal arbeidsbok med de fem klarerte virksomhetene og
syntetiske kontakter er lest tilbake. Fem kilder er kontrollert mot
reglene for virksomhetsgrunnlag. Disse er reservert for sluttprøven
og inngår ikke i en blind sammenligning.

## Reell kildekontroll uten modell

Eieren klarerte ti andre offentlige virksomhetskilder for isolert
sammenligning. Ingen av de fem sluttsakene inngår. Direkte lokal
måling med CRM-kodens sikrede henting og parser på ti forhåndsvalgte
adresser ga ni lesbare sider og én over grensen på 1 000 000 byte.
Metadata ga fem beskrivelser. I første måling ga avsnittsregelen ingen
flere. På en godkjent «Om oss»-side sto egenbeskrivelsen i en
mellomtittel. Den nye regelen godtar også en full setning i h2 eller h3
når den begynner med nettstedets eget navn og beskriver virksomheten.
Avsnitt og overskrifter merket med hidden, inert eller aria-hidden
utelates. Parseren beregner ikke CSS-synlighet. Metadata og lenker
har egne regler. Ingen utvidelse av vertsnavn, stier eller kvoter.

Ved ny måling, med samme svargrunnlag for metadata og parser, ga dette
seks mulige beskrivelser mot fem fra metadata alene. Totalt 23 direkte
sosiale profiladresser passerte formatfilteret. Median var 382 ms og
95-persentilen 1 925 ms for henting og lesing av de ni tilgjengelige
sidene. Brukbarhet, riktig eier og tiden til et synlig forslag i
nettleseren må vurderes separat. Ingen modellbruk eller
redaksjonell godkjenning inngikk. Denne forskjellen teller ikke mot
terskelen i den blinde modellprøven.

I to samtidige Chromium-faner mot isolert PostgreSQL ble tittel lagret
i første fane, motstridende tittel avvist med 409 i andre fane og første
valg bekreftet ved ny åpning. Fortsatt inntasting og 1,1 sekund venting ga
ingen ny skriving. Etter eksplisitt valg fikk den andre fanen én kvittering
og den første viste samme verdi ved ny åpning.

Full CI fanget at avgrensningen for kjent nettsted også stengte et
tidligere tillatt manuelt søk i målrettet berikelse. Målrettet søk
beholder kravet om manglende bekreftet nettsted. En adresse fra
importfilen alene er ikke en bekreftelse. Bare utvidet berikelse kan
søke etter manglende sosiale profiler ved kjent nettsted. Begge
bruker den samme budsjettgrensen og sperren mot gjentakelse.
