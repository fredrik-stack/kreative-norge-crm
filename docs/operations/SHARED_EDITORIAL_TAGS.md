# Shared editorial tags – inaktiv grunnmur

## Eierbeslutning og leveransegrense – 2026-11-28

ADR-011 §7/§10: alle 62 vanlige Tag-kilder i inventaret 15.11.2026 er godkjent
som Shared editorial. Fire eksplisitte kildegrupper gir 58 begreper; Sami og
Sápmi er separate. Eksisterende InternalTag er private, med uendrede rader og
koblinger. Godkjenningen er ikke en data-applyplan eller aktivering.

0042 oppretter bare seks tomme tabeller: SharedEditorialTag,
SharedOrganizationTag, SharedPersonTag, LegacyEditorialTagMapping,
EditorialTagMappingBatch og EditorialTagAudit. Ingen kilder kopieres av
migrasjonen. PK-er/legacyrader, notater, tags, bilder og øvrig data består.
Nye tabeller er ikke registrert i Admin eller eksisterende serializers/API.
Historikk/vokabular er immutable i ORM og SQL; FK/unique/domain-triggere verner
koblinger og kildeproveniens. Revers stoppes når noe av den nye tilstanden finnes.
Kode-rollback beholder additive tabeller/data/historikk, uten schema-reverse.

## Framtidige tjenestekontrakter

`SHARED_EDITORIAL_TAGS_ENABLED=False` som default og i eksempelkonfigurasjon.
Tjenestene krever også SHARING_ACCESS_ENABLED. Ingen aktive legacykall bruker
dem, og ingen frontend/rute kobles om. Begge taggtypers eksisterende visning,
søk/filtre, grønn eller gulgrønn merking og opprettelse/redigering består.
Framtidig UI bruker eksplisitt typevalg og eksisterende Editor-design.

`crm.services.shared_editorial_tags` gir:

- `read_catalog`: gjeldende agreement + aktivt medlemskap/domain og SHARED_MATCH.
- `create_shared_tag`: egen CREATE_SHARED_TAG-capability for eksplisitte
  redigererroller, samme domain/akseptkrav. Ingen assignment trengs for et
  vokabularbegrep. Eksakt navn gjenbrukes idempotent; slugkollisjon får suffiks,
  aldri automatisk sammenslåing av andre navn. Begrepsidentitet endres ikke.
- `read_profile_tags` / `read_internal_catalog`: READ_PRIVATE_OVERLAY med eksakt
  assignment/tenant/domain. Reader får ikke skriverettigheter. DTO-er har
  `kind=shared_editorial` eller `kind=internal`; type+ID er identiteten i UI.
- `get_revision` / `replace_tags`: expected opaque token, atomisk reautorisering,
  handlingstilpasset capability og minimal audit. Shared-endringer krever
  EDIT_SHARED_CORE, eller separat EDIT_PUBLISHED_CORE for publisert aktør.
  Private endringer krever WRITE_PRIVATE_OVERLAY og berører bare egen tenant.
  Tokenet dekker shared/egne private relasjoner, legacytaggtilstand og core-stamp.
  Ingen rå private navn/notater/kontaktdata i EditorialTagAudit.
- `public_shared_tags`: ren framtidig projeksjon av SharedEditorialTag på
  publisert Organization i eksakt domain, uten private/legacy-fallbacks.
  Den leser siste publiseringsvalg, feiler lukket ved legacydrift og brukes
  ikke av dagens PUBLIC. Den innfører ingen ny personpublisering.

Første feltkontrakt er opprettelse og valg/fjerning av taggkoblinger; ingen
shared-vokabular-rename-UI eller generell administratorplattform er levert.
Caller binder user_id fra autentisering og tenant/domain fra betrodd ruting;
klientpayload er aldri autorisasjonskontekst. Ingen grupper/staff/superuser gir shared grant. Domain-/user-/membership-/
profile-/assignmentlås og en siste SQL-klokkekontroll mot gjeldende agreement
holder autorisasjon, relasjonsendring og audit innen samme atomiske grense.
Auditfeil ruller tilbake. Databaseresponsfeil krever read-back, ingen blind retry.
Taggtabeller låses kort i felles orden; ingen nettverks-/provider-I/O i write.

## Operatørens private godkjenningsmanifest

Kildelisten ligger utenfor Git: `approval_reference`, eksakt domain og tenant-
identitet samt `sources` med id/tenant_id/name/slug/target. `target` er eksplisitt
begrepsnøkkel, ikke en navnegjetting. Bare kilder med identiske navn/slugs kan
ha samme godkjente målnøkkel. Alle andre beholder separat identitet. Ingen
trimming, normalisering, sletting eller flytting av legacydata. Ubrukte tags
bevares. Eksisterende InternalTag er aldri kilder eller shared-mål.

Source metadata, nåværende aktør-/personkoblinger og profile-domain må stemme.
Endrede/slettede godkjente kilder blokkerer planen. Nye tags i domain rapporteres
separat, utelates og klassifiseres ikke. Eksakte target-navn/slugs kan gjenbrukes;
andre navne-/slugkollisjoner blokkerer. Tidligere mappede kilder krever original
batch/read-back, ikke ny blind kopiering. Mapperen oppretter ingen assignments
eller domainbindinger. Profile-PK-er beholdes; felles relasjoner er unik union.

## Dry-run, apply og read-back

Minste private manifestform (bare syntetisk eksempel):

```json
{"approval_reference":"synthetic-owner-decision",
 "domain":{"id":1,"slug":"synthetic","name":"Synthetic"},
 "tenants":[{"id":1,"slug":"synthetic-tenant","name":"Synthetic tenant"}],
 "sources":[{"id":1,"tenant_id":1,"name":"Synthetic genre","slug":"synthetic-genre","target":"genre-1"}]}
```

