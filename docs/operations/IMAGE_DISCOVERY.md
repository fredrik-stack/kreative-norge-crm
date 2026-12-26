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
