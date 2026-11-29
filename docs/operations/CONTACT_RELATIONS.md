# Fase 6B – kontakter, relasjoner og Editor

## Mandat – 2026-11-29

Prosjekteier bestiller samlet implementering og teknisk stagingverifisering av
6B etter ADR-005/010/011, 5E og UI/UX-ferdigstillingsplanen. Avgrensede PR-er
skal ha separat review, ordinær merge, grønn PR-/main-CI og kontrollert staging
med fersk baseline, pre/post-backup, fullverify og isolert PG16-restore.
Samme mandat autoriserer videreføring gjennom grønne porter.

Omfang: flere private kontaktkanaler, én intern primær per type, normalisert
sammenligning, én canonical person med flere aktørkoblinger, rolle/tittel og
eksplisitte offentlige kanalvalg på koblingen, atomisk serverlagring med stale,
audit/read-back, samlet responsiv Editor og felles PUBLIC/preview-resolver.
Fase 4s telefonadapter og 6As tilgangskrav gjenbrukes. Gamle skriveruter må
følge ny kontrakt eller sperres ved senere cutover. Legacyfelter beholdes.

Kun additivt schema, inaktiv kode, syntetisk testing og teknisk staging er
autorisert. Ingen reell kontakt-/tittel-/publiseringsmapping, PUBLIC-cutover,
medlemskap, avtale, image-home, notatkopi eller aktivering av 6A-gater.
Fase 6C, Import 2.0, Google Maps, eksport og produksjon inngår ikke.

## A – additivt modellgrunnlag

0049 legger til nullable PersonContact.comparison_key, nullable rolle/tittel
og SharingDomain på OrganizationPerson, og den tomme modellen
OrganizationPersonContactPublication. Ingen eksisterende verdier eller
publiseringsflagg endres. Primærstatus er unik per person/type. Ikke-NULL
sammenligningsnøkkel er unik per person/type; NULL-rader er bevisst umappet.
E-post sammenlignes trimmet/casefoldet; telefon bruker fase 4s E.164-adapter
med eksplisitt region. Lik kontakt er aldri personidentitet eller mergegrunnlag.

En eksplisitt domenebundet kobling er unik per domain/aktør/person. Den gamle
tenantkolonnen beholdes som legacy/proveniens; domainbinding og faktisk
canonical relasjonsmapping krever senere godkjent mapping. DB-trigger sikrer at
publiseringsvalget peker på samme person og riktig legacytenant eller canonical
domain. Valgte kontakt-/relasjonsidentiteter kan ikke reassosieres.

Dette er modellgrunnlag, ikke aktiv ny lagringsreise eller PUBLIC-kontrakt.
Global Person.title og PersonContact.is_public består og styrer dagens PUBLIC.
Nye felt og publiseringsrelasjoner har ingen implisitt legacykopi.
Organization.email får ikke publish_email-flagg, jf. nyere ADR-011.

## Fersk avgrenset READ ONLY-kartlegging

`inventory_contact_relations --private-output /absolutt/privat/plan.json` tar én
REPEATABLE READ READ ONLY-snapshot med timeout og øvre radgrense. Ingen DB-skriving
eller apply finnes. Filen opprettes eksklusivt med modus0600 utenfor repoet.
Detaljplanen inneholder private kildeverdier, kildedigest og ubesvarte valg per
kobling. Bare aggregerte tellinger skrives til stdout/Git.

Fersk stagingkartlegging 2026-11-29 (schema0048, eksisterende runtime, ingen
redaksjonell skrivefrys):157 personer,224 kontakter,178 koblinger.154 direkte
e-poster og57 direkte telefoner har alle eksakt tilsvarende primærkontakt.
Ingen primærkonfliktgrupper.19 personer har flere aktører;76 globale titler.
På publiserte aktører finnes169 aktive/publiserte personkoblinger,187 globale
offentlige kanalforekomster og80 tittelforekomster.

Privat kilde-/beslutningsplan er bevart på staging i
`/root/phase6b-contact-20261129/source-plan.json` (0600, katalog0700), utenfor
Git. Den er ikke godkjent mapping. Første filskrivingsforsøk manglet riktig
modulkontekst og skrev ingen fil/data; korrigert kjøring fullførte inventaret.
Alle beslutninger står ubesvart/ikke godkjent.

