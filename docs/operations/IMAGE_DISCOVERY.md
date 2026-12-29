# Bildeforslag i Editor og Import

## Kildevalg bestilt 25. desember 2026

På `865f3e9` trakk tidligere rangering fra poeng for ordet logo både i URL og
i beskrivende tekst. Import leste bare Open Graph og Twitter. Editor lot
redaktøren gjøre et eget nytt søk etter at nettsidesøket var tomt.
Opplastingen havnet nederst etter alle utvidede resultater.

«Finn bilder» prøver det registrerte nettstedet først. Mangler det nettsted
går Editor direkte til den autoriserte søketjenesten. Ingen egnede treff,
avvist kilde eller mislykket visning av alle treff kan utløse ett søk med
samme synlige standardtekst. Endret tekst mellom visning og kall stopper
det automatiske søket. Manuell redigering og flere treff er beholdt.
En opplasting velger filen, skjuler tidligere resultater og flytter fokus til
utsnittet. Et forsinket søkesvar kan ikke velge et annet bilde. Brukeren
kan gå tilbake til resultatene. Et lagret bilde skiftes først ved uttrykkelig
godkjenning med gjeldende revisjon og rettighetsbekreftelse.

Den delte parseren undersøker metadata, `img`, responsive kilder i `picture`,
`srcset`, vanlige attributter for utsatt lasting, lokale strukturerte
logoopplysninger og bakgrunner i stilattributter på profil- og toppfelter.
Det kjøres ingen JavaScript eller eksterne stilark. Logo og foto rangeres
hver for seg før de seks nettstedsforslagene velges. Plassering, aktørnavn,
domene, bildetype, proporsjoner og størrelser er signaler. Det filtreres
blant annet på sponsorer, generiske ikoner og duplikater. Dette er forslag
som redaktøren kan overstyre. SVG krever egen sikker isolert konvertering.
Ved en ren SVG-kilde tilbyr Editor PNG eller alternative kilder.

Import krever fortsatt verifisert nettsted og eksisterende tilgang. Worker
lagrer inntil seks treff i privat tmpfs med absolutt utløp på 30 minutter.
Brave-forhåndsvisninger bruker leverandørens lille bilde når det finnes.
Originalen går gjennom kontrollert henting ved eksplisitt behandling.
Ingen treffliste, søketekst eller Brave-lenke legges i varig arbeidsdata.
Se [worker](IMPORT_V2_ANALYSIS_WORKER.md) og [retensjon](IMPORT_V2_RETENTION.md).

## Sammenligning med fem offentlige arrangørnettsteder, 26. desember 2026

En anonym lesing av PUBLIC bekreftet fem registrerte adresser i staging.
Deretter ble hver registrerte nettside hentet én gang lokalt med Editors
ordinære transportvern. Samme HTML ble brukt for gammel Editor på
`865f3e9` og ny leser på `cbe6e13`. For gammel visning undersøkte vi de
to første forslagene. Ny viser det første av hver tilgjengelig type.
Samme bildeadresse ble bare hentet én gang. Ingen Brave-kall,
innlogging, lagring, rettighetsbekreftelse eller endring av aktør.
Rapporten inneholder verken bildefiler, personnavn eller kildelenker.

| Prøve | Tidligere første forslag | Nye første forslag | Vurdert brukbart treff, gammel / ny |
| --- | --- | --- | --- |
| A | Annen virksomhets logo og artistfoto | Artistfoto, 16 mulige partnerbilder sortert vekk | Usikkert / usikkert |
| B | Plakat og gruppebilde | Portrett av én person | Usikkert / usikkert |
| C | Transparent bredt merke og publikum | Transparent bredt merke og publikum | Publikum 0,95 s / 1,12 s |
| D | Vintermotiv med festivalbanner og avvist format | Gjenkjennelig transparent logo og samme vintermotiv | Foto 3,63 s / logo 3,54 s |
| E | To like brede ordmerker | Samme ordmerke foreslått som både logo og foto før retting | Logo 1,19 s / 1,19 s |

Tidene er summen av målt HTML-henting, analyse og henting med dekoding
av første brukbare forhåndsvisning blant treffene. Dette anslår ventetid
ved parallell henting. Nettlesermaling og API-tid fra staging kommer i
tillegg. Hver prøve har bare én måling. Den tidligere importleseren
fant delingsmetadata i tre av de fem HTML-svarene. Prøven viser ikke
workerens treffprosent. Den har egne krav til verifisert adresse og
tillater ingen videresending ved henting.

