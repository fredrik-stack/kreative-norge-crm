# Import 2.0 – analyseworker og dashboard i fase 7B

**Tillegg etter tredje brukertest.** Modelltilbud under gjennomgang
kjøres av samme arbeider med egen tillatelse og eget regnskap.
Følg [driftsveiledningen for modellprøven](IMPORT_MODEL_TRIAL.md)
og [ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) for Global,
kostnad, tidsfrister og stans. Grensene nedenfor for det opprinnelige
7B-grensesnittet gjelder ikke denne prøven. Det skal aldri brukes
automatisk omforsøk på et modelltilbud.

[Staging 26. desember 2026](../status/IMPORT_EDITOR_STAGING_2026-12-26.md)
har én aktiv arbeider og delt privat minnelager. Oppstart, helsesjekk og
omstart er verifisert med tom kø. Se [driftsmåten for staging](#e--separat-startmåte-for-staging-26-desember).
Tidligere fasegrenser og ventende retensjonsvalg er historiske.

7B-A etablerte vedvarende grunnlagskontroll på én lagret 7A-utkastrevisjon.
7B-B–E leverer matching, berikelse, privat bildeforberedelse og dashboard på
samme arbeidsgrunnlag. Den detaljerte gjennomgangen av kandidater og offentlig
fullføring følger egne etapper. [Samlet verifikasjon](PHASE7B_INTEGRATED_VERIFICATION.md).

## 7B-A – vedvarende arbeidsgrunnlag

Arbeidstypen `CHECK_BASIS` kontrollerer kildefil og kandidatgrunnlag og leverer
status og antall behandlede oppgaver. Eksisterende versjon 1-kjøringer beholdes.

## Privat API og data

Under `/api/tenants/{tenant}/import-v2/jobs/{job}/analysis/`:

| Inngang | Kontrakt |
| --- | --- |
| POST | `expected_revision` og `operation_id` (UUID). Oppretter kjøring og oppgaver atomisk. |
| GET | Nyeste kjøring eller `analysis: null`, faktisk antall per status og hvilken revisjon som gjelder. |
| POST `read-back/` | `operation_id`. Svarer om operasjonen er registrert og viser den registrerte kjøringen. |

Samme oppretter av operasjonen, jobb, UUID og revisjon gjenbruker kjøringen.
Gjenbruk av UUID med en annen revisjon gir 409. En ny operasjon for en revisjon
som allerede har en kjøring, gir 409. Endret utkast gir utdaterte resultater
og krever en uttrykkelig ny oppstart på en ny revisjon.

`ImportAnalysisRun` refererer den immutable utkastrevisjonen og dens
kildemanifest. Den lagrer SHA-256 av det effektive kandidatgrunnlaget. Beregningen
bruker 7As lagrede feltvalg og fryste O-24-mål. Det opprettes én kompakt oppgave
per kandidat med ordinal og type. Varige `ImportAnalysisAttempt` lagrer
forsøksnummer, fencing-token, databaseidentitet, leasefrist og oppgavens utfall.
Ingen ny kopi av fil, råkontakter, kildepakke eller utkastpayload inngår i
arbeidsradene. API-et returnerer ingen tokens, providerpayload eller kildedata.

## Worker, tilgang og recovery

Workerkommandoen `run_import_analysis_worker --synthetic --database-identity
<identitet>` kjører i samme appimage. Aktivering krever
`IMPORT_V2_ANALYSIS_ENABLED`, `IMPORT_V2_ENABLED` og den eksisterende
strict/sharing-kontrakten. Analyseflagget er default OFF. Ingen worker er startet
som del av stagingkonfigurasjonen. Positiv kjøring bruker isolert PostgreSQL 16
med syntetiske brukere og eksplisitt tilgang.

Arbeid reserveres kortvarig med PostgreSQL-klokke og 60 sekunders lease. Ved
utløp kan en ny reservasjon overta med nytt token. Resultatet avvises hvis token,
forsøksnummer, frist eller databaseidentitet avviker. Kildeverifisering og
oppgavearbeid utføres uten å holde database- eller domenelåser. Kort retry for
midlertidig feil ligger i den samme arbeidstabellen. Tre varige forsøk inkluderer
første forsøk og krasj. Permanente feil avslutter oppgaven. Utdatert utkast,
tilgang eller kilde stopper aktivt arbeid for denne kjøringen.

Eksplisitt medlemskap, riktig tenant og SharingDomain, gjeldende avtale,
capability og privat jobbtilgang valideres ved oppstart, før arbeid og ved
resultatcommit. Endret reviewer er en ny utkastrevisjon. Arbeideren bruker den
opprinnelige bestillerens autorisasjon, med separat kontroll av gjeldende reviewer. Oppstart og resultatcommit låser
begge brukere og medlemskap i stabil rekkefølge under domenelåsen.

Eksterne kall i senere etapper kan gjentas etter krasj. Reservasjonsmekanismen
gir ikke exactly-once for en ekstern leverandør. Fremtidige leverandøradaptere
må bevare varig kallbudsjett og knytte eventuelle idempotensnøkler til den samme
arbeidsidentiteten. 7B-A utfører ingen eksterne kall.

## Backup, restore og retensjon

0057 oppretter tre tomme tabeller med referanselenker til gamle importdata.
Migrasjonen flytter ingen eksisterende data. Etter at analysehistorikk finnes,
krever schemaendringer en fremoverretting. En teknisk rollback bruker gammel
kode med analyseporten stengt og bevarer schema og historikk.

Eksisterende Borg-backup omfatter de nye PostgreSQL-tabellene og den private
originalfilen. Isolert restore skal bevare jobb → revisjon/manifest → kjøring →
oppgave → forsøk og utfall. Restorekarantene kjøres med porter OFF og uten worker.
Tokenet binder reservasjonen til PostgreSQL-systemidentitet og databasenavn.
En dump/restore til nytt cluster eller databasenavn kan derfor ikke fullføre med
eldre lease. En eventuell fysisk gjenoppretting med samme databaseidentitet
holdes i karantene med porter OFF inntil gamle leases har utløpt og operatøren
har verifisert recovery. Worker gjenopptar aldri et gammelt token ved prosessstart.

Kjøring, oppgaver, forsøk, stopputfall og digester tilhører jobbens arbeidsdata.
De skal inngå i jobbens samlede retensjons- og restorekontrakt. Endelig minimalt
kvitteringsgrunnlag er fortsatt åpent. Retensjonsporten for reell upload er HOLD.
Borg 14/8/12 og den godkjente 90-/30-dagersretningen følger gjeldende policy.

## Senere bildearbeid

Varig bildevalg og offentlig etterarbeid skal ha egne statuser. Publisering
følger eksplisitt fullføring og eksisterende safety-, deny- og restorekontrakt.
Et godkjent immutable asset og renditionset skal kunne gjenbrukes. Disse kravene
styrer senere design av etterarbeidsoppgaver og innfører ingen ny bildemotor her.

## Isolert verifikasjon

32 PostgreSQL 16-tester dekker 7A og 7B-A, med egne prosesser som avbrytes
før og etter resultatcommit. Faktisk Chromium dekker tapt oppstartssvar,
lukket Editor, kjøring i separat worker, gjenåpning på mobil og utdatert
grunnlag etter endring av jobbreglene. 100 av 100 oppgaver ble fullført mens
Editor var lukket.

Ved 1, 50, 100 og 500 syntetiske kandidater brukte status 15 SQL-utsagn
(inklusive autorisasjon og transaksjonskommandoer) i hvert tilfelle og 190–195
bytes for det serialiserte statusobjektet i målingen. Det kom ingen
SQL-spørring eller responsrad per kandidat i status. Lagring vokser med antall
kandidater og faktiske forsøk. Start beregner effektivt kandidatgrunnlag én
gang fra lagret revisjon. Worker verifiserer kildefil før arbeid og resultat,
slik at øvre filstørrelse og fremtidig samtidighet må måles separat.

Ved 500 kandidater tok oppstart 45,8 ms. Medianer var 9,3 ms for reservasjon,
9,6 ms for kontroll før arbeid, 10,2 ms for resultatcommit og 6,4 ms for status.
Dette er sekvensielle, lokale målinger med små syntetiske filer.

Nettverksisolert PG16-restore bevarte alle 90 tabeller, seks kildefiler,
seks kjøringer, 752 oppgaver og 752 forsøk. Ett aktivt forsøk beholdt sin
opprinnelige databaseidentitet, som avviker fra restoreinstansen. Ingen worker
ble startet i karantene. Filkorrupsjon ble avvist.

[Timingdata](../status/evidence/phase7b-analysis-local-timing.json) ·
[Restorebevis](../status/evidence/phase7b-analysis-isolated-restore.json)

## Historisk stagingverifikasjon for 7B-A – 2026-11-29

7B-A er ordinært merget gjennom PR #154 og teknisk stagingverifisert på
`80da7a33fb587f6dfe9ce3992ea6a437a1213d18`. Migrasjon 0057 legger til tre
tomme analysetabeller. Staging har 90 tabeller og tom migrasjonsplan. Alle 87
gamle tabeller, de 53 legacyjobbene, privat importroot, bilder og safetyledger
er bevart. Pre- og post-backup, fullverify, isolerte PG16-restorer og HTTPS
består. Den bekreftede skrivepausen på 210 sekunder er avsluttet.

Alle 17 relevante gater og bildeinstrumentering er OFF. Workerstart i levende
runtime ble avvist med stengt port. Positiv kjøring er verifisert i isolert
PostgreSQL 16. Reell import er HOLD, og matching, berikelse og bildeforslag
følger videre 7B.

[PR #154](https://github.com/fredrik-stack/kreative-norge-crm/pull/154) ·
[CI på reviewet head](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46314965814) ·
[Main-CI på mergecommiten](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/46316584561) ·
[Sanitert stagingbevis](../status/evidence/phase7b-analysis-staging-2026-11-29.json)

Vilkår for aktivering av reell import ligger i
[retensjonskontrakten](IMPORT_V2_RETENTION.md) og i eksisterende tilgangs- og
providerkontrakter. Anonym Chromium på desktop og mobil verifiserte innlogging og de faktiske
JS-/CSS-filene uten sidefeil eller horisontal overflow.
Den publiserte dokumentasjonen endrer ikke appens deployversjon.

## 7B-B matching

`IMPORT_V2_MATCHING_ENABLED` er av som standard. Med porten på bruker nye
kjøringer analyseversjon 2 og én `MATCH`-oppgave for hele det fryste grunnlaget.
Versjon 1 og eksisterende `CHECK_BASIS`-oppgaver beholdes. Batchen verifiserer
kildefilen og kandidatdigesten, bruker en avgrenset CRM-projeksjon og lagrer ett
kompakt resultat per konsolidert kandidat atomisk med fullført oppgave.
Migrasjon 0058 er additiv. Den oppretter resultattabellen og fyller ingen
historiske resultater.

`GET analysis/results/?revision=<n>&offset=<n>` viser inntil 50 resultater for
jobbens gjeldende revisjon med samme private `no-store`-kontrakt. Resultatet er
bundet til analyse, kildemanifest og kandidatens ordinal i det immutable
utkastet. Signalkoder, kandidatordinals, eksisterende CRM-ID-er og canonical
skrivestempler gir grunnlag for et senere menneskelig valg. Kilden og dens
referanser finnes i utkastet. Resultatet inneholder ingen kildetekst, private
kontaktverdier eller profiler fra et annet SharingDomain.

Aktører kan få sikker identitetskontekst med entydig gyldig organisasjonsnummer.
Personer krever navn, autoritativ e-post og en underbygget eksisterende
aktørrelasjon for samme utfall. Navn eller telefon alene kan høyst gi et
sannsynlig treff. Delte signaler eller motstridende kandidater gir egne utfall.
Autoritative kontaktsignaler og private aktør-/stedstilknytninger er avgrenset
til jobbens tenant. Et eksplisitt offentlig sted på en publisert aktør kan bidra
til geografisk kontekst i samme SharingDomain. Sted brukes som støttesignal,
uten provideroppslag. Mulige dubletter mellom forskjellige kilde-ID-er blir
forslag om avklaring. Konsolidering av samme kilde-ID og KOBLINGER-/STEDER-/
kontaktreferanser beholdes fra utkastet.

Status og omforsøk for matching og senere analyseversjoner følger samme
gjeldende matchscope som resultatlesing. Ferdig fremdrift krever at
kildeobjektet fortsatt er tilgjengelig og har riktig checksum. Aktiv polling
bruker lagret tilgjengelighet. Utdatert eller utilgjengelig kjøring beholder
operasjonskvitteringen, med tidligere oppgaveantall skjermet.

Utlevering krever gjeldende `SHARED_MATCH` for både bestiller, ansvarlig reviewer
og den aktuelle leseren, med gjeldende avtale og kildefil. Matchingen skriver
kun analysehistorikk. Senere review må kontrollere gjeldende identitet og
revisjon før en eksplisitt profil- eller assignmentbeslutning.

Matchingen leser CRM fra ett PostgreSQL-snapshot. Ved lagring og resultatlesing
kontrolleres både skrivestemplene og den synlige kontakt-, relasjons- og
stedskonteksten som bidro til treffet. Endring gir ny vurdering eller utdatert
kontekst uten tidligere målreferanser. Kontekstfingerprints kopierer ingen
kontaktverdier. Tuple-identitet kan endres ved fysisk vedlikehold og logisk
restore. I så fall kreves fersk vurdering. Reversering av 0058 sperres etter at
en matchkjøring eller matchresultat er registrert. Bruk fremoverretting for å
bevare historikken.

## 7B-C kildeberikelse

Nye kjøringer får analyseversjon 3 når `IMPORT_V2_ENRICHMENT_ENABLED` og
matchingporten er på. Kjøringen planlegger berikelse etter ferdig matching.
`NONE` gjør ingen profiloppslag. `TARGETED` trenger en konkret mangel. `EXTENDED`
kan følge flere relevante lenker fra den samme dokumenterte offisielle siden.
Personprofiler uten verifisert og tillatt kilde får `NO_BASIS`. En URL i
importfilen alene gir ingen utgående forespørsel. Registeret kan bekrefte
offisiell nettside. En eksisterende canonical nettstedidentitet kan støtte
kildevalget. Motstridende nettstedidentiteter stopper nettstedoppslaget. Den
kanoniske nettstedidentiteten sjekkes ved transport, lagring og utlevering.
Endring gir konfliktutfall og holder eldre nettsted-/modellforslag tilbake.

BRREG-adapteren leser bare enhet eller underenhet for et validert norsk nummer.
Den henter ikke roller, personer, telefoner, e-post eller adresser til forslag.
Den sikre nettfetchen avgrenser responstype, størrelse, HTTPS og adresser.
BRREG følger ingen omdirigeringer. For offisiell HTML tillater #209
ett HTTPS-hopp på samme nettsted og sti, med eller uten www og
avsluttende skråstrek. Ny DNS- og adressekontroll gjelder også etter
hoppet. Se [nettsøk og berikelse](IMPORT_SITE_SEARCH.md). Antall sider,
transportforsøk og HTTP-forespørsler kan derfor være forskjellige.
Kildereferanse, hentetid, avgrensede register-
eller nettsidefelt, konflikt og utfall lagres separat. Modellgrensesnittet kan
velge kildebelagte utdrag, med maks 8 000 relevante kildetegn, 1 200 outputtokens
og 400 tegn i en foreslått beskrivelse. Ingen reell modell er konfigurert.

Per kandidat kan planleggeren reservere inntil to BRREG-operasjoner, to eller
fire nettsideoperasjoner og én modelloperasjon. Unik nøkkel på analyse, kandidat
og operasjon, samt eksisterende varige nummererte forsøk, gjør at en mistet lease
ikke nullstiller budsjettet. Oppstart reserverer maksimalt to transportseter i
PostgreSQL, ett per provider. Kort transaksjon verifiserer rolle/kilde/lease og
markerer et mulig sendeforsøk før kall. Nettarbeidet skjer uten holdte DB-låser
med avgrenset deadline på 5 sekunder for HTML, 10 for BRREG og 20 for modell.
En lease som går ut etter startet arbeid kan ha brukt ett transportforsøk uten
registrert svar. Tilbakekalt arbeid holder setet til utløp dersom det rakk å starte.

`IMPORT_V2_ENRICHMENT_ENABLED` og `IMPORT_V2_ENRICHMENT_FETCH_ENABLED` er av som
standard. Den syntetiske testkjøringen kan erstatte transportene uten reelle kall.
Resultat-API-et skiller `NOT_REQUESTED`, `NO_GAP`, `NO_BASIS`, `DISABLED`,
`NOT_FOUND`, `UNAVAILABLE`, `CONFLICT`, `INVALID_RESPONSE`, `PROVIDER_ERROR`
og faktisk funn. En plan er ikke et kildetreff.

For aktive workeroppgaver gjenbrukes høyst 32 vellykkede kildesjekksummer i samme
prosess. Hvert steg åpner objektet under den delte lagringslåsen, kontrollerer
manifest, ordinær fil og dev/inode/ctime/mtime/størrelse/mode/eier/lenketall. Et
endret objekt hashes på nytt. Oppstart, brukerlesing og backup/restore beholder
full kontroll. Reversering av 0059 sperres ved registrert berikelseshistorikk.

[Brønnøysundregistrenes Enhetsregister-API](https://data.brreg.no/enhetsregisteret/api/dokumentasjon/no/)

## 7B-D privat bildeforberedelse

Analyseversjon 4 legger til et eget bildesteg. `IMPORT_V2_IMAGE_PREP_ENABLED`
og `IMPORT_V2_IMAGE_NETWORK_ENABLED` er av som standard. Oppslag og kontroll
av tidligere godkjent bilde er uavhengig av valgt berikelsesnivå. Et entydig
matchgrunnlag og verifisert image-home brukes for en eksisterende aktør.
Offisielt nettsted inkludert Open Graph og høyst én automatisk Brave-operasjon per
aktør og analyseversjon har samme varige forsøksbudsjett som kildearbeidet.
Et entydig organisasjonsnummertreff kan gjenbruke den gjeldende offisielle
nettsiden i CRM når kildefilen mangler URL, aktøren er tildelt jobbens
Musikkontor eller har offentlig profil, og kilden fortsatt er gyldig.
Kilden gjenvalideres før oppslag,
resultatcommit og utlevering. Brave krever fortsatt eksisterende godkjent
bruker, providergate og konfigurasjon.
Etter eierbeslutningen 25.12 vises beste [logo og foto](IMAGE_DISCOVERY.md)
i den åpne bildevelgeren. Den autentiserte forhåndsvisningen kontrollerer
checksum og bruker avgrenset WebP-rendering. Bare et valgt bilde kan få
asset og renditionsett. Brave-tilgang revalideres ved bruk av kortlivede kandidater.

API-et under `analysis/images/<ordinal>/` tillater opplasting, valgt kilde,
direkte URL og privat fallback med eksplisitt revisjon. Bare ansvarlig reviewer
kan forberede og godkjenne. Eksisterende aktør krever eksakt match, gjeldende
stempel, aktivt image-home og `WRITE_IMAGE_HOME` for jobbens tenant. Planlagt ny
aktør bindes til jobbens tenant og en egen create-capability. Preparering bruker
eksisterende validering, beskjæring, zoom, logo og renditions. 7B-D oppretter
ingen midlertidig aktør. Godkjenning kontrollerer revisjon, autorisasjon og
checksum-deny før den lagrer en separat varig kvittering med godkjenningsversjon.
Bildevalget kan gjenåpnes uten ny prosessering eller en levende kandidatcache.
Den valgte offisielle kildens revisjon gjenvalideres ved preparering, godkjenning
og lesing. Analysen viser at et tidligere låst valg kan kontrolleres. Valg-API-et
sjekker fortsatt låst bilde og checksum før KEEP blir et tilgjengelig valg.
Hvis den tidligere selectionen er borte eller sperret, kan workeren prøve
godkjent erstatningskilde innenfor det samme bildebudsjettet. Med et gyldig
låst valg starter ingen slike oppslag.
Replay og privat forhåndsvisning krever aktuell kilde og checksum-deny.
Sperret eller utilgjengelig bildegrunnlag gir en forklaring og skjuler
kvitteringen fra gjeldende bildevalg. Den tidligere revisjonen bevares slik
at revieweren kan godkjenne et erstatningsvalg med korrekt stale-kontroll.

Uvalgte kandidater transporteres i en dedikert `tmpfs`-katalog. API og worker må
dele det dedikerte mountet `/run/kreative-norge-import-previews`. Runtime
avviser overlapp med privat importroot, bilde-, app-, media- og backupområder.
Linux-mounttypen, katalogeier og 0700 valideres. Aktiv host-swap krever `noswap`
på mountet eller at både API og worker kjører uten swap i egne cgroup v2-grenser.
Filene gis
absolutt utløp innen 30 minutter. En bakgrunnssweep fjerner utløpte filer.
Resultatloggen lagrer et ugjennomsiktig cache-ID og antall. Uvalgte URL-er,
rå providerpayload og minneområdet inngår ikke i persistent importroot, DB,
rapport eller backup. Cache-IDet kan først brukes etter atomisk resultatcommit.
I en runtime uten godkjent transientområde forblir oppslaget utilgjengelig.

Original og ferdige renditions ligger i de eksisterende, kontrollerte
bildelagrene. Preview finnes via autentisert kandidatroute med `no-store` og
ny deny-kontroll. Staging-proxyen eksponerer bare kontrollerte release-URL-er
fra offentlig deliveryroot. Den private importgodkjenningen oppretter ingen
aktiv selection, release, off-server-anchor eller public materialization.
0060 er additiv og sperrer reversering etter registrert bildehistorikk.

## 7B-E integrert analyse og dashboard

Med `IMPORT_V2_DASHBOARD_ENABLED` og de foregående analyseportene på får en ny
jobb analyseversjon 5. Oppstart leser faktiske kilderader fra den private filen.
Dashboardet viser kilderader, konsoliderte kandidater og faktisk fremdrift for
lagrede oppgaver. En separat klargjøringsoppgave kjører når matching, berikelse
og bildearbeid er kommet til terminal status. Den bruker de fryste O-24-valgene
og lagrer eksklusive utfall for Klare, Trenger valg, Blokkert og Hoppet over.
Hoppet over krever en uttrykkelig lagret utelatelse i utkastet. Endret mapping
nullstiller utelatelsene fordi kandidatidentiteten kan være endret. Referanser til
utelatte kandidater blir egne valideringsproblemer. Utkastets gamle kilderader
og kilde-ID-er beholdes.

Det private resultat-API-et kan filtrere på kandidatgruppe og datatype med
50 rader per side. Resultatene knyttes til den samme revisjonen som match- og
kildearbeidet. Et treff med utdatert CRM- eller kildegrunnlag flyttes fra Klare
til Trenger valg i lesingen og i serverfiltrene. En konkret bildekildekonflikt
kan kreve avklaring. Utløpt preview eller manglende bilde blokkerer fortsatt
ikke profilen. Terminal status krever samme ferske matchautorisasjon og
kildeobjekt som resultatlesingen. Gammel eller utilgjengelig kjøring viser
kun operasjonsstatus. Listen over nylige jobber viser at en kjøring er
registrert. Åpning av jobben henter fersk, tilgangs- og kildekontrollert
fremdrift og resultatstatus. Etter gyldig ferdig analyse kan brukeren hente
oppdatert status ved behov. Den
godkjente reviewreisen og faktiske CRM-skrivinger følger senere etapper.
Analyse-, status- og bildevalg er jobbens arbeidsdata og følger gjeldende
retensjons-HOLD. 0061 er additiv og nekter reversering med dashboardhistorikk.

## E – separat startmåte for staging, 26. desember

Operativ kode er lagt til som et valgfritt Compose-tillegg. Det er ikke
installert eller aktivert ved at kildekoden legges inn. Behold syntetiske
tester på egne databaser med `--synthetic`. Denne modusen avviser konfigurert
stagingopprinnelse, driftsbinding og eksplisitt stagingmiljø.

1. Før aktivering må avtale, medlemskap, retensjon og restore være verifisert.
   Kontroller databaseidentiteten på forhånd og sammenlign den med korrekt
   PostgreSQL-klynge og database. Sett `IMPORT_WORKER_DATABASE_IDENTITY` i den
   private stagingkonfigurasjonen. Gi `IMPORT_WORKER_PIN` fra separat godkjent
   driftsgrunnlag til Compose. Ikke generer et nytt godkjent mål ved oppstart.
2. Installer `ops/staging/kreative-norge-import-previews.service` før
   containeroppstart på Linux med støtte for noswap. Kontroller med findmnt
   at den dedikerte tmpfs-monteringen er 32 MiB, root:root, 0700 og noswap.
   Sett `IMPORT_IMAGE_TRANSIENT_ROOT=/run/kreative-norge-import-previews`
   for begge tjenester. Ingen data fra dette området skal til backup.
3. Sett `IMPORT_WORKER_IMAGE` til eksakt API-image. Valider
   `docker-compose -f docker-compose.staging.yml -f docker-compose.import-worker.yml config --quiet`.
   Opprett API og én import-worker med det kontrollerte oppsettet under
   skrivepause. Behold eksisterende databasecontainer. Arbeideren krever
   stagingopprinnelse, DEBUG av, aktiverte importrettigheter, samsvarende
   identitet og privat minneområde. Den deler den eksisterende .maintenance.lock
   med API og backup på en skrivebeskyttet importmontering.
4. Kontroller helsestatus, aktive leases og tidsstempel etter oppstart og
   omstart. Kommandoen kjører som PID 1. Helsesjekken ser etter et livstegn
   fra en fullført arbeidsrunde de siste 90 sekundene, også når køen er tom.
   Docker starter avsluttede prosesser på nytt. Undersøk en usunn kjørende
   prosess separat. Fem fortløpende databasefeil stanser prosessen.
5. Stopp arbeideren før vedlikehold, restore eller bytte av mål. Steng
   berørte operasjoner ved feil og behold DB, filer, revisjoner og sperrer.
   Vent på utløp av gjenstående leases. Ikke start worker i restorekarantene.
   Ved minnetap krever uvalgte treff uttrykkelig fornyelse. Gjenoppta arbeid
   mot verifisert originaldatabase uten å nullstille forsøksbudsjetter.