Separat review av første head fant for bred privat kildekopiering. Den fangede
snapshoten ble minimert til eksplisitte kontakt-/tittel-/scopefelt, uten ny
DB-lesing og med ny kontaktspesifikk digest. Begge private filkopier er erstattet
med minimert innhold og fortsatt0600. Ingen notater eller øvrige profiler inngår.

Reviewrettinger validerer canonical kant allerede før første kanalvalg, krever
READ COMMITTED ved publication/reassosiering og avviser schemareverse med nye
semantiske data. En eksisterende Editor-regresjon avdekket at DRF genererte en
ubetinget unikhetsvalidator fra den nye betingede primærconstrainten. Denne
erstattes av serializerens eksisterende eksplisitte primær-/telefonvalidering;
databasens samtidighetsconstraint består. Flere ikke-primære kanaler tillates.

Tallene er daterte bevis, aldri applygrunnlag for senere levende data.
Global tittel velges ikke automatisk for hver aktør, og global is_public kopieres
ikke automatisk til relasjonspublisering. Før reell omlegging må eier avgjøre
rolle/tittel og offentlige kanal-ID-er per kobling samt eventuelle konflikter,
godkjenne fersk kildedigest og kontrollere før/etter-diff. Nye/private kanaler
kan ikke bli offentlige som migreringsbivirkning.

## Verifisering og rollback

## B – inaktiv atomisk eksisterende-person-kontrakt under utvikling

0050 legger til tom ContactDomainAuthority og ContactWriteCommit. Markerens
innsetting krever canonical6A-authority og eksplisitt ferdig kontakt-/kantmapping;
ingen apply- eller aktiveringsrute leveres. Den kan ikke oppdateres/slettes.
CONTACT_WRITER_ENABLED og CONTACT_PUBLIC_PROJECTION_ENABLED er defaultFalse.
Markeren er ikke et medlemskap, en avtaleaksept eller en tilgangsfullmakt.

Personprofilens full_name, flere kanaler, primærbytte, rolle/tittel, nye/slettede
aktørkoblinger og eksplisitte kanalvalg lagres i én durable READ COMMITTED-
transaksjon. Alle berørte aktører krever eksakt egen assignment og capability;
offentlig effekt krever eksplisitt bekreftelse. Gamle direktefelt og globalt
is_public endres aldri. Nye kontakter får is_publicFalse. Kontaktvalg på andre
koblinger slettes ikke automatisk ved kanalDELETE/CLEAR: CONTACT_IN_USE gir
rollback inntil berørte valg er eksplisitt frigitt i samme aggregate.

Kontaktpatch har KEEP, CLEAR eller EDIT med eksplisitte KEEP/SET/DELETE-rader;
utelatte eksisterende rader er feil. Primærbytte demoterer før promovering.
Normaliseringsduplikater avvises per person/type. Koblede personer forblir én
Person, ingen automatisk personmerge. Et privat aggregattoken inkluderer
profilstamp, alle kanter/valg/kanaler og sist committede receipt. UUID/read-back
skiller bekreftet aktuell commit fra manglende eller senere endret resultat.
Ingen blind retry etter nettverks-/COMMIT-feil. Audit inneholder scope og tokens,
ingen kontaktverdier. SQL-vern krever atomisk autorisert receipt ved kontakt-,
kant- og valgendringer; eksisterende legacyruter forblir sperret av6A-authority.

HTTP-kontrakten er inaktiv under `contact-profiles/<person_id>/` med eget
read-back-endepunkt. Klient leverer ingen actor/domain/assignment-kontekst.
Alle svar er private/no-store. Teknisk lokalt:9 syntetiske PG16-writertester
består. Ny-person-oppretting, UI, preview, PUBLIC/shadow og samlet staging
gjenstår i denne pågående leveransen. Hele6B er ikke ferdigmeldt.

Lokalt brukes separat PostgreSQL16 med bare syntetiske data. Migrasjonen skal
bevare alle gamle felt, relasjoner, tidsstempler og stamps; null nye
publiseringsrader. Tester dekker primærunikhet, normaliserte duplikater,
to aktører med ulike titler/kanalvalg og negativ person-/scopebinding.

PR-/review-/CI-/stagingbevis og videre B/C-leveranser tilføyes etter faktisk
utføring. Ingen stagingpåstand følger av lokal schema-/testkjøring.
Kode-rollback beholder additivt schema og private kildeplaner. Ingen reverse,
datareset eller live restore inngår. Restoretest skjer isolert.