Etter streng egenvurdering har begge versjoner et brukbart treff hos
tre av fem. Sikkert gjenkjennelig logo økte fra én til to. Det brede
merket i C var vanskelig å lese i den separate forhåndsvisningen og er
utelatt fra logotallet. A og B trenger annet søk eller manuell kilde
før anbefaling. Begge har vektorgrafikk i toppområdet. Et artistportrett
alene er svakt grunnlag for å representere arrangøren. Eieren avgjør
endelig relevans og rettigheter. Behovet for faktisk filopplasting etter
alternativt søk er uavklart.

I den kontrollerte Editor-prøven med fiktivt grunnlag er korteste vei fra
åpent eksisterende skjema seks handlinger i begge versjoner. Åpne
bildepanelet, finn bilder, velg treff, prosesser, bekreft rettigheter og
godkjenn. Den nye miniatyren gir en ekstra inngang. Nytt oppslag etter
et tomt nettstedssøk skjer automatisk når brukeren har tilgang.

Prøve E avdekket to adresser med samme gjennomsiktige ordmerke på
351 × 60 piksler. Editor og Import sammenligner nå like store, allerede
dekodede forhåndsvisninger i minnet. Hvis også pikslene ved 48 × 48
samsvarer, vises bildet bare én gang i den korte listen og neste ulike
forslag av rett type får plass. Et eksplisitt valg og alle kilder under
«Vis flere bilder» er bevart. Ved blokkert pikselavlesning virker
grunnlisten fortsatt. Nettleser- og komponenttester bruker syntetiske
duplikater. Denne rettingen er ikke målt ved ny henting av nettsted E.

## Avgrensning og kontroll

Første delleveranse gjelder kilder, visning og opplastingsfokus. Ingen
migrasjon, konfigurasjonsendring, åpning av import, ny bruker eller endring
av eksisterende bildevalg. Ny kvadratkontrakt, bilder før aktøroppretting
og uttrykkelig fornying av utløpte importtreff behandles separat.

Lokale regresjoner dekker syntetiske kilder og kontoer, avviste kilder,
rangering, manuell overstyring, laveste tillatte tilgang, utløp,
kandidat 500 i grensesnittet, opplasting etter tre søk og to utvidelser
samt sent svar. Chromium-prøvene bruker simulerte nettverkssvar.
Levende treffkvalitet, tidsmålinger og visuell eieraksept er ikke verifisert
i denne delen. Rull tilbake koden samlet ved behov. Kortlivede tidligere
forslag kan mangle type og vises da som foto inntil redaktøren endrer valget.

## Bilde før aktøren har ID

På den opprinnelige aktørsiden åpner miniatyren «Velg bilde» ved oppretting
og redigering. På delt profil har bare redaktør ved ansvarlig kontor dette
valget. Når et bilde godkjennes i opprettingsskjemaet, sendes bare den
signerte referansen, skjemaets UUID, rettighetsbekreftelsen og eventuell
alttekst og kreditering sammen med profilen. Bruk «Fortsett uten bilde» for
å tømme valget og få en ny UUID. Andre felter i profilen består.
Etter lagring viser «Endre bilde» det godkjente utsnittet. Velg «Fullfør
bildebekreftelsen» for å klargjøre det til offentlig bruk. Offentlig tilgang
krever også publisert aktør og de ordinære leveringskontrollene.

API-et bruker POST under en autorisert tenant på
`organizations/image-drafts/` eller `managed-image-drafts/`.
Bare aktørnavn, nettsted og kommune brukes som profilgrunnlag for søket.
Utkastets UUID, bruker, tenant og eventuelt delingsdomene må stemme både
for forespørsel, kilde og lagring. På delt rute kreves gyldig avtale og
`CREATE_SHARED_ORGANIZATION` før søk. Tjenesten `bind_managed` kalles
fra opprettingstransaksjonen etter tilknytning og registrert bildeansvar.
Den kontrollerer det faktiske ansvaret, låser valget og skriver revisjon
og godkjenningsspor før commit. [Delt oppretting](EDITOR_CARD_AND_REGISTRY.md)
binder bildet i samme transaksjon som «Opprett aktør». En eksisterende
profil endres fortsatt gjennom sin egen revisjonskontrollerte handling.

### Drift og verifikasjon

