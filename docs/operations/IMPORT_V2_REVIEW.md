# Import 2.0 – fase 7C, gjennomgang

Eiermandatet omfatter varig review, kø og arbeidsflate, redaksjonelle
avklaringer og gjenåpning etter [UX v6 revisjon 4](../features/IMPORT_2_0_UX_SPEC_V6.md#8-felles-review).
[ADR-013 §3](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md#3-versjonerte-jobber-kandidater-og-api-kontrakt)
styrer versjonering, autorisasjon og delt problemkontrakt. Godkjent
layoutreferanse er originalen med SHA-256
`938a40ea725772d96a70fb660a228652070047e3d1d6b3eeebe24aa324499628`.
Gjeldende EditorShell, UI-6 og typografi gjelder i den faktiske appen.

## 7C-A – varige kandidatbeslutninger

`ImportReviewRevision` er en append-only historikk med separat revisjon per
analysekandidat. Hver rad peker til én ferdig `REVIEW_PREP`-rad, og derfra til
analysekjøring, fryst utkast og privat kildemanifest. Databasen kontrollerer
jobb, reviewer og avtale. Revisjonen lagrer valgene, operasjons-ID, ansvarlig
reviewer og tidspunkt. Kildevalgene peker inn i den fryste kandidaten og
bruker dens rad-/celleproveniens. Råkilder beholdes i eksisterende lagring.

Under `/api/tenants/{tenant}/import-v2/jobs/{job}/review/{ordinal}/` leser
`GET ?revision=N` kandidatens grunnlag, problemer, matchforslag og gjeldende
valgrevisjon. `PUT` krever analyserevisjon, forventet valgrevisjon, UUID og
eksplisitt kommando. Tapt lagringssvar avstemmes med `POST read-back/`. En
identisk operasjon returnerer kvitteringen, mens annen kommando på samme
UUID eller et utdatert revisjonsnummer gir 409. Alle svar bruker privat
`no-store`. Gjeldende reviewer, eksakt tenant, SharingDomain, membership,
avtale, tilgang og privat kilde kontrolleres på nytt.

Kandidatens gjennomgangsstatus holdes separat fra Klare, Trenger valg,
Blokkert og Hoppet over. Uavklart lagrer en egen status. Utelatelse krever
et uttrykkelig valg med begrunnelse. Godkjenning avviser nødvendige
uavklarte valg og returnerer den strukturerte problemlisten. Gyldige
frosne kilder, eksplisitt false og tidligere beslutninger beholdes.
Utdaterte matchstempler kan gjøre godkjenningen stale. En kobling eller
stedstilknytning med uavklart profilidentitet får en avhengighet til
kandidaten. Usikre eller utilgjengelige providerforslag er rådgivende.

Migrasjon 0062 oppretter én tom tabell. Den tilbakefører ingen data og
stopper schema-reversering etter at varige reviewvalg finnes. Stopp nye
valg ved å stenge `IMPORT_V2_REVIEW_ENABLED`, som er av som standard.
De etablerte analyse- og adgangsportene gjelder fortsatt. Review lagrer
en plan for senere fullføring. Aktør-/personprofiler, eksisterende
relasjoner, assignments og PUBLIC endres først gjennom 7D-kontrakten.
Felles Place har en egen eksplisitt autorisert create/reuse-kontrakt i
ADR-012 som integreres i stedsgjennomgangen.

## Aktivering og drift

Reell import er HOLD. Reviewdata, valgrevisjoner og kilde-/bildereferanser
inngår i senere [retensjon](IMPORT_V2_RETENTION.md). Worker og providers
følger eksisterende aktiveringsporter. Samlet teknisk stagingdeploy
forutsetter grønn review og CI, fersk backuphelse og bekreftet skrivevindu.

## 7C-B–D – kø og redaksjonell arbeidsflate

`GET /api/tenants/{tenant}/import-v2/jobs/{job}/review/?revision=N` avgrenser
søk og reviewstatus på serveren. Svaret gir inntil 50 konsoliderte kandidater,
nærmeste nabo for valgt anker og separat gjennomgått-/godkjentstatus.
Kandidatdetaljen og godkjenning bruker samme serverberegnede problemer som
køen og dashboardet. Et feltvalg kan gjøre at kandidaten faller ut av
«Trenger valg» mens den fortsatt står åpen. Den fryste kandidatordren
bestemmer neste eller forrige innenfor gjeldende utvalg. Et avhengighetshopp
kan gå utenfor utvalget og beholder en eksplisitt retur.

Kandidatens profilvalg, kildevalg, kontaktvalg, stedsvalg og offentlige
feltplan lagres som reviewrevisjoner. Eksisterende profilverdier utleveres
bare ved godkjent objektscope. Kontaktkanaler på koblinger har egne valg.
Nasjonale telefonnumre krever avklart land. Valg som ikke har endret
kildegrunnlag kan gjenbrukes uttrykkelig fra en tidligere analyse for
samme reviewer, jobb og kilde. Godkjenning følger gjeldende analyse.

Eksisterende sted kan velges, eller stedsopplysningen kan utelates.
Uttrykkelig opprettelse og gjenbruk av et felles sted går gjennom det
eksisterende 6C-API-et og autorisasjonen der. Reviewet lagrer valgt
Place-ID og revisjon. Rått «Vik» skal gjennom stedsavklaring før det får en
strukturert identitet. Geografiske forslag er rådgivende, og jobbens valgte
Musikkontor gjelder. Opprettelse av en global Place og lagring av planlagt
tilknytning er separate operasjoner.

Privat bildevalg bruker 7B-Ds bearbeiding, immutable assets og eksisterende
checksum- og image-home-vern. Et endret reviewmål endrer scope for nye
bildehandlinger. Et tidligere valg på et annet scope skal avvises og beholdes
i historikken. Gjeldende bildevisning henter bare godkjent privat grunnlag
etter scopekontrollen. Den starter ingen ny bildeprosessering.

På desktop ruller kø, aktiv kandidat og kildepanelet hver for seg i Editor.
Smal skjerm viser desktopgrensen. Eksisterende mobil-Editor er tilgjengelig.

## Syntetisk visuell gjennomgang

Bruk en lokal, dedikert PostgreSQL 16-database med navn `kn_7c_browser` på
`127.0.0.1:55436`. Opprett nye, private lokale filområder. Sett
`IMPORT_REVIEW_E2E=synthetic-only` og aktiver import-, analyse-, matching-,
berikelses-, bildeklargjørings-, dashboard- og reviewgatene i den lokale
prosessen. Providertransport skal være av. Lokal stedsopprettelse bruker de
eksisterende Place- og canonical-writer-gatene. Kjør migrasjoner og
`PYTHONPATH=. python scripts/import_review_e2e_fixture.py` mot den tomme
testdatabasen. Kommandoen oppgir den syntetiske revieweren og jobb-ID-er.

Kjør Django på lokal port 8000 og Editor på lokal port 4173 med eksisterende
Vite-proxy. Bruk `place-synthetic` og det syntetiske testpassordet fra
fixturen. Åpne Import 2.0 på loopback og velg 100- eller 500-kandidatjobben.
For bildeupload kan det eksisterende lokale testsocketet fra
`scripts/public_image_e2e_fixture.py serve` brukes med en syntetisk JPEG.
Hold disse testgatene og fixturene i loopback-miljøet.

Kontroller trekolonneflaten, gule avklaringsinnganger, nabo etter
godkjenning, tilbakekomst fra Vik til Nordlys Verksted, Saga Lunds
kontaktvalg og gjenåpning av lagret bilde. Sammenhold lesbarheten med
ordinær Editor. Teknisk browserverifikasjon og visuell eiergodkjenning er
egne kontrollresultater.

## Lokal visuell retting 2026-12-06

Analyse som pågår viser fremdrift fra workeren. Importoversikten viser
jobbnavn, serverens kandidatgrupper, gjennomgått og godkjent separat, samt
Behandlingsfremdrift og Nylige jobber. Fortsett bevarer arbeidsposisjonen i
samme økt. Ved gjenåpning i en ny økt går Fortsett til ugjennomgåtte
kandidater når slike gjenstår.

Gjennomgangen viser kandidatens effektive navn, planlagt handling og antall
valg før detaljene. Kildeverdier og lagrede valg har egen visning. Et
avhengighetshopp viser opprinnelig kandidat og har en egen returhandling som
gjenoppretter køkonteksten. Desktop er arbeidsflaten for kandidatgjennomgang.

[Revisjonen 25. desember](IMPORT_V2_UX_DECEMBER.md) erstatter stoppunktet
før merge. Visuell eiergodkjenning står åpen til samlet staginggjennomgang.

## Teknisk stagingstatus

Migrasjon 0062 og stengte gater er verifisert på den samlede kodeleveransen.
[Stagingrapport med syntetisk funksjonsreise og separate aktiveringsporter](PHASE7C_STAGING_VERIFICATION.md).

## Gjenopptak etter prøve 76

Et tomt felt ble sendt som VALUE etter mellomlagring. Serveren avviste
tom tekst. I Chromium med isolert API beholdt inndatafeltet fokus og
var redigerbart, men den ugyldige bufferen sperret videre navigasjon.
I staging var to siste forsøk avvist. Innholdet i dem er ikke logget.

Ved tømming brukes KEEP for valgfri tekst når det finnes noe å utelate
eller en skriving pågår. En ren lokal endring kan angres ved feltet.
«Forkast endringen og gå videre» lar kortet stå uavklart og bevarer
andre utkast. Ved tidsavbrudd kontrolleres samme serverkvittering.
Ikke oppdater en gammel fane før lokalt arbeid er avklart. Åpne i en
egen fane uten nye oppslag og sammenlign med siste lagrede revisjon.
