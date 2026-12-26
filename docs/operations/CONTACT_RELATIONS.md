# Fase 6B – kontakter, relasjoner og Editor

**Videreføring 6C – 2026-11-29:** Stedskjerne og tekstlig stedsprojeksjon er nå
implementert separat. Kontaktpreview følger også den godkjente stedskontrakten,
inkludert marker-/flagrollback. Denne runbookens6B-baseline er historisk;
[gjeldende stedskontrakt og faktisk status](STRUCTURED_PLACES.md) gjelder6C.

**Gjeldende status:** Teknisk stagingverifisert, alle ni gater av. Reell mapping/cutover er ikke utført. Se [samlet sluttbevis](#samlet-teknisk-stagingverifisering--2026-11-29); de daterte delstatusene nedenfor viser leveranseforløpet.


## Offentlig rolle ved overgang

En kobling uten rolle skal fortsatt gi et personsvar uten feltet `role`.
Sammenlign både tom streng og manglende rolle ved kontroll av gammel og ny
offentlig visning. En utfylt rolle skal bare vises på riktig kobling.
`crm.test_contact_public` kontrollerer svarene fra detaljendepunktet.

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
offentlige kanalforekomster og 80 tittelforekomster.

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

## B – inaktiv atomisk eksisterende-person-kontrakt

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
read-back-endepunkt. Klienten velger aktør-ID eksplisitt; autentisert bruker og tenant/domain/assignment autoriseres server-side.
Alle svar er private/no-store. Første lokale kontraktverifikasjon hadde9 syntetiske PG16-writertester. Den
samlede B/C-leveransen og senere validering er dokumentert nedenfor.

Lokalt brukes separat PostgreSQL16 med bare syntetiske data. Migrasjonen skal
bevare alle gamle felt, relasjoner, tidsstempler og stamps; null nye
publiseringsrader. Tester dekker primærunikhet, normaliserte duplikater,
to aktører med ulike titler/kanalvalg og negativ person-/scopebinding.

Samlet review-/CI-/stagingbevis er dokumentert nedenfor. Lokal schema-/testkjøring alene gir ingen stagingpåstand.
Kode-rollback beholder additivt schema og private kildeplaner. Ingen reverse,
datareset eller live restore inngår. Restoretest skjer isolert.

## Historisk B-kodegrunnlag før samlet staging

[PR #141](https://github.com/fredrik-stack/kreative-norge-crm/pull/141) har separat
review/re-review til f5ee82b uten blokkere.14 målrettede og23 kombinerte kontakt-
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

Historisk lokal C-status før separat review:22 creation/writer/PUBLIC-tester består før
siste shadowtest. TypeScript/produksjonsbygg og 91 eksisterende frontendtester
består.27 faktiske Chromium-regresjoner består, inklusive kontaktreise1280/390
mot faktisk API/PostgreSQL16 uten datamocks. Ekstra transportfeiltest lar serveren
committe og dropper bare HTTP-svaret:én write/én receiptkontroll. Samtidig API-
endring gir stale med beholdt utkast. Siste isolerte livekjøring:3/3. Skjermbilder
er visuelt kontrollert og viser bare syntetiske data. READ ONLY-shadow og samlet
staging er ikke utført ennå; hele 6B er ikke ferdigmeldt.

## Normaliseringsreview fra den fangede private snapshoten

Den allerede fangede kontaktplanen ble også klassifisert gjennom fase4s
telefonadapter og e-postvalidering, uten ny databasekartlegging eller dataskriv.
Alle 224 kontaktkanaler fikk en gyldig sammenligningskandidat:0 normaliserte
duplikatgrupper per person/type og0 uavklarte identiteter. Kandidatene er bare
private reviewdata, ikke lagret i kontaktmodellen eller godkjent for apply.
Privat avledet plan er `/root/phase6b-contact-20261129/comparison-plan.json`,0600.
Original minimert kildeplan består. Ingen global personmerge, tittelkopi eller
publiseringskopi er foreslått automatisk. En senere apply krever ferskt grunnlag.


## Stagingfunn – legacy API-format før kontaktaktivering

Første kodepromotering etter0049–0051 ble kontrollert tilbakeført fordi optional
`role` med allow_null ga `role:null` også i gamle PUBLIC-personsvar. Ingen
kontaktverdi/publiseringsdata ble endret. Additivt schema ble beholdt og skal
ikke gjentas. Target har nå egen personserializer; legacyformatet er eksakt
bevart. En endepunktregresjon sammenligner hele people-payloaden for liste og
canonical detalj, inklusive at privat kanal er utelatt. Ny kode krever separat
review, grønn PR/main-CI og nytt kodevindu med schema 0051 som fersk baseline.


## Samlet teknisk stagingverifisering – 2026-11-29

**STAGING VERIFIED / fortsatt inaktiv.** API/frontend er
`efba394f7107ce80001cb02feeb8158b3ee33a2e`. Schema er0051,72 tabeller og tom restplan.
0049–0051 ble anvendt én gang i migreringsvinduet. Det siste kodevinduet brukte
fersk0051-baseline og utførte ingen migrering, reverse eller restore til live.

### PR-er, separat review og CI

| Leveranse | PR | Reviewet head | Merge | PR-CI / main-CI |
|---|---|---|---|---|
| A modell | [140](https://github.com/fredrik-stack/kreative-norge-crm/pull/140) | `20970062e8192f60e39147c071d76a4b8e787317` | `f3e8ab4d962895cf04de4cd826d1f360972d96c9` | 46263928671 / 46265140091 |
| B atomisk writer | [141](https://github.com/fredrik-stack/kreative-norge-crm/pull/141) | `f5ee82b5c7e352c5ff2979d962d6151eb91c9060` | `5a86a9d005411727a5bb6157ea73a6d5088a126d` | 46265005061 / 46266238037 |
| C oppretting/Editor/PUBLIC | [142](https://github.com/fredrik-stack/kreative-norge-crm/pull/142) | `7bd5a9218ac42959e48412ec62d361f92383bbc4` | `ad721dd264ab300b081ff1cecb2c4dfaca86c44e` | 46267208885 / 46268187177 |
| Legacyformatretting | [143](https://github.com/fredrik-stack/kreative-norge-crm/pull/143) | `583cf310e1c2fe4255480877caf751b57d28c363` | `efba394f7107ce80001cb02feeb8158b3ee33a2e` | 46270597001 / 46271760522 |

Alle er ordinært merget etter uavhengig skrivebeskyttet review uten gjenstående
blokkere og grønn PR-/main-CI 6/6 på faktisk head/merge. Sluttmerge har samme tre
som reviewet head. Backend- og UI-review omfatter scope, datavern, atomisitet,
ny-person-proveniens, SQL-dekning, stale/ukjent commit, resolver og asynkrone
UI-scope-/lagringsracer. Operatørens siste helpermanifest er separat reviewet,
bundet i [sanitert evidens](../status/evidence/phase6b-contacts-2026-11-29/checks.json).

### Tester og brukerreise

Lokal full PostgreSQL16-matrise før formatretting:944 tester OK, ett forventet
opt-in-skip;48 målrettede kontakt-/bildetester består. Formatrettingen har8
grønne kontakt-PUBLIC-tester, og siste PR/main-CI kjører hele945-testmatrisen.
Frontend93, TypeScript/produksjonsbygg og 28 Chromium-regresjoner består.
Frontend er uendret av formatrettingen.

Blant de 28 er tre faktiske nettleserreiser med API og isolert PostgreSQL16 uten
kontaktdata-mocks: desktop 1280, mobil 390 og transport-/samtidighetsfeil. Samme
person får flere kanaler og ulike titler/offentlige valg hos to aktører. Ved
servercommit med droppet HTTP-svar sees én PUT/én receipt; samtidig reell
API-endring gir stale med beholdt utkast. Skjermbildene er visuelt kontrollert.
Fixturekommandoen nekter alle DB-er utenom det syntetiske lokale testnavnet.
Dette er teknisk verifikasjon, ingen ny visuell eieraksept eller reell stagingwrite.

### Databevaring, backup og drift

Alle 69 gamle tabellers registrerte rader/felt, relasjoner, tidsstempler og
stamps er fingerprintkontrollert bevart gjennom migrering og kode-rollback.
Siste kodevindu bevarer alle 72 tabellers data og alle eksisterende
migreringsraders ID-er/applied-tidsstempler. De tre nye kontakttabellene er tomme;
comparison_key og ny rolle/tittel/domain på gamle kontakter/koblinger er NULL.
Legacy Person.email/phone/title og PersonContact.is_public er uendret.

Ferske pre/post-backups, fullverify med innholdsverifisering og isolert PG16-
restore består. Restore sjekker alle fangede tabellfingeravtrykk, migrasjoner,
kolonner, constraints, indekser, ikke-interne triggere og crm-funksjonskropper.
Dette dekker ikke alle sekvenstilstander, eiere, grants eller views. Kun den
beviste CHECK-representasjonen for literal varchar-arraycast til text normaliseres;
verdier, rekkefølge, øvrig SQL, navn/type/valideringsstatus sammenlignes fortsatt.
Ingen nye restorevolumer gjenstår. Installerte backup-/safetyverktøy er uendret.

Tre historiske URL-kolonner på500 tegn og to ekstra InternalTag-indekser ble
påvist i preflight og er eksplisitt bevart, jf.DATA_MODEL. Ingen utilsiktet
schemareparasjon inngår. DB-container, miljø/dependencies, media/static,
infrastruktur og hele safety-ledger er bevart, READY75. Gamle webassets er
beholdt sammen med ny bundle. Normale API-tjenester og tre aktive/enabled timere
er kontrollert; skrivepausen er avsluttet.

PUBLIC-API for122 publiserte aktører, representative canonical-/orgnr.-detaljer,
HTML/redirecter, negativ privat-/manglende-ID og seks bildevarianter består før/
etter. HTML sammenlignes etter intertag-whitespace-normalisering; taggshuffle
sorteres bare i operatørprosessen. Dette er ikke byteidentisk rå HTML. Eksisterende
Editor-/personlister/interne tags og bildepreview er autorisert READ ONLY-kontrollert,
og Brave er fortsatt bare for eier, uten providerkall. HTTPS bekrefter aktiv bundle.

Fire tidligere forsøk er bevart privat:1) planleserens app/app_label-feil før
API-stans/migrering;2) pre-restore stoppet på semantisk identiske CHECK-casts,
uten migrering;3) schema ble committet én gang, men PUBLIC-feltet role:null
stoppet kodegodkjenning. Gammel kode ble tilbakeført og data verifisert bevart,
med schema 0051 beholdt.4) Det første rettede kodevinduet stoppet på fire
AppleDouble-metadatafiler i webimaget; alle tilsiktede assets var eksakte.
Kode-rollback bevarte alle 72tabeller/schema/migreringsrader. Metadatafri
pakking og kontroll av eksakt bundlefilsett ble separat reviewet før siste
vindu; HTTPS-leserens lokale outputsti ble samtidig rettet uten runtimeeffekt. Smale rettinger fikk separat review; faktisk isolert
restore og faktisk readonly PUBLIC-sammenligning besto før siste vindu.

### Offentlig før/etter og privat shadow

Fersk READ ONLY-shadow: **SHADOW_DIFFERENT_MAPPING_REQUIRED**, writes 0.
På 122 publiserte aktører har legacy 169
personforekomster, 187 kanaler og 80 titler;
umappet target har 0/0/0.
114 aktører har forventet forskjell,
0 nye og 187 fjernede
kanalforekomster i den hypotetiske targeten. Dagens aktive PUBLIC-API er uendret.
Targettomhet er forventet fordi ingen reell mapping er godkjent eller anvendt;
diff er uttrykkelig ikke cutovergodkjenning. Ingen privat kanal er publisert.
Detaljdiffen ligger 0600 utenfor Git i operatørens private stagingkatalog.

### Fortsatt deaktivert og presise eierporter

Alle ni effektive/varige gater er av: de sju 6A-gatene og
CONTACT_WRITER_ENABLED/CONTACT_PUBLIC_PROJECTION_ENABLED. Ingen reelle
medlemskap, avtaler/aksepter/fullmakter, authoritymarker, receipts, homes,
notatoverlays eller nye audits er etablert. Det finnes ingen applyrute for
kontaktmapping i denne leveransen. Aktiv legacy fungerer videre.

Før reell kontaktomlegging må prosjekteier godkjenne en fersk privat mapping:
rolle/tittel for hver konkret aktør–person-kobling (ikke automatisk global kopi),
aktiv/publisert personstatus og eksakte offentlige kanal-ID-er per kobling.
Sammenligningskandidater/canonical kantbinding må inngå i samme godkjente
kildedigest. Kontroller offentlig før/etter-diff uten utilsiktede private verdier.
Før faktisk API-cutover avklares kompatibilitet/versjonering etter ADR-005 punkt 8;
det uavklarte valget blokkerer ikke inaktiv teknisk6B. Deretter kreves uttrykkelig apply-/aktiveringsmandat og de eksisterende 6A-portene
for medlemskap, avtale, tilgang og drift; dette opprettes ikke som bivirkning.
Den daterte 224-kanalplanen er gyldig reviewbevis, ikke fremtidig applygrunnlag.

Kontaktkjernen er teknisk klar som grunnlag for 6C innen vedtatt rekkefølge.
6C, Import2.0, kart, eksport og produksjon er ikke implementert i dette mandatet.
Reell aktivering er ikke lukket; full ADR-005 omfatter fortsatt senere eksport
og fysisk legacyfeltdropp. Dokumentasjonsmerge gir ingen ny stagingdeploy.

## Aktørtitler før 6B-overgangen, 26. desember 2026

Implementeringen i denne endringen er lokalt kontrollert. Den overstyrer
tidligere omtale av global tittel i den eldre visningen. Den gjør ingen
endringer i eksisterende data, godkjenninger, kanalvalg eller myndighet.

- Personer grupperer rolle og tittel under hver aktør. Søk, aktørkort,
  kontaktliste og forhåndsvisning bruker samme kobling.
- Ny kontaktperson fra aktør og ny kobling får tittel og rolle på
  `OrganizationPerson`. Et tomt felt lagres som tom tekst. En eldre
  kobling med NULL i tittel og uten delt domene beholder tidligere
  visning av `Person.title` frem til eksplisitt endring eller omlegging.
  Tittelen kopieres aldri automatisk. Kun eldre, frittstående personer
  kan fortsatt motta en global tittel via det gamle API-et.
- Eldre person-PATCH mottar `relation_changes` med koblings-ID, aktør-ID,
  `previous_title`, `previous_role`, minst én av `title` og `role` og
  `confirmed_public`. Kontor, person og forventede tidligere verdier
  kontrolleres under lås. Endring på en offentlig synlig kobling krever
  aktiv bekreftelse. Profilen og alle tittelendringer i dette kallet
  lagres samlet. Kontaktverdier har fortsatt sine egne kall.
- Direkte PATCH av kobling kan endre status og publiseringsvalg.
  Flytting til en annen person eller aktør avvises. Administrasjonen
  skal heller ikke flytte titler. Eldre import lagrer tittelen på valgt
  aktørkobling. En tom kilde overskriver ingen eksisterende tittel.
  En endring for en allerede tilknyttet person krever angitt aktør.
- Eldre PUBLIC viser tittel og eventuell rolle for akkurat denne aktøren.
  Kanalene følger gammel publiseringsregel frem til 6B, der bare
  eksplisitte valg per kobling og kanal gjelder. 6B leser egne
  koblingsverdier uten global reserveverdi. Kjør ny privat inventering
  før godkjenning. Kildesjekksummen omfatter nå rolle og tittel.

Kontrollert med PostgreSQL 16 og fiktive profiler. Testene omfatter
ulike titler hos to aktører, tom tittel, offentlig bekreftelse, utdatert
grunnlag, lesetilgang, annet kontor og separat HTML/API. Playwright
kontrollerer søk, kort, redigering og gjenåpning på 1366 og 390 piksler.
Staging krever egen kontroll av godkjent koblingsplan.


## Kanalrekkefølge i offentlig visning

HTML viser først e-post og så telefon. Primærkanalen vises først innen
typen, deretter i stigende ID-rekkefølge. API-et beholder databasens
sortering på type og verdi. Forhåndsvisning av API-verdier bruker samme
sortering også når to adresser med ulik tegnsetting eller bokstavstørrelse
ennå ikke er lagret. Begge visninger bruker bare kanalene som er valgt
på den aktive personkoblingen. Kontroller dette med
`crm.test_public_channel_order` og sammenlign både HTML og API ved overgang.

## Eierbeslutning 26. desember 2026 om offentlig sortering

Ved overgangen til delt kontaktvisning godkjenner eier alfabetisk
rekkefølge på personkort som eneste unntak fra uendret offentlig innhold.
Bruk det viste navnet fra start, med fornavn før etternavn. Bruk PostgreSQL
med norsk ICU-sortering `nb-x-icu` og person-ID som stabil sekundærnøkkel.
Bevar tegnene i navnene. Testene omfatter også Æ, Ø, Å, samiske og andre
internasjonale tegn, to like fornavn og to like viste navn.

På staging brukte databasen engelsk standard før byttet. Lesekontroll på
123 sider før endringen fant 43 med flere personer. Norsk sortering avviker
fra gammel HTML på 30 av disse. Samtlige 181 personkort har samme rekkefølge
som i daværende API også ved norsk sortering. Bevar kanalvisningene beskrevet
ovenfor. Verifiser alle 123 sider før og etter, inkludert kobling, tittel,
offentlige kontaktvalg, lenker og rekkefølge per kontakttype.

Kontroller i PostgreSQL 16 at `nb-x-icu` finnes med korrekt versjon før
aktivering. Et tidligere helt tomt kontaktfelt kan fortsatt stå tomt uten
ny hjelpetekst. `PUBLIC_BLANK_CONTACT_LISTS` tar i så fall en privat JSON-liste
med par av delingsdomene og aktør-ID, for eksempel `[[8,12]]` for fiktive data.
Verdien påvirker bare hjelpeteksten ved null publiserte kort. Den kan aldri
velge eller sortere en kobling. Ikke avled dette valget fra skjulte koblinger.