## B – verifisert kodegrunnlag før samlet staging

[PR#141](https://github.com/fredrik-stack/kreative-norge-crm/pull/141) har separat
review/re-review tilf5ee82b uten blokkere.14 målrettede og23 kombinerte kontakt-
/modelltester samt fersk full PG16-matrise930 består, ett forventet opt-in-skip.
PR-CI46265005061 er grønn6/6. Faktisk merge/main-CI følger GitHub. Reverse-testen
kontrollerer registrert guard direkte uten å reversere senere migrasjoner.

## C – oppretting, Editor og felles kontaktprojeksjon

0051 gir eksplisitt ny Person, én egen PersonTenantAssignment, kanaler og valgte
aktørkoblinger i samme transaksjon. CREATE_SHARED_PERSON er separat navngitt
capability med eksplisitt redaktørmedlemskap/aksept; ingen global rollefallback.
SQL krever ny person/assignment og contactreceipt i samme transaksjon. Eget
UUID-read-back hindrer ny person ved tapt commitsvar. Ingen aktiv oppretting før
kontaktmarker og gater er på. Eksisterende canonical person kan gjenbrukes hos
flere egne aktører uten personkopi eller automatisk merge.

Editor følger eksisterende designkomponenter og navigasjonsvern: én kontaktform
med flere kanaler, eksplisitt telefonregion, én intern primær per type, synlig
intern/offentlig status, rolle/tittel per aktør og separate offentlige kanalvalg.
Lagring er sticky og samlet. Feil/stale beholder utkast; ukjent utfall låser ny
skriving og tilbyr scoped receiptkontroll. Private notater/tags består i den
managedprofilen; navn redigeres via kontaktaggregatet etter kontaktcutover.
Aktørsiden gir kontaktliste, eksisterende personvalg og eksplisitt ny person.

API, HTML og privat Editor-preview bruker samme rene `project_people` i
`contact_public.py`. Bare publisert aktør, aktiv/publisert kant og kanalvalg på
akkurat den kanten inngår. Target bruker koblingens rolle/tittel, aldri
Person.title eller globalt is_public. Intern primærstatus publiserer ikke.
Preview, også før første oppretting, skriver ingenting. Target søker ikke
kontaktverdier eller legacytitler. canonical_id, bilder, tags og PUBLIC-ruter
bruker eksisterende implementeringer.

CONTACT_PUBLIC_PROJECTION_ENABLED er defaultOFF og krever canonical PUBLIC,
kontaktmarker og komplett mål-scope. Etter eventuell senere enveis marker gir
flaggrollback503/no-store; global legacy-publisering åpnes aldri igjen. Før
marker består dagens PUBLIC. Ingen apply-/aktiveringsrute leveres.
`shadow_contact_public --private-output /absolutt/privat/diff.json` sammenligner
kontaktprojeksjonen i én READ ONLY-snapshot. Detaljer forblir private0600;
bare aggregerte forskjeller kan publiseres. Diff er aldri mappingfullmakt.

Lokal C-status før separat review:22 creation/writer/PUBLIC-tester består før
siste shadowtest. TypeScript/produksjonsbygg og91 eksisterende frontendtester
består.27 faktiske Chromium-regresjoner består, inklusive kontaktreise1280/390
mot faktisk API/PostgreSQL16 uten datamocks. Ekstra transportfeiltest lar serveren
committe og dropper bare HTTP-svaret:én write/én receiptkontroll. Samtidig API-
endring gir stale med beholdt utkast. Siste isolerte livekjøring:3/3. Skjermbilder
er visuelt kontrollert og viser bare syntetiske data. READ ONLY-shadow og samlet
staging er ikke utført ennå; hele6B er ikke ferdigmeldt.


## Stagingfunn – legacy API-format før kontaktaktivering

Første kodepromotering etter0049–0051 ble kontrollert tilbakeført fordi optional
`role` med allow_null ga `role:null` også i gamle PUBLIC-personsvar. Ingen
kontaktverdi/publiseringsdata ble endret. Additivt schema ble beholdt og skal
ikke gjentas. Target har nå egen personserializer; legacyformatet er eksakt
bevart. En endepunktregresjon sammenligner hele people-payloaden for liste og
canonical detalj, inklusive at privat kanal er utelatt. Ny kode krever separat
review, grønn PR/main-CI og nytt kodevindu med schema0051 som fersk baseline.
