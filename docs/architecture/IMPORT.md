# Import Architecture

## Aktiv Import 2.0 per 29. desember 2026

V2 er i bruk på staging. De opprinnelige fasene nedenfor er historikk.
Se [ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
og [status etter tredje brukertest](../status/IMPORT_RUNDE_3_2026-12-29.md).
Kilderevisjon og analyseresultat er uforanderlige. Kandidatene og den
tekniske sluttplanen har fortsatt egne versjoner. En kortvisning grupperer
referanser før filtrering og sidedeling. Den låste gjennomgangen validerer
aktør, personer og koblinger, inklusive stedene. Et mislykket valg ruller
tilbake alle revisjonene i samme godkjenning. Operasjons-ID på rotens
revisjon gjør det mulig å lese kvitteringen etter tapt svar. CRM oppdateres
utelukkende av separat fullføring. Autorisert ny sammenligning er lokal.

## Avgrenset modellbehandling i Import 2.0

I [#227](https://github.com/fredrik-stack/kreative-norge-crm/pull/227)
ble modelltilbud og kostnadsregnskap innført med migrasjon 0076.
Arbeideren var avslått for modelltrafikk ved stagingkontrollen.
[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) fastsetter nå
Global for godkjente offentlige virksomhetskilder i hele stagingperioden.
Se [driftsveiledningen](../operations/IMPORT_MODEL_TRIAL.md) for
konfigurasjon og [prosjektstatus](../status/PROJECT_STATUS_CURRENT.md) for faktisk aktivering.

- **Isolert sammenligning.** Kandidatene vurderer samme tillatte
  kildetekster uten tilgang til eierjobber. Flere modeller per virksomhet
  er begrenset til denne prøven med eget aggregert regnskap. Arbeideren
  skal ikke kjøre en ekstra `ISOLATED`-prøve. Resultatene gir ingen
  feltvalg i CRM.
- **Ordinær gjennomgang.** Én ny jobb i Nord kan få modelltilbud etter
  bestått prøve. `model_package` kontrollerer den private kildepakken
  mot jobb, kontor, bruker, revisjon, utløp og godkjent grunnlag.
  Egen tillatelse ved analysestart gjelder uavhengig av Brave.
  `model_trial` kontrollerer tilgangen og feltgrunnlaget på nytt.
  Arbeideren reserverer kostnad og sender høyst ett samlet kall per
  aktør i analysen. Gjennomgangen kan lese utfallet på nytt uten nytt kall.
- **Transport.** Eget prosjekt og egen servernøkkel. Kun tillatte
  virksomhetsfakta og alternativer via Responses med `store=false`,
  uten verktøy, historikk eller treningsdeling. Aldri kontakter, interne
  opplysninger, bilder eller rå og avledede Brave-data. Svaret velger
  lokale ID-er eller avstår. Ingen modellgenererte verdier skrives direkte.
- **Lagring.** `ImportModelOffer` holder midlertidige valg adskilt fra
  den fryste analysen. Eksplisitt valgt verdi og offentlig kilde følger
  utkastet. Sperren mot fullføring av prøvejobben består når tilbudet
  utløper. `ImportModelBudget` bevarer aggregerte reservasjoner og
  avstemt bruk også ved sletting av jobben.

## Historikk før v2

**Status:** Aktiv legacyimportmotor implementert; fase 4F/4H-telefonkontrakt teknisk stagingverifisert. Import 2.0-UX og Fase 5E-plan er owner-approved; ny v2-runtime er IKKE STARTET.

**Sist verifisert:** 2026-08-26

**Verifisert mot:** importmodellene, importtjenestene, API-handlingene, React-siden for import/eksport, kontaktregresjonstester og nyere commit-historikk.

**UX-/plan-/dokumentasjonsstatus 2026-10-13:**
[UX-spesifikasjon v6 revisjon 4](../features/IMPORT_2_0_UX_SPEC_V6.md) og
[Fase 5D-rapporten](../status/PHASE_5D_USER_TEST_REPORT_2026-10-11.md) er merget
gjennom [PR #73](https://github.com/fredrik-stack/kreative-norge-crm/pull/73).
[5E-planen](../status/PHASE_5E_IMPLEMENTATION_AND_TEST_PLAN_2026-10-13.md) er FULLFØRT / OWNER-APPROVED SOM PLAN.
[ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md) er normativ v2-målkontrakt; planen samler
leveranser/tester/migrering. Denne nye dokumentasjonen er lagret på dokumentasjonsbranchen og leveres
gjennom [PR #74](https://github.com/fredrik-stack/kreative-norge-crm/pull/74); review er gjennomført uten blokkerende funn og kontrollert merge er bestilt. Faktisk mergestatus og CI følger GitHub; ingen worker, nye ruter, assignments eller
Places er implementert gjennom leveransen.
R12/O-24 lukker UX-grunnlaget med alle fire regelgrupper tilgjengelige ved
Filtrerte kandidater og de tre feltfiltrene beholdt. Den godkjente planen
følger 6A → 6B → 6C → 7A–7E med parallell storage. ADR-012 §28 lar
stedskjerne/STEDER/import leveres før separat koordinat-/provider-/kartarbeid.
Dette endrer ingen aktiv teknisk motor eller eksisterende telefon-/bildeinvarianter.
Ingen ny staging- eller visuell nettleserverifisering er utført.

## Implementert teknisk flyt

1. Opprette `ImportJob` innenfor én tenant.
2. Velge importmodus: kombinert, bare aktører eller bare personer.
3. Laste opp fil.
4. Parse filen og normalisere kolonner til CRM-strukturen.
5. Validere felt, tenant-regler og taksonomi.
6. Matche mot eksisterende aktører og personer.
7. Klassifisere rader som oppretting, oppdatering, kobling, review eller skip.
8. Forberede og generere heuristiske og OpenAI-baserte forslag.
9. Gjennomføre radvis review og lagre eksplisitte beslutninger.
10. Committe godkjente data til CRM-modellene.
11. Lagre commit-logg og produsere feilrapport.

## Sentrale modeller

- `ImportJob`: fil, konfigurasjon, status, sammendrag og rapporter
- `ImportRow`: rådata, normaliserte data, matching, forslag, feil, advarsler og handling
- `ImportDecision`: brukerens eksplisitte valg i review
- `ImportCommitLog`: spor av opprettede, oppdaterte, koblede, hoppede eller feilede enheter

## Godkjent SharingDomain-grense for senere Import 2.0

[ADR-011](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md)
er godkjent målarkitektur, men er ikke implementert i dagens importmotor.
ImportJob skal fortsatt ha én operativ tenant og én reviewer. Senere kan matching
søke i hele eksakt SharingDomain gjennom en privacy-minimert projeksjon, men
bare med aktiv membership, gjeldende agreement og capability.

Canonical core, privat overlay, relation, assignment og publication skal være
separate typed beslutninger med revision-/stale-kontroll. Assignment og
publication kan aldri være skjulte bivirkninger. ImportImageDecision forblir
tenant-/image-home-sikker, og commit gjør fortsatt ingen søk, fetch,
bildeprocessing eller automatisk publication.

Fase 5As stagingkartlegging fant 53 ImportJob-filreferanser og 0 tilgjengelige
kildefiler i default storage. Originalpakke, rapporter, proveniens, persistent
storage, backup/restore, retensjon og database–fil-konsistens er derfor en hard
framtidig gate før Import 2.0 kan aktiveres. Gaten er ikke løst av ADR-011.

## Godkjent `STEDER`-kontrakt for senere Import 2.0

[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md)
fastsetter en framtidig, additiv `STEDER`-kontrakt for kildeark/source-ID,
entity type/source-ID, originalverdi, land, region/fylke, kommune,
locality/by/tettsted, stedstype, primær/offentlig status, proveniens og
reviewstatus.

Unike rå stedsverdier skal kunne løses samlet før commit som kandidat →
kontrollert offentlig kode-/provideroppslag ved behov → duplicate-/similarity-
kontroll → source-backed eller manuelt brukerbekreftet Place, med review bare
ved reell tvetydighet → typed OrganizationPlace eller PersonPlace → eventuelt
rådgivende tenantforslag. Importrevieweren kan løse normalflyten uten
plattform-superadmin; bare globale registerkonflikter eskaleres. Stedsdelen av
commit kjører aldri Google-søk, geokoding, kartlasting eller providerhenting og
oppretter aldri publication eller assignment automatisk. PersonPlace får aldri
kart- eller Google-persondatascope.

Dette er målarkitektur. Dagens import bruker fortsatt fritekstfeltene
`organization_municipalities` og `person_municipality`; ingen `STEDER`-flyt,
Place-modell eller providerintegrasjon er implementert.

## API-flyt

Importjobber støtter oppretting, opplasting, preview, radvis uthenting, AI-generering, lagring av beslutninger, commit og feilrapport.

## AI og fallback

AI-generering utføres kontrollert og kan suppleres av heuristiske forslag. Systemet registrerer om OpenAI ble brukt, om fallback ble brukt, om forslag manglet og om genereringen feilet. AI-forslag skal alltid behandles som forslag som kan kreve menneskelig kontroll.

## Faktisk og planlagt kildestøtte

CSV og XLSX er del av dagens filbaserte importarbeid. Følgende finnes bare som reserverte kildetyper og er planlagt senere:

- Google Sheets
- Checkin
- Mailmojo

De skal ikke dokumenteres som fungerende integrasjoner før kode, tester og brukerflyt finnes.

## Kvalitetsprinsipp

Import skal ikke være en ukontrollert masseoppretting. Review, eksplisitte beslutninger, validering og sporbarhet er grunnleggende arkitekturvalg.

## Telefonkontrakt i fase 4F

Hver importjobb fryser `phone_region` i `ImportJob.config_json`. Eksplisitt
jobbvalg har prioritet over tenantens nullable default, og eksplisitt `null`
slår av defaulten for den jobben. Senere tenantendringer påvirker ikke retry
eller preview av en eksisterende jobb. Norge brukes aldri skjult.

Ikke-tomme telefonverdier normaliseres gjennom den felles adapteren og lagres i
preview-payloaden med typed status `VALID`, `INVALID` eller `NEEDS_REGION`,
stabil årsakskode, eventuell E.164 og faktisk brukt region. Tom eller manglende
verdi er typed `KEEP` og kaller ikke adapteren. `INVALID` og `NEEDS_REGION`
krever review og committes ikke automatisk.

Ved commit beholdes rå presentasjonsverdi, mens gyldig E.164 og faktisk brukt
region lagres på Organization eller PHONE-`PersonContact`. Blank eller usikker
telefon overskriver ikke eksisterende telefonidentitet. Publiseringsvalg endres
bare når importkolonnen var eksplisitt; telefonnormalisering eller matching kan
aldri publisere data.

Personmatching bruker samme navn og canonical E.164 som et sterkt
`NAME_AND_PHONE`-signal når begge sider har canonical identitet. Samme telefon
alene er aldri personidentitet, tvetydige treff auto-merges ikke, og matching er
tenant-scopet. En kontrollert eksakt råverdi-fallback beholdes for eventuelle
legacyrader uten canonical identitet; 4G-backfill har normalisert alle
deterministiske stagingkandidater og avslutter med dry-run `0`.

## Kontaktfelt i dagens import

`person_email` lagres fortsatt i `Person.email` og synkroniseres til primær `PersonContact` av type `EMAIL`.

`person_phone` lagres fortsatt i `Person.phone` og synkroniseres til primær `PersonContact` av type `PHONE`.

Publisering av primær e-post og telefon er tri-state:

- manglende eller tom `person_email_public` / `person_phone_public`: bevar eksisterende `is_public`, eller bruk `False` for ny kontakt
- eksplisitt sann verdi: sett primærkontakten offentlig
- eksplisitt usann verdi: sett primærkontakten intern

Sekundærfeltene `person_secondary_emails_public` og `person_secondary_phones_public` gjelder fortsatt for sekundære kontaktkanaler.

## Godkjent større UX-revisjon – planlagt runtime

Dagens tekniske motor er et fundament, men dagens brukeropplevelse skal ikke låse neste løsning. Den godkjente v6-kontrakten definerer arbeidsflyten; den eiergodkjente 5E-planen og ADR-013 fastsetter framtidig v2-leveranse-/utførelsesretning.

Den nye opplevelsen skal:

- vise tydelig fremdrift, gjenstående arbeid og oppnådd datakvalitet
- prioritere rader etter risiko og behov for menneskelig vurdering
- gjøre enkle avgjørelser raske uten å skjule konsekvenser
- gi mestringsfølelse gjennom delmål, grupper og ferdigmarkering
- bevare arbeid fortløpende og tåle avbrudd
- redusere kognitiv belastning og repetisjon
- aldri premiere hastighet på bekostning av korrekt data

## Før ny implementering

Fase 5D har levert produkt-/UX-grunnlaget i den lenkede v6-kontrakten:

- brukerreise og konsoliderte testfunn
- dokumentert friksjon i mapping og berikelsesvalg; ingen målt runtime-tidsbruk
- sannferdig fremdrift og kvalitetsinformasjon uten udokumenterte poeng
- informasjonsarkitektur og wireframes
- beslutning om hvilke steg som kan automatiseres
- akseptansekriterier og resultatet av avsluttet intern brukertest

Etappevis implementerings- og testplan er eiergodkjent i 5E, og dokumentert gjennom [PR #74](https://github.com/fredrik-stack/kreative-norge-crm/pull/74); review er gjennomført uten blokkerende funn og kontrollert merge er bestilt. Faktisk mergestatus og CI følger GitHub. Aktiv legacyimport ovenfor er uendret;
KN_IMPORT/1, kandidatversjoner, nye API-innganger, worker og fullføringsplan
er målkontrakt i ADR-013, ikke runtimefakta. Ingen ny formell brukertest,
manuell prototyperunde eller obligatorisk kollegatest kreves. Tekniske tester,
browser-aktiv Codex før senere UI også i Editor-grunnmuren og relevant
staging-/eiergodkjenning består.

## Åpne arkitekturspørsmål

- målte volumgrenser og eventuelt behov for en større køplattform etter den vedtatte PostgreSQL-workerens MVP
- hvor lenge importfiler og rapporter skal lagres

## Godkjent fremtidig bildekontrakt

[ADR-007](../decisions/ADR-007-IMAGE_ASSET_ARCHITECTURE.md) avgjør prinsippene for hvordan Import 2.0 senere skal samspille med bildearkitekturen. Fase 3F har implementert den typed backendkontrakten bak `IMPORT_IMAGE_DECISIONS_ENABLED=False`; produkt- og review-UX for Import 2.0 er fortsatt ikke implementert.

Fremtidige typed bildeutfall er:

- `KEEP_LOCKED_IMAGE`
- `SET_APPROVED_IMAGE`
- `USE_APPROVED_FALLBACK`

Manglende bildevalg for en eksisterende aktør betyr `KEEP_LOCKED_IMAGE`. Et tenant-eid asset kan være teknisk validert og godkjent før en ny `Organization` opprettes. En typed importbeslutning skal da referere med referanseintegritet til asset, fit, fokus, processing-version, ferdig rendition-sett og et immutable proposed-actor-/ImportRow-snapshot.

`SET_APPROVED_IMAGE` eller `USE_APPROVED_FALLBACK` mot en eksisterende låst selection er en eksplisitt replacement og skal stoppe dersom selection-revisjonen har endret seg etter review.

Import-commit skal bare koble et allerede godkjent og ferdig asset eller fallbackvalg. Den skal ikke utføre Brave-søk, Open Graph-henting, ekstern nedlasting, dekoding, rendition-generering, automatisk replacement eller noen publiseringsendring.

Approvalhistorikken skal ligge i append-only bildehistorikk, ikke bare i `decision_json` eller en commitlogg som kan regenereres. Full produkt- og review-UX for bilder implementeres fortsatt først som del av senere Import 2.0.

Migrasjon `0031` legger additivt til én `ImportImageDecision` per `ImportRow` og en nullable, beskyttet én-til-én-binding fra det anvendte `ImageReviewEvent`. Beslutningen fryser type, besluttende principal, target eller canonical proposed-actor-snapshot, forventet selection/revisjon og — for `SET_APPROVED_IMAGE` — tenant-eid asset/rendition-sett og approval-/proveniens-/checksum-/versjonssnapshots. `KEEP_LOCKED_IMAGE` uten eksplisitt beslutningsrad er fortsatt standard og gjør ingen image-write.

Ved commit låses beslutningsraden, proposed actor og target revalideres, og eksisterende selection må fortsatt ha eksakt reviewet ID og revisjon. `SET_APPROVED_IMAGE` bruker de vanlige selection-/approvalinvariantene; `USE_APPROVED_FALLBACK` bruker den vanlige fallbackkommandoen. Det produserte review-eventet peker tilbake på beslutningen, slik at retry returnerer samme resultat i stedet for å opprette en ny selection. Commit gjør ingen søk, DNS/HTTP, Open Graph-refresh, nedlasting, decode, rendition-generering, release/materialisering eller publiseringsendring. Feil tenant, stale selection, endret actor-snapshot, ufullstendig asset eller manglende approval feiler lukket.

## Besluttet kontaktretning

`ADR-005` er godkjent som langsiktig målarkitektur. Mellomleveransen fra 2026-07-25 implementerer tri-state publisering for dagens `PersonContact.is_public`, men ikke relasjonsspesifikk publisering.

Ved fremtidig kontaktomlegging skal import:

- skrive personers e-post og telefon til `PersonContact`
- tolke blank input som `KEEP`, ikke `CLEAR`
- bevare primærstatus og publisering når endring ikke er eksplisitt
- behandle publisering som tri-state og høyrisiko-review
- aldri la AI foreslå eller aktivere publisering
- støtte relasjonsspesifikk offentlig kontaktinformasjon

Detaljerte leveranser og akseptansekriterier finnes i ADR-et.