Standard er READ ONLY / REPEATABLE READ:

```bash
python manage.py map_legacy_editorial_tags \
  --approval /private/operator/approved-tags.json \
  --environment staging --expected-database '<verified-postgresql-identity>' \
  --operator-id '<explicit-authorized-operator>' --code-baseline '<40-char-SHA>' \
  --plan-path /private/operator/tag-plan.json
```

Før 0042 er planen `READY_PENDING_SCHEMA` når kildene stemmer. Den kan kjøres
med source-pinnet modul i isolert, skrivebeskyttet operatørprosess uten API-deploy.
Delvis schema stopper. Dette tekniske førbeviset kan aldri brukes som senere
applyplan: etter schema kreves fersk READY-plan på riktig database/kode/scope.

Senere, separat autorisert apply bruker samme context/approval og
`--apply --expected-digest '<fresh-plan-digest>' --batch-id '<unique-id>'
--receipt-path /private/operator/tag-receipt.json` uten --plan-path. Den tar
READ COMMITTED, 5s lock/30s statement timeout, låser relevante tagg-/scope-
tabeller, replanlegger etter venting og avviser stale plan. Alle inserts,
kildeproveniens og COMMITTED_VERIFIED-kvittering er én transaksjon. Ingen
PREPARED-rad committes alene. Legacy/private data kontrolleres uendret.

Ved tapt svar: `--read-batch --environment ... --expected-database ...
--operator-id ... --batch-id ...`, eventuelt privat --receipt-path. Samme batch
med annet request-digest avvises. Eksakt replay returnerer varig commitbevis
og sammenligner kilder/mål; det utfører aldri nye inserts. Manglende batch er
ikke et retry-grant: verifiser identitet og lag ny plan før ny vurdering.
Planer/kvitteringer er no-clobber 0600 i operatøreid 0700-katalog utenfor Git.
CLI logger bare aggregater, blocker-koder og samlet digest, aldri profil-ID-er,
individuelle profilhashverdier, tagg-/notattekst eller databaseradfeil.

## Autoritetsovergang og levende redaksjonelle data

Legacy Tag/API/Editor/Admin/import og direkte ORM/SQL er fortsatt autoritative.
Et kopiert shared snapshot er ikke løpende synkronisering. Senere legacyendringer
rapporteres av read-back som drift. Shared profile-writes/projeksjon avviser
kopiert baseline som ikke lenger stemmer; replay gjenoppliver ikke slettede
legacykoblinger. Dette er ikke en revisjon/audit av alle gamle writes.

Før shared-writer aktiveres må legacy taggskrivere samlet overføres eller sperres:
TagViewSet, Organization/Person.tag_ids, Admin/M2M, import commit og direkte
ORM/SQL. Importens eksisterende tagg-/AI-katalog må følge godkjent scope.
Ingen gjensidig automatisk dual-write er innført. Eventuell re-konsiliering av
kopiert tilstand krever eksplisitt fersk plan og eget mandat; historisk union
kan ikke bli dagens autoritative relasjonssett uten kontroll.

Dagens PUBLIC-liste/detail/alias/HTML/søk/taggfiltre bruker fortsatt legacy-
kompatibiliteten. Full PUBLIC-target-cutover krever separat godkjent port og
samlet overgang til bare godkjente SharedEditorialTag. Private/unmapped tags
skal ikke slippe gjennom fallback eller rollback. Canonical writer, shared,
strict-tenant og private overlays aktiveres ikke av denne leveransen.

Neste stagingetappe bruker eksplisitt MigrationExecutor for bare0042, uten
generell migrate/post_migrate/contenttype- eller permissionseed. Separat
schema-/API-leveranse med backup/fullverify/isolert
restore og tomme nye tabeller, deretter fersk dry-run. Reell mapping-apply og
writer-/PUBLIC-aktivering er egne fullmakter. Prosjekteiers redigering kan
fortsette; bare eventuelle framtidige låse-/applyvinduer varsles særskilt.


## Datert verifikasjon – 2026-11-28

Fersk READ ONLY / REPEATABLE READ-plan på verifisert stagingdatabase kl.
17:38 UTC: `READY_PENDING_SCHEMA`, 0 writes, ingen blocker-koder. 62/62 eksakte
kilde-ID/tenant/navn/slug stemte med godkjenningen, ingen nye kilder; 58 mål,
77 aktørkoblinger og 26 personkoblinger. Eksakte nåværende koblingssett og
private integritetsfingerprints ligger bare i den private planen utenfor Git.
Like historiske antall beviser ikke at alle koblinger er historisk identiske.

Source-pinnet modul fra `221d977f284b125c470088920b234a12979bda06`,
SHA-256 `97b4def3047368ccb3dc0b1f122561f15f0d27c4919be5ccf30193e065c27857`.
Samlet plandigest `afb3f5ca3fc3b3e900ffd9409b528ec9fa054023a3802c3e54664898dff6eae9`.
Dette er teknisk før-schema-evidens, ikke en senere godkjent skriveplan.
Modulen ble kjørt i isolert operatørprosess uten deploy, schema-/data-apply,
flaggoverstyring eller endring av eksisterende API-/frontendruntime.

Lokal, isolert PostgreSQL 16: full backend 818 grønne; etter siste avgrensede
servicekontroll 17 målrettede tester grønne. Frontend `ci:check`: 90 tester,
TypeScript og build grønne. Syntetiske bevis dekker 62→58, tapsfri union,
private navnekollisjoner, scope, samtidighet/stale, lock timeout, rollback,
tapt commit-svar/read-back/replay, audit og fortsatt legacy-/PUBLIC-kontrakt.
Separat review og siste head-/main-CI dokumenteres i leveransens GitHub-PR.