Bruk samme private tmpfs og opprydding som beskrevet for
[analysearbeideren](IMPORT_V2_ANALYSIS_WORKER.md). Hvert behandlet utkast
bruker inntil 15 MiB inntil det lagres eller utløper. API-prosessen
må ha samme tilgang til `IMPORT_IMAGE_TRANSIENT_ROOT` som arbeideren.
Ved utilgjengelig lager eller omstart må bilder velges på nytt.
Forslag, private vedlegg og valg har høyst 30 minutters gyldighet.
Etter commit fjernes vedlegget. Ved avbrudd, feil eller bytte av utsnitt
fjerner ordinær opprydding utløpte `actor-<32 heksadesimale tegn>`.
Også ny behandling kjører opprydding. Ingen ubekreftet fil klargjøres
for offentlig bruk. Ny gjengivelse fra midlertidig original og sammenlikning
med godkjent sjekksum skjer lokalt ved oppretting, uten nye eksterne kall.

Migrasjon 0064 oppretter én tabell uten endringer i eksisterende profiler.
Tilbakeføring før første bruk kan utføres mot 0063. Etter første bruk skal
kvitteringer og godkjenningsspor beholdes, funksjonen stanses ved feil og
retting gjøres fremover. Lokal kontroll omfatter opp- og nedmigrering på
tomt grunnlag, tilgangsbytte, flere faner, manglende fil, utløp, binding
og godkjenningsspor med PostgreSQL og syntetiske filer. Chromium bruker
simulerte API-svar. Aktiv tmpfs, levende søk og lagring på staging er egne
verifikasjoner.

## Utløpte forslag i åpen importjobb

«Forny forslag» gjør én ny henting fra kilden som ga treff i analysen.
Bekreftet nettsted og Brave bruker samme kilderegler og transportvern som
arbeideren. Ved manglende treff eller beholdt bilde kan «Finn alternativer»
tilbys hvis analysen har en tillatt kilde. En automatisk statusoppdatering
kan bare lese. Nettleseren bruker samme endepunkt ved åpning og når den
venter på arbeid. Valg, godkjenning og lagret utsnitt endres aldri av søket.

Bare ansvarlig reviewer kan bruke POST mot `analysis/images/<ordinal>/renew/`
i riktig åpen jobb. Skjemaet sender revisjon, målaktør eller tomt mål, og
unik operasjons-ID. Før hvert kall kontrolleres kilde, tilgang, avtale,
bildeansvar og analyse. Samme kontroller gjentas ved lagring. Et tapt svar
kan gjenleses med samme operasjon. Ingen nettverksforsøk gjentas automatisk.

### Søkebudsjett

Maks ett automatisk Brave-søk per aktør og analyse beholder sin egen
uforanderlige oppgave. Hver uttrykkelig fornying teller som ett nytt
transportforsøk. Ved én opprinnelig henting gjenstår to manuelle forsøk.
Automatiske forsøk ved teknisk feil reduserer dette antallet tilsvarende.
Tre samlede forsøk hos samme kilde gir ingen flere søk. Fil og direkte
bildelenke er fortsatt tilgjengelig. Ulike faner deler samme grense.
Én reservasjon per leverandør og to samlet gjelder på tvers av arbeidere
og åpne skjemaer. En avbrutt reservasjon med 60 sekunders frist brukes opp.
En ny handling etter fristen krever et ledig forsøk.

Migrasjon 0066 oppretter ImportImageRenewal. Raden refererer til kjøring,
ordinal, reviewer, operasjon, kontrollsum for avgrensningen, kilde,
forsøksnummer, frist, utfall og en tilfeldig nøkkel til kortlivet tmpfs.
Ingen bilder, lenker, søketekst eller resultater lagres i denne tabellen.
Raden følger kjøringen ved retensjon. Ingen tidligere importer endres.
Opp- og nedmigrering er testet på tomt lokalt grunnlag. Etter første
reservasjon beholdes tabellen og eventuelle feil rettes fremover.
Staging må bruke oppdatert API og arbeider sammen.

## Når alle forhåndsvisninger fra nettstedet feiler

En adresse i HTML er ingen garanti for at et bilde kan vises. Import
prøver de neste forslagene når en miniatyr feiler. Et enkelt brukbart
treff kan stå alene. Hvis samtlige aktive nettstedstreff feiler, kan den
opprinnelige analysens tillatte Brave-søk overta. Ingen gjentakelse ved
feil på Brave-bilder. Å lese status, miste en hurtigbuffer eller åpne
en utløpt liste gir ingen ny automatisk henting.

`can_fallback` gjelder en aktiv nettstedsliste. Ved feil på alle bildene
velger du «Hent bilder fra Brave». Først da sender panelet `failed_refs` i POST til samme fornyingsrute. Serveren
sammenligner alle referansene med listen i privat minne, bekrefter
analysegrunnlag og tilgang og reserverer ett søk. Et nytt forsøk fra en
annen fane skal avvises. Søk bruker samme budsjett som fornying.
Samme operasjon kan gjenleses uten et nytt eksternt kall. Det søkes aldri
på grunnlag av en tom eller utløpt liste i denne handlingen.

