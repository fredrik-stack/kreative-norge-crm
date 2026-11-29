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

Lokalt brukes separat PostgreSQL16 med bare syntetiske data. Migrasjonen skal
bevare alle gamle felt, relasjoner, tidsstempler og stamps; null nye
publiseringsrader. Tester dekker primærunikhet, normaliserte duplikater,
to aktører med ulike titler/kanalvalg og negativ person-/scopebinding.

PR-/review-/CI-/stagingbevis og videre B/C-leveranser tilføyes etter faktisk
utføring. Ingen stagingpåstand følger av lokal schema-/testkjøring.
Kode-rollback beholder additivt schema og private kildeplaner. Ingen reverse,
datareset eller live restore inngår. Restoretest skjer isolert.