Med `can_search` kan reviewer velge **Endre bildesøk** og skrive inn
offentlig navn eller sted. **Finn bilder** sender `query` med inntil 400
tegn og 50 ord. Ingen automatisk utfylling med personopplysninger.
Manuelt søk og feilmelding for en treffliste kan ikke kombineres i samme
kommando. Det redigerte søket lagres ikke. En senere fornying bruker
analysegrunnlaget. Fil og direkte bildelenke krever ingen søkekvote.

Velger redaktøren egen fil mens søket pågår, beholdes fil, utsnitt og
fokus. SVG behandles ikke i en vanlig bildeleser. Bruk PNG av logoen
eller velg en annen kilde. **Behold eksisterende bilde** beholder også
alternativ tekst og kreditering. Rettighetsbekreftelse gjelder fortsatt.

Verifiser med `crm.test_import_v2_image_preparation` og
`ImportPrivateImagePanel.test.tsx`. Bruk også et ekte nettsted og et søk
uten registrert nettsted ved stagingkontroll. Skill leverandørens antall
treff fra antall synlige og faktisk anvendelige forslag.

## 28. desember 2026 – relevans og antall betalte oppslag

Bestilling 27. desember punkt 3B. En førprøve i innlogget Editor på
`38cf8ed6` ga to synlige bilder på rundt 3,4 sekunder uten nettsted.
Første logo gjaldt en annen aktør. Rangeringen fremhevet den første
logoen uansett identitet. Arbeideren kunne også sende et nytt bildesøk
automatisk etter tidsavbrudd.

Den lokale endringen rangerer etter registrert domene og gjenkjennelig
virksomhetsnavn i kildedata før den velger type. Den fjerner logoer uten
slike signaler og samler størrelsesvarianter. Et foto uten identitetssignal
kan vises med «Usikker tilknytning» og trenger redaksjonell kontroll.
«Logo» og «Representativt bilde» er forslag. Domene eller navnetreff
gir ingen godkjenning. Se også [mandatet](../status/EDITOR_IMPORT_2026-12-27.md).
Ingen nye mottakere, permanente treff, overføringer av rettigheter eller
endringer i PUBLIC.

Arbeideren bruker høyst ett automatisk Brave-bildekall per kandidatsøk
i analysen, også ved timeout, tapt svar eller utløpt reservasjon etter
påbegynt transport. Et avbrutt forsøk kan derfor kreve manuell handling.
Fornying krever fortsatt restbudsjett. Leverandørgrense og eget oppbrukt
budsjett har separate meldinger. Ingen skjemaendring. Ved tilbakeføring
må arbeid som allerede har startet transport få løpe ferdig eller stoppes
kontrollert før gammel arbeider kan overta.

Ved avbrudd etter utsending viser Import leverandørfeil og beholder
mulighet for manuell fornying og gjennomgang uten bilde. Manuell søketekst
endrer ikke identiteten ved rangering. Delt Editor og nye utkast utelater
eldre eller privat kommunetekst fra søket. Skriv bare inn offentlig
søkegrunnlag ved manuell presisering.

### Kontroll av søkegrunnlag ved samlet prøve

Bestilling 27. desember §§3 og 10. Før kølegging ser Import etter
sammenfall med jobbnavn, personnavn, kontakter, interne tags og notater
i filen, samt gjenbruk av en privat kolonne som aktørnavn. Ved sammenfall
utelates automatisk Brave-søk. Nytt søk kontrolleres også ved fornying.
«KN eierprøve», e-post og telefonlignende strenger avvises før transport
også i Editor. Dette fanger kjente feilplasseringer. Det kan ikke avgjøre
om et fritt skrevet navn er offentlig. Kilden må fortsatt være klarert.
Prøvebildet lastes opp separat. Bruk godkjente offentlige virksomhetsnavn
for å verifisere søkeresultatene.

Ved flere kilderader med samme normaliserte navn, gyldige org.nr.
eller identifiserte aktør får bare første aktuelle rad Brave-budsjett.
Den samme begrensningen gjelder når offisiell side ikke gir treff.
Resultater flyttes aldri mellom rader. Dette kan også begrense søk
for navnelike virksomheter og må da følges opp manuelt. Kildeverdier,
motstridende kontakter og interne tags fra jobbregler inngår i kontrollen.
Tidligere kølagte planer uten bekreftet navnekontroll gir ingen automatisk
Brave-transport. Ingen gammel jobb skal startes på nytt ved deploy.
