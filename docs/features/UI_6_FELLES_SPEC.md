# UI-6-FELLES – felles utforming av eksisterende Editor-flater

## Desember 2026 – lokal utvidelse av ordinær Editor

[Arbeidsflyt, bevis og avgrensning](../operations/EDITOR_CARD_AND_REGISTRY.md)
beskriver aktørkort fra Personer, intern tagg i hovedsøket, navigasjonsvern,
kontaktrekkefølge, grønn profil og manuelt BRREG-oppslag. Avgrensningen til
«Søk tag» i novemberhistorikken gjelder den daværende leveransen.


## Inaktiv managed 6A-profilreise – leveranse D1 2026-11-29

Eksisterende Editor-shell, kontorvalg, Field, ProfileThumbnail, typed grønne og
#C8FA00-interne tags og navigasjonsmodal gjenbrukes. Med senere authority og alle
nødvendige porter kan aktør/person liste/søk vise canonical core og bare egne
notater/interne tags; detalj har én atomisk Lagre profil med stale-/commitbevis.
Publisert core/shared-endring krever global bekreftelse. Urørt blankt notat
bevarer NULL/absent; tømming og eksplisitt Fjern notat er forskjellige handlinger.
Ukjent svar leses tilbake, aldri blindt gjentatt. Ustøttede gamle felter bevares,
men er ikke nye managed writers. Ingen endring av aktiv legacybilde-/Braveflyt.
Faktisk desktop1280/mobil390 Chromium har verifisert aktør/person save/reopen,
privat farge, lost reply, stale-utkast og navigasjonsvern. Ingen reell brukerreise
eller gate er aktivert. [Kontrakt](../operations/TENANT_NOTE_OVERLAYS.md#leveranse-d1--inaktiv-samlet-profil-notatwriter-2026-11-29).

## Inaktiv typeskilt taggreise – 6A B

Etter en senere godkjent autoritetsovergang bruker eksisterende aktør-/personform
felles og interne tags med eksplisitt typevalg, typeskilt søk og grønn/#C8FA00
identitet. Hovedknappen lagrer taggutkastet; navigasjonsvernet omfatter utkast og
pågående lagring. Usikkert commitutfall krever read-back, uten automatisk retry.
Uten domainmarkør brukes dagens legacyform. Managed core-/publiserings-/bilde-
flyter er fortsatt lukket ved B-grensen og ferdigstilles i C/D før aktivering.
[Serverkontrakt](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--inaktiv-editor-reise-og-autoritetsgrense-2026-11-28).


**Faktisk staging:** PR #128 / `ed6a155b1da81814dc0582f2611552198a43faef`, API og
frontend, kun0043/tom restplan er verifisert etter grønne PR/main-CI og separat
review. Authority/audit tomme, seks gater av; alle gamle data og bilde-/safety-
kontrakter bevart. Ingen aktivering. [Sanitert evidens og bevisgrenser](../operations/SHARED_EDITORIAL_TAGS.md#leveranse-b--teknisk-stagingverifisert-fortsatt-inaktiv-2026-11-28).

## Interne tags i «Søk tag» – 2026-11-15

Eierbestilt retting: eksisterende «Søk tag» i aktør-/personoversikten foreslår
og filtrerer både vanlige og interne tags. Begge får navngitt type; intern
merking bruker #C8FA00/#000, vanlig tag beholder sin grønnfarge. Valg bindes
til type+ID, ikke slug/navn, så like navn/slugs/numeriske ID-er ikke blandes.
Entydig eksakt navn kan velges ved skriving; flere like navn krever eksplisitt
valg av merket forslag. Delvis tekst foreslår som før, maks åtte synlige.
Forslag kan velges med mus/tastatur og åpnes igjen ved tekstendring. Reset
og Musikkontorbytte tømmer taggvalg og tekst; filteroppsummering viser navn og
type fremfor interne ID-tokens. Vanlige kategori-/tekstfilter virker som før.

Private katalogforslag hentes gjennom eksisterende tenantautoriserte GET
`internal-tags/`, uavhengig av ordinær Editor-innlasting. Brukte interne tags
fra allerede autoriserte, innlastede profiler supplerer katalogen, også ved
katalogfeil og etter profilredigering. Ingen nye serverrettigheter eller gate.
Forslag bindes til eksakt tenant; gammel respons avvises etter tenantbytte.
Filteret vurderer bare profilens tilsvarende tags/internal_tags. Personoversiktens
inngang uten søk og eksisterende empty/no-match-tilstander består. Ingen nye
writes, lagring av søk, PUBLIC-data, Brave-query, import/matching/AI eller schema.
Generelt fritekstsøk er uendret; denne leveransen gjelder «Søk tag».
Automatiske eksaktvalg vurderes på nytt når katalog/profilforslag endres; et
senere navnesammenfall tømmer automatisk valg, mens eksplisitt mus/tastaturvalg
beholdes. Valgfri katalog-403 håndteres lokalt som tilgangsavslag, ikke utløpt
Editor-session; ApiError/403 beholdes, og 401 samt øvrige lesende403 har
uendret auth-feilflyt. Dermed beholdes utkast/ny tenant ved sen gammel403.
Tre API-client-regresjoner dekker disse 403-/401-grensene; to ekstra async-
browsercases dekker automatisk mot eksplisitt valg ved sen navnekollisjon,
og en case bekrefter utkastbevaring. Ingen serverrettighet endres.

Lokal frontend 90/TypeScript/bygg og åtte syntetiske Chromium-regresjoner er
grønne: begge profiltyper ved kolliderende navn/slugs/ID-er, unik tekst, muse-/
tastaturvalg, ubrukte katalogtags, nullstilling uten writes, forsinket katalog
under tenantbytte og profilbaserte forslag ved katalogfeil. [PR #121](https://github.com/fredrik-stack/kreative-norge-crm/pull/121) er nå
teknisk stagingverifisert frontend-only fra `4d2740043c73ed1b560876585ebdb5ce743891d3`.
Separat review/re-review gjelder base `98cd0a968e731c1f51c0f5cf51fe98f4f6839893` /
head `2259d2f6848004d1ddacd9e5ceee9dcdb77a6fbd`, uten gjenværende blokkere.
[PR-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43727898450)
og [main-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43728637552)
er SUCCESS 6/6. De to async-funnene er rettet og dekket av de målrettede testene;
API-client403/401/øvrig403 inngår i 90 frontendtester. Backend 792 er grønn i CI.
Separat operatørreview med eksakte helperSHAer er lagret i PR-en.

Bare web er erstattet, fra kilde-/tree-/manifest-/revisjonsbundet merge, uten
ny dependencyinstallasjon. Faktiske HTTPS-indexreferanser og JS/CSS-bytes/MIME
er kontrollert. API forblir `b63b7e486c8c2d39c053d5eecd7606f1814204da` i samme container;
DB-container, dependencies, miljø, mounts, nginx/Caddy/hostbridge og operative
filer er uendret. Ingen migrate/collectstatic/schema-apply eller datareparasjon.

Fersk baseline etter varslet eierpause bekrefter alle 56 tabellers rader,
relasjoner, notater/tags/interne koblinger, tidsstempler, canonical stamps og
hele migrasjonshistorikken identiske; restplan tom/schema 0041. Registrerte
kolonnetyper/null/default/tegnlengde, constraintdefinisjoner/validering, trigger-
definisjoner/aktivitet og `crm_%`-funksjonskropper er uendret. Dette er ikke et
komplett fingeravtrykk av alle PostgreSQL-egenskaper. Private råmanifester og
radfingeravtrykk beholdes utenfor Git; daterte tall er ikke senere applyautoritet.

READ ONLY mot verifisert database og eksisterende operatør bekrefter private
katalog-GET for 7 tenants/8 tags, med eksakt tenantinnhold/no-store og
anonym/no-role-403. Ingen nye brukere/sessions/grants eller profiltestwrites.
Autentisert API/session/Admin/PUBLIC og readonly MembershipAdmin er bevart.
Media/static, PUBLIC-katalog/eksisterende bildebytes og hele ledger/deny-state er
identiske, READY71→71. Fem gater er effektivt/varig av; Brave-binding bevares.
Ingen providerquery, import/shared matching, note-copy, canonical eller delt tilgang.

Pre/post-backup/fullverify og isolert PostgreSQL16-restore er bundet til hvert
eksakte Borg-arkivID/dumpSHA, inkludert historiske private tags. Ingen live restore,
prune/compact, nye restorevolumer eller endrede backupmoduler. Timerne er normale
og redigeringspausen opphevet. Rollback er kun web/kode, med data/media og nyere
deny-state beholdt. Lokal syntetisk browserverifikasjon beviser taggvalg/filter;
skrivebeskyttet stagingkontroll og bundlebevis er ikke ny visuell eieraksept.

[Sanitert stagingevidens](../status/evidence/editor-internal-tag-search-2026-11-15/staging-evidence.json)
og [HTTPS-bundle](../status/evidence/editor-internal-tag-search-2026-11-15/https.json).
Faktisk leveransestatus følger [prosjektstatus](../status/PROJECT_STATUS_CURRENT.md).
Ingen neste fase startet; dokumentasjonsmerge utløser ingen deploy.


## Kategorisammendrag i profil – 2026-11-15

Oppsummeringen i aktørens og personens «Kategorisering og tags» viser navnene
på valgte hovedkategorier og underkategorier, deretter «Tags: …» og «Interne
tags: …» når disse har innhold. Samme formatter brukes i begge Editor-ruter.
Den bruker gjeldende utkast og allerede innlastet taksonomi; eksisterende
hydrering av hovedkategori fra underkategori beholdes. Ingen ny fetch,
autosave, normalisering eller endring av payload/lagrede verdier. Tommelding:
«Ingen kategorier eller tags valgt». Oppsummeringen oppdateres også mens
seksjonen er lukket. Interne navn blir kun i eksisterende private Editorflate.

Lokal frontend87/TypeScript/bygg og to syntetiske Chromium-regresjoner er
grønne. Begge ruter testes med innlastet underkategori, begge taggtyper,
endring av hovedkategori (som tømmer underkategori), endring av tagger og
tømming. Ingen profilwrite skal utløses av oppsummeringen. Ingen backend-,
API-, database-, PUBLIC- eller featureflaggendring. [PR #119](https://github.com/fredrik-stack/kreative-norge-crm/pull/119) er nå
stagingverifisert frontend-only fra `797f69acb059a4aaa85168f5f0850a618ee4ae23` etter
separat review på base `b8cc154d978791edd2d8e224ec80dc84db2ad099` / head `8fba251fe05a0668fac48c04460364cadcbf3e58`,
[PR-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43716906208)
og [main-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/43717431629),
begge SUCCESS 6/6. Separat operatørreview er lagret med helperSHAer i PR-en.
Frontendens faktiske mergekilde/revisjon/manifest og HTTPS-JS/CSS-bytes/MIME er
verifisert. API forblir `b63b7e486c8c2d39c053d5eecd7606f1814204da` med samme container;
DB-container, dependencies, miljø, nginx/Caddy/bridge og operative filer består.
Ingen migrate, collectstatic, dependencyinstallasjon eller schema-/data-apply.

Fersk bevaringsbaseline etter varslet eierpause bekrefter alle 56 tabellers
rader, relasjoner, notater/tags/interne koblinger, timestamps og canonical stamps
identiske. Også hele migrasjonshistorikken og restplanen (tom/schema 0041) er
uendret. Registrerte kolonneegenskaper (type/null/default/tegnlengde), constraints
(definisjon/validering), triggere (definisjon/aktivitet) og `crm_%`-funksjonskropper
er identiske. Dette er ikke et komplett fingeravtrykk av alle PostgreSQL-egenskaper.
Media/static, PUBLIC-katalog/eksisterende bildebytes og ledger/denyhistorikk er
uendret; READY71→71. Fem gater er effektivt/varig av; Brave kun eier. Aktive
API/session/Admin/PUBLIC-leseruter og MembershipAdmin readonly er kontrollert.
Ingen reelle profil-/bilde-/taggtestwrites, providerqueries, medlemskap/aksepter,
notatkopiering eller aktivering. Gjeldende datatall er daterte kontrollbevis.

Pre/post-backup med fullverify og isolert PostgreSQL16-restore er bundet til
hvert eksakte arkivID/dumpSHA, inkludert historiske interne tags. Ingen live
restore, prune/compact, etterlatte restorevolumer eller endrede backupmoduler.
Timerne er normale og skrivepausen opphevet. Rollback gjelder kun web/kode og
beholder dagens database, media og nyere safety/deny-state.

[Sanitert stagingevidens](../status/evidence/profile-classification-summary-2026-11-15/staging-evidence.json)
og [HTTPS-bundle](../status/evidence/profile-classification-summary-2026-11-15/https.json).
Private råmanifester og radfingeravtrykk beholdes utenfor Git. Klassifiserings-
visning/utkast er lokalt browsertestet syntetisk; read-only stagingbevis er ikke
ny visuell eieraksept. Ingen neste fase startet; dokumentasjonsmerge deployes ikke.
Faktisk leveransestatus følger [prosjektstatus](../status/PROJECT_STATUS_CURRENT.md).



**Eieravklart2026-11-15:** Historisk separat lagrede interne tags gjeninnføres
under kategorisering på aktør/person med `#C8FA00` og svart `#000`. Vanlige
legacytags forblir grønne og omklassifiseres ikke. Dette er restaurert legacy-
Editorfunksjon med dagens tilgang, ikke shared-aktivering. [Kontrakt/status](../architecture/SECURITY_AND_ROLES.md#editor-bilder-og-historiske-interne-tags--2026-11-15).
Eldre «kun framtidig»-føring nedenfor er overstyrt bare for denne restaureringen.


**Gjeldende eierføring 2026-10-24:** §9 overstyrer motstridende anbefalinger i §§3–8. Ny kompakt Editor er implementert på leveransebranch, med visuell beslutning før merge. Ingen ny staging-/eieraksept er registrert.

**Historisk status før ny bestilling:** §§3–7 er anbefalt mål. Første avgrensede kodepakke i §8 er merget og teknisk stagingverifisert på frontendkilde `3ede68f`; [datert evidens](../status/STAGING_UI_6_PROFILE_ACTIONS_2026-10-24.md). Visuell eieraksept er ikke mottatt.
**Baseline:** `00ac0d9fcc78656ca1144baf893beb65e003c8d1` etter PR #87.

## 1. Mandat, bevis og avgrensning

Opprinnelig spesifikasjonsmandat (historisk) autoriserte konkretisering, lagring, én dokumentasjons-PR,
faktisk separat skrivebeskyttet review, retting, ordinær merge og grønn main-CI.
Den opprinnelige spesifikasjonsleveransen endret ingen applikasjonskode/data/flagg
og utførte ingen browser/staging/deploy. Ny uttrykkelig kode-/stagingbestilling
og valgt resetretting er avgrenset i §8. Øvrige anbefalinger er ikke bestilt.

**Videreført godkjent retning (G):** [samlet ferdigstillingsplan U1–U6/U16](../status/EDITOR_PUBLIC_UI_COMPLETION_PLAN_2026-10-24.md),
[roadmapens godkjente forsider](../status/ROADMAP.md#fase-1--verifiser-staging--og-frontend-baseline),
[Editor](../architecture/EDITOR.md), [PUBLIC](../architecture/PUBLIC.md),
[ADR-005](../decisions/ADR-005-CONTACT_ARCHITECTURE.md),
[ADR-011](../decisions/ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md) og
[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md).

[Frontendbaselinen 2026-07-29](../status/FRONTEND_BASELINE_2026-07-29.md) og
[fase-4-eiergodkjenningen 2026-08-29](../status/PHASE_4_OWNER_APPROVAL_2026-08-29.md)
er historiske, avgrensede bevis; de er ikke ferske observasjoner av disse
forslagene. **N** nedenfor betyr ny anbefaling, **Å** et senere beslutningsbehov.
**K** betyr faktisk kontrollert kode, uten ny runtime-/visuell verifikasjon.
Anbefalte mål i §§3–6 utenfor den uttrykkelig bestilte førstepakken krever senere avgrenset bestilling.

6A → 6B → 6C → Import 2.0 består. Godkjent import-UX v6 rev.4/O-24 og 5E
endres ikke; ingen full mobilimport eller ny brukertestrunde. Begge Google
Maps-aktørkart er fortsatt v1 i KART-V1, uten å blokkere kjerneimporten.

## 2. Eksisterende komponenter og avgrenset gjenbruk

| Kilde / K i dagens kode | Gjenbruk / N-tilpasning / konkret mangel | U-rad og leveranse |
| --- | --- | --- |
| [App.tsx](../../frontend/src/App.tsx): shell/hero, tenantvelger, top-nav, søk/filter og session | Behold ruter, autentisering, komponentstruktur og eksisterende meny. N: kompakter kontekstområdet og gjør profilens retur/aktiv seksjon tydelig; ikke ny global sidebar | U1–U3 / UI-6-NAV, OVERSIKT, PROFIL |
| [styles.css](../../frontend/src/styles.css): panel, grid.two, actions, save-pill, kort, tabell, modal og responsive regler | Gjenbruk klasser/tokens. N: små seksjonsspesifikke tillegg for handlinger, min-width:0, omslag og avstand; ingen generell CSS-opprydding/nytt designsystem | U1–U6 / UI-6-FELLES |
| [Field](../../frontend/src/components/Field.tsx): omsluttende label, required og feltfeil | Gjenbruk enkle felt. N ved berørt felt: unik control-id, feilmeldings-id og aria-describedby/aria-invalid; flere kontroller i samme feltgruppe trenger egne navn/fieldset, ikke én label som navngir både telefon og region | U3/U4/U6 / PROFIL, 6B, 6C; ikke del av første pakke |
| [OrganizationsPage](../../frontend/src/pages/OrganizationsPage.tsx), [PeoplePage](../../frontend/src/pages/PeoplePage.tsx): oversikt, read-only detaljmodal og egne redigerings-/new-ruter | Behold kort versus persontabell og modal→Rediger-reisen. N: konkret gruppering/retur etter §4; ingen ny generell profilmodus/rute | U2/U3 / OVERSIKT, PROFIL |
| Samme sider: skjemabundet handlingsrad og samordnet toppstatus; kontakters separate writes ligger fortsatt inne i personformens DOM | Implementert i første pakke: profilspesifikk status og scopeforklaring. DOM-nesting betyr fortsatt ikke felles lagring | U3/U4 / første pakke §8; senere 6B |
| [useEditorData](../../frontend/src/hooks/useEditorData.ts): drafts, submit/CRUD, reset, dirty og saveAllPendingChanges | Behold eksisterende API-/writekontrakter. Ingen generell autosave/undo/atomisk lagring legges til. §5 er kontraktgrunnlag | U1–U6 / 6A, 6B, PROFIL |
| [useUnsavedChangesGuard](../../frontend/src/hooks/useUnsavedChangesGuard.ts), [ConfirmNavigationModal](../../frontend/src/components/ConfirmNavigationModal.tsx), [useRouteSyncedSelection](../../frontend/src/hooks/useRouteSyncedSelection.ts) | Gjenbruk eksisterende blokkering/rutesynk. N: riktig scopeforklaring/fokus. Dekningshull nevnt i §5 må få egen kontroll før bred NAV-ferdigmelding | U1/U3 / NAV, PROFIL |
| [PhoneLink](../../frontend/src/components/PhoneLink.tsx), [PhoneRegionSelect](../../frontend/src/components/PhoneRegionSelect.tsx), editorPublication/editorTaxonomy | Gjenbruk raw/canonical-telefon, region og eksisterende effektiv offentlig status/taksonomi; ikke endre publiseringsregler | U2–U4 / OVERSIKT, 6B |
| OrganizationImagePanel og OrganizationPreviewPanel i OrganizationsPage | Behold egne bilde-/previewhandlinger og deres busy/error/revision. Ikke legg dem under profilknappens «lagret» | U3/U4 / PROFIL, senere 6A-image-home/6B-preview |
| [PUBLIC-listetemplate](../../crm/templates/crm/public_actor_list.html), [detaljtemplate](../../crm/templates/crm/public_actor_detail.html) | Del prinsipper for hierarki, taksonomifarger, bilde/tekst og tomtilstand. Behold PUBLICs varme palett og Django-rendering; ingen React-overgang/felles komponentbibliotek | U13/U14 / PUBLIC-V1; V3/V4 fortsatt åpne |

## 3. Anbefalte utformingsregler (N innen G)

| Område | Konkret anbefaling til implementering |
| --- | --- |
| Kontekst/navigasjon | Behold Aktører, Personer og rollebegrenset Import/eksport. Merk aktiv hovedseksjon også på detaljrute, ikke bare eksakt oversikts-URL. Synlig «Aktivt Musikkontor», navn og gjeldende rolle; endring går gjennom eksisterende navigasjonsvern. Ikke kall dette ny shared-autorisasjon. Profilheader: «Til aktøroversikt»/«Til personoversikt», type + navn, gjeldende modus og separat offentlig status |
| Bredde | Behold full bredde på oversikter, shell-padding som eksisterende clamp(.9rem,1.5vw,1.25rem). N: profilarbeidsflate max-width:1440px, sentrert; aktør main minmax(0,1fr) + preview 320px, gap16px. Ved <=1200px flyttes preview etter hovedinnholdet. Personprofil har én hovedkolonne, max-width:1040px; ingen tom bildekolonne |
| Felt/grupper | Seksjonsavstand24px, intern gap12px, panelpadding16px, labels 6px over kontroll. To kolonner for korte felt, full rad for notat/beskrivelse/URL og sammensatte kontakter. Ved <=860px én feltkolonne. Kontroll/handling min-height44px; textarea min-height100px og vertikal resize. Ingen global endring av alle importfelt |
| Hierarki/farge | Behold IBM Plex Sans/Space Grotesk/fallbacks fra Editor; profilnavn h2 ca1.25rem, seksjon h3 1.1rem, label .85rem/600, støttetekst .85rem, brødtekst1rem. Behold Editor --ink/--muted/--accent/--danger og eksisterende paneluttrykk. Kategori #6B493D, underkategori #38A8EC, redaksjonell tag #4A8755 videreføres; lime #C8FA00 gjelder bare framtidig eksplisitt intern-tag-kontrakt. Dagens legacytags omklassifiseres ikke |
| Aktørkort | Behold auto-fill minmax(290px,1fr), men bruk min(290px,100%) som nedre grense så 320–390px skjerm ikke sprenges. Kvadratisk84px-bilde, navn opptil to linjer, kategori/underkategori/tags i wrap, kommune/sted og lenke. Telefon forblir utenfor hovedkortet etter fase-4-godkjenningen. Status «Offentlig»/«Intern» er tekst, ikke ny privatklassifisering. Fullt navn/metadata tilgjengelig i modal; skjulte ekstra chips får navngitt «+N»/detaljtilgang |
| Persontabell | Behold ni kolonner: navn, tittel, aktører, primærlenke, e-post, telefon, kommune, kategori, tags. Navn/aktører kan bryte linjer; lenketekst kan forkortes visuelt med fullt tilgjengelig mål. Behold min-width960px og avgrenset horisontal rulling på smal skjerm; gi rulleområdet navn/tastaturtilgang. Ikke fjern kontaktfelt eller lag mobilkort som nytt prosjekt. Kort/lesemodal gir fortsatt samlet lesbar visning |
| Søk/filter | Synlig label «Søk aktører»/«Søk personer», ikke bare placeholder. Behold eksisterende søkefelt, kategori→underkategori og taggforslag; valgt tilstand i oppsummering. Antall = faktisk filtrert, innlastet utvalg; ikke påstå backendtotal/paginering som ikke finnes. «Nullstill filtre» tømmer søk/kategori/underkategori/tagg, ikke aktivt Musikkontor eller profilutkast |
| Handlinger | Én hovedhandling per form: Opprett aktør/person eller Lagre aktør/person. Sekundær: Forkast profilutkast for eksisterende profil; ved ny profil «Nullstill profilutkast», som tømmer taggtekst og gjenoppretter standardregion etter det uttrykkelige resetvalget i §8. Retur er navigasjon, ikke lagring. Slett/fjern ligger separat i relevant lagringsområde, med eksisterende bekreftelse/slettevern; ikke samme visuelle vekt som Lagre. Nytt/Rediger vises bare når gjeldende tillatelse støtter det |
| Lagre/status | Skjemabundet rad nederst i hovedformen, sticky bottom:0 mens den formen er i visningsområdet, egen ugjennomsiktig panelbakgrunn, top-border, padding12px, z-index under dialoger. Knappene på høyre side, scope/status til venstre, gap8–12px; wrap ved smal bredde. Ingen global fixed-lagrelinje som ser ut til å styre bilde/kontakter/koblinger. En liten toppstatus kan speile samme scope, ikke gi et annet lagringsløfte |

Dette er anbefalte verdier, ikke målte kvalitetsfunn. Kontroller særlig om sticky
faktisk følger riktig scrollcontainer, ikke dekker fokus/feil, og avsluttes før
andre lagringsområder. På <=800px skal rad og tekst bryte naturlig; ingen
horisontal sidescroll. Relevant skjerm-/zoom-/tastaturkontroll kreves før levering.
PUBLIC kan gjenbruke avstand, omslag, tydelige handlinger og taksonomihierarki;
Editorens grønne app-handling erstatter ikke automatisk PUBLICs palett.

## 4. Fire representative skjermdisposisjoner (N)

### S1 Aktøroversikt

1. Shell: produkt/nav og aktivt Musikkontor/rolle/session; ingen duplisert sidevelger.
2. Overskrift «Aktører», antall filtrerte treff, hovedhandling «Ny aktør» hvis tillatt.
3. Søk og dagens tre filtertyper; oppsummering + Nullstill filtre under dem.
4. Kortgrid etter §3: bilde/navn → taksonomi → kommune/sted/primærlenke → offentlig status. Ikke notattekst eller privat arbeidsstatus på offentliglignende kort uten riktig scope.
5. Kort/navnehandling åpner read-only modal: navn/bilde/status → beskrivelse → intern kontakt/sted/taksonomi → tilknyttede personer/lenker; Lukk og tillatt Rediger. Modal er intern, ikke PUBLIC-preview. Aktørens eksisterende openOrg-query brukes; ikke ny modalrute.
6. Rediger går til /organizations/:id, Ny til /organizations/new. Retur til oversikt beholder tilgjengelig klientfilter og gjenfinner åpneren; hjemlenken er fortsatt en egen, bevisst filterreset. Ingen garanti om filterpersistens etter reload uten egen bestilling.

Lange navn brytes; kommune/tags utvider innholdet uten å skyve handlinger ut.
Under800px én filterkolonne og kort etter tilgjengelig bredde; modal maks
viewport minus24px, intern rulling og synlige Lukk/Rediger. Typed steder venter
på6C; private søk/kortmetadata på6A/V1–V2 i hovedplanen.

### S2 Personoversikt

1. Samme shell, «Personer»/antall, tillatt «Ny person» og samme filterplassering.
2. Tabell med de ni eksisterende kolonnene etter §3, tydelig navneknapp for lesing og eksplisitte aktørlenker. Tom tittel/kontakt vises som «—», ikke som valideringsfeil.
3. Navn åpner read-only modal: navn/tittel → interne kontaktkanaler → tilknyttede aktører → notat/taksonomi/sted/lenker. Gjeldende legacy-note er intern; framtidig privat felt avhenger av6A. Modalens Rediger går til /people/:id, Ny til /people/new.
4. Lukk returnerer fokus til navneknappen; personmodalen har i dag lokal state, ingen ny URL-persistens loves. Aktørlenke kan bruke eksisterende /organizations?openOrg=:id.

På smalere skjerm ruller bare tabellområdet horisontalt; heading, filtre og
primærhandling blir igjen lesbare. Ingen kolonner fjernes uten annen tilgang.
Framtidige relasjonstitler/kanalvalg kommer i6B, structured sted i6C.

### S3 Aktørprofil – lesing, oppretting og redigering

Lesing skjer i S1-modalen, som i dag. Egen side er arbeidsflate for tillatt
oppretting/redigering, ikke en ny read-only rute med nye rettigheter.

| Rekkefølge på egen side | Innhold / handling / scope |
| --- | --- |
| Header | Til aktøroversikt; Ny aktør eller navn, type, offentlig status og tydelig skjemastatus |
| 1 Profilgrunnlag | Navn/orgnr., offisiell e-post/telefon med region, dagens kommune. Navn på full rad, korte felter i par. Ingen automatisk assignment/place-create |
| 2 Innhold og kategorisering | Beskrivelse, kategori/underkategori og legacytags; deretter internt notat tydelig navngitt. Description er ikke privat notat. Skill framtidig felles core og kun eget Musikkontors overlay når6A-overgangen er levert |
| 3 Lenker og publikasjon | Nett-/sosiallenker, aktørpublisering og eget telefonvalg. Tilstand beskrives fra dagens kontrakt; framtidig global canonical effekt krever6A |
| 4 Hovedformens handlingsrad | Opprett/Lagre aktør, Forkast profilutkast og status etter §5/§6. Omfatter ikke følgende områder |
| 5 Aktørbilde | Eksisterende kilde→preview→processing→eksplisitt godkjenning; egne feil/busy/revision. Ikke erstatt godkjent bilde ved profilsubmit |
| 6 Personkoblinger | Eksisterende ny-kontaktperson-/knytt-eksisterende-former og separate koblingswrites. Senere samlet atomisk kontakt-/relasjonsreise i6B |
| Sideområde / etter hovedkolonnen <=1200px | Eksisterende preview blander utkastfelt (blant annet navn, beskrivelse, kontakt og taksonomi) med lagret bilde/OG-metadata og API-hentede personer. Behold separat Oppdater preview, som oppdaterer metadata. Merk kildene; dette er ikke en samlet, autoritativ PUBLIC-projeksjon eller ferdig 6B-resolver |

Ny aktør må opprettes før ID-avhengige bilde/koblingshandlinger. Retur mens
hovedutkastet er skittent går gjennom vernet; reset omfatter bare hovedutkastet etter §5.
Lange navn har naturlig omslag, URL-er/beskrivelse/notat full feltbredde; ved
<=860px felt i én kolonne. Framtidige OrganizationPlace-plassvalg under grunnlag
og privat overlay under «Kun eget Musikkontor» krever respektive6C/6A.

### S4 Personprofil – lesing, oppretting og redigering

Lesing er S2-modalen; oppretting/redigering er /people/new eller /people/:id.

| Rekkefølge på egen side | Innhold / handling / scope |
| --- | --- |
| Header | Til personoversikt, Ny person/navn og profilskjemastatus |
| 1 Profilgrunnlag | Navn, dagens globale tittel, primære kompatibilitetsfelt e-post/telefon+region og kommune. Ikke presenter dagens globale tittel som relasjonstittel |
| 2 Kontaktkanaler | Eksisterende kanaler med eget «lagres ved endring»-område, feltfeil og separate primær/offentlig-valg; ny kontakt har separat Opprett kontakt. Krever person-ID. Området er separat selv om DOM er inne i hovedformen |
| 3 Kategorisering, notat og lenker | Dagens profilfelter. Framtidige tenantprivate data venter på6A, typed PersonPlace på6C; ingen personkart |
| 4 Hovedformens handlingsrad | Opprett/Lagre person og Forkast profilutkast, med uttrykkelig unntak for kontaktområdet |
| 5 Aktørrelasjoner / offentlig forklaring | Vis eksisterende tillatte koblinger/lenker og effektiv synlighet. Senere6B gir roller/titler og kanalvalg per aktør med felles preview. Ikke oppfinn nye inline-writes i dagens personflate |

På ny person er kontaktområdet forklarende deaktivert til personen har ID;
primære profilkontaktfelt kan fylles før Opprett person. Under860px én kolonne,
lange kontakter/navn omslås og handlinger wrap. En leser kan fortsatt lese modal;
ny redigeringsrute/tilgang for leser bestilles ikke.6B erstatter senere den todelte
kontaktpresentasjonen med én funksjon; det er et eget backend-/migreringsscope.

## 5. Lagringskontrakt – K nå og mål senere

Følgende navn kan søkes i useEditorData/sidekomponentene. En frontendhandler er
ikke en transaksjonsgaranti på tvers av API-kall.

| Skjema/område | Utløser og faktisk K-write | Hva lagrestatus/forkasting kan bety |
| --- | --- | --- |
| Aktørens hovedutkast | onChange endrer draft; onSubmit→submitOrganizationDraft lager tags først ved behov, deretter createOrganization/patchOrganization og reload/tagghenting. Inkluderer profilfelter, taksonomikoblinger, legacy note, publiseringsvalg | saveState=saved etter hele frontendsekvensen, ikke etter bare første200. For eksisterende profil setter reset utkast/taggtekst fra sist innlastet valgt profil og state=idle. For ny profil gjenopprettes draft med aktiv tenants standardregion, taggtekst/feltfeil tømmes og SaveState=idle; samme standardregion brukes i dirty-baseline. Reset er sperret under hovedsubmit og utfører ingen API-write. Ingen rollback av tags eller andre allerede fullførte kall. Feil kan komme etter persistens |
| Personens hovedutkast | onChange endrer personDraft; onSubmitPerson→submitPersonDraft oppretter/patcher profil etter taggresolusjon og henter kontakter/tags. Primærkontaktkompatibilitet kan berøres av backend | personSaveState/personLastSavedAt gjelder hovedsubmit, ikke alle kontakt-/koblingshandlinger. For eksisterende profil tilbakestilles personutkast/taggtekst og state=idle; for ny profil gjenopprettes draft med aktiv tenants standardregion, taggtekst/feltfeil tømmes og SaveState=idle. Dirty-baseline bruker samme region; reset er sperret under hovedsubmit og utfører ingen API-write. Ingen av grenene nullstiller nykontaktutkast eller lagrede kanaler |
| Ny kontaktkanal | Knappen «Legg til kontakt» er type=button og kaller createContactFromDraft etter ID; separat POST. Ved primær oppdateres lokale kompatibilitetsfelt/baseline. Hovedknappen Lagre person kaller ikke dette | Må opprettes separat; ingen eksisterende egen SaveState for hver kanal. Global error/field errors og retur fra POST er dagens respons. Slett/angre via profilreset finnes ikke |
| Eksisterende kontaktverdi | Ukontrollert input/defaultValue; onBlur sender PATCH bare når trimmet verdi er ikke-tom og forskjellig. Telefonnummer sender valgt region; regionselect endrer alene bare lokal kontekst | Tom input på blur sletter ikke kontakt og inngår ikke som vanlig personDraft-dirty. Ikke vis «profilutkast lagret» som bekreftelse på en slik redigering |
| Eksisterende kontaktvalg/sletting | is_primary/is_public onChange→updateContact PATCH; Slett→bekreftelse→removeContact DELETE | Umiddelbare, separate writes. Tilbakestilling/forlat uten å lagre kan ikke angre dem. Kanalens globale is_public er dagens mellommodell, ikke6B-valg per kobling |
| Eksisterende personkobling | Status/publish_person onChange→updateLink PATCH. Fjern→bekreftelse→removeLink DELETE | Lagres separat med global feilvisning, uten egen rad-SaveState; ikke del av aktørsubmit/reset |
| Knytt eksisterende person | onCreateLink med egen submit→POST relasjon→reload | Eget kall/resultat; valg før submit er lokalt. Ingen profilsubmit eller automatisk publisering utover uttrykkelige lagrede valg |
| Opprett og knytt ny kontaktperson | onCreateLinkedPerson: POST person, hent/opprett/patch kontakter, POST kobling og reload; linkedPersonSaveState | Flere kall, ingen samlet klient-/API-transaksjon. Delvis resultat kan bestå ved feil; ikke blindt gjenta create eller love «ingenting lagret».6B-målet om atomisk person/kontakt/kobling/publisering er ikke levert |
| Bilde og preview-refresh | Egen processing/godkjenning med expected_revision og egen busy/error. onRefreshOrganizationPreview har separat serverkall/previewRefreshState og oppdaterer lagret metadata | Profilreset/navigasjonsforkasting opphever ikke godkjent bilde, behandlet grunnlag eller fullført preview-refresh. Ikke generell autosave eller samlet publiseringsknapp |
| Lagre og fortsett i navigasjonsdialog | saveAllPendingChanges prøver aktørutkast, personutkast, ny kontakt i rekkefølge og stopper ved false | Flere kall; første kan være lagret selv om senere feiler. Ved feil bli igjen. Forkast kaller reset av profil-/kontakt-/linked-personutkast; Allerede lagrede writes blir stående |

**K-dekning av dirty/vern:** organizationHasUnsavedChanges omfatter hovedutkast/
taggtekst. peopleHasUnsavedChanges omfatter personutkast/taggtekst og ny kontakt
(type/verdi/primær/offentlig); personDraftHasUnsavedChanges omfatter bare profilen.
Eksisterende kontaktinputs/region alene, koblingsvalg og linkedPersonDraft er ikke
omfattet på samme måte; sistnevnte inngår ikke i hasUnsavedChanges/saveAllPendingChanges.
App bruker route-/tenantvern, beforeunload brukes ved registrert dirty, mens Logg
ut kaller onLogout direkte. Dette er kodeavgrensninger, ikke ferskt reproduserte
UI-feil. Bred NAV-ferdigmelding må kontrollere dem særskilt; første pakke lover
ikke full arbeidsflate-autosave eller heldekkende forkasting.

**N nå:** bruk scope-navngitt status for hovedformen, tekst ved kontakt/koblings-
området «Disse endringene lagres separat», og forkast-tekst som ikke lover undo.
Ny radvis busy/lagret/feil krever faktisk egen request-state før den vises; dagens
saveState kan ikke gjenbrukes som bevis. Ikke utvid første pakke til dette.
**G senere6B:** én kontaktopplevelse og reell atomisk skrivekontrakt før UI kan
love én samlet lagring; inkluder migrering/legacyinnganger og PUBLIC-resolver.
**6A:** revisions-/capability-/auditkontrakt og separat privat autoritetsovergang
før shared/overlay-UI. **6C:** typed stedstjeneste før typed stedslagring.

## 6. Tilstander, handlinger og tilgjengelighet (N)

| Situasjon | Presentasjon / handling / scope |
| --- | --- |
| Laster | Behold shell/kontekst, vis «Henter aktør/person…» i berørt område, aria-busy på området. Ikke vis «0 treff» eller Ny som om data var ferdig hentet |
| Tomt arbeidsutvalg / søk uten treff | Skill ingen profiler i innlastet scope fra filtrert0. Tillatt Ny ved tomt scope; «Ingen treff – endre/nullstill filtre» ved søk. Feil ved lasting er ikke tomtilstand |
| Manglende verdi / ugyldig felt | Read-only «Ikke oppgitt»/«—»; krev bare backendens faktiske felter. Synlig label og lokal feiltekst knyttes til input; ved submitfeil fokus på første ugyldige felt/oppsummering, ikke på et annet skjema |
| Ulagret profil | «Ulagrede profilfelt» fra riktig dirty, ikke fra generell SaveState alene. Nytt tomt utkast: «Nytt profilutkast»; teksten lover ikke at et tidligere feilet serverkall opprettet ingenting. Ingen lagret-timestamp fremstilles som bekreftelse på nyere utkast |
| Lagrer | «Lagrer aktørskjema…»/«Lagrer personskjema…», disable duplikat-submit/utkastforkasting i området; behold tekst/status utover farge. Ikke global arbeidsflate-spinner |
| Lagret | «Aktørskjema lagret»/«Personskjema lagret», tidspunkt for sist vellykket hovedsubmit når tilgjengelig. Dirty overstyrer gammel saved etter nye endringer. Kontakt-/bilde-/koblingsscope bekreftes ikke av teksten |
| Feil / ukjent utfall | «Lagring ikke bekreftet» + eksisterende konkret feil/feltpekere. Ingen påstand om at alle writes rullet tilbake. Ved mulig persistens/reloadfeil kontroller lagret resultat før ny create; ikke automatisk/blind retry |
| Konflikt | Bruk faktisk konfliktkode/revisjon der backend har den, blant annet bildeapproval. Vis behov for ny kontroll/lasting, ikke automatisk overskriving. Vanlige profilskjema har ikke generell stale-/mergekontrakt i dag; ikke lov versjonsgjenoppretting/undo |
| Manglende tilgang / deaktivert funksjon | Forklar ingen tilgang eller funksjon ikke aktiv uten å vise privat data. Behold gjeldende serververn og safe read-only alternativer. Ikke vis ny overlay-/Place-/kartkontroll som operativ før porten er oppfylt |
| Retur / avbryt / Musikkontor | Ren retur går til riktig oversikt. Registrert dirty bruker Bli her / Lagre og fortsett / Forkast utkast og fortsett; forklar separate writes. Save-and-continue kan være delvis lagret og fortsetter ikke ved false. Endring av Musikkontor forkaster ikke allerede lagret data; behold gjeldende scope-reset |

Tab følger DOM-/leserekkefølge; Enter submitter riktig form, type=button for
andre handlinger. Statusregion role=status/aria-live=polite kunngjør request-
resultat uten fokusflytting per tastetrykk; feil får programmatisk feltkobling.
Modaldialog skal få forståelig navn, fokus ved åpning, Tab/Shift+Tab kun på
aktiverte kontroller i DOM-rekkefølge, Escape=Bli her/Lukk der trygt, og retur til
åpner ved lukking. Dagens navigasjonsvern har egne refs/Tab-håndtering; fullt
fokus-/disabled-/busy-samsvar er kontrollpunkt, ikke allerede bevist kvalitet.

Navn, URL og kontakttekst: min-width:0/overflow-wrap:anywhere på tekstområder,
behold normal linjebryting og tilgjengelig full verdi. Begrens visuell
korttekst, ikke selve dataverdien. Dialog max-height:calc(100dvh - 24px) og intern
rulling; sidekontekst/knapper må være tilgjengelige ved tastatur/zoom. Sticky
handling må ikke dekke siste felt/feilmelding; reserver radens faktiske høyde
og bruk passende scroll-margin på fokusmål. Ikke legg tabell-/modal-/formscroll
oppå hverandre uten å verifisere hvilken flate som ruller.

## 7. Beslutninger og leveransegrenser

| Klasse | Hva / anbefaling / tidspunkt |
| --- | --- |
| G – videreføres | Forsidenes uttrykk, legacy telefon/bilde/publiseringskontrakter,6A→6B→6C, importv6/O-24/5E, begge aktørkart iv1. U16 gjelder eksisterende/uttrykkelig avtalte admininnganger |
| N – publiseres for senere bestilling | §§3–6: konkrete mål, tetthet, fire disposisjoner og scoped sticky handling. Anbefal første pakke §8; ingen vesentlig ny navigasjonsmodell eller felles bibliotek |
| Å –6A/V1–V2 | Notatflytting, samlet reader/writer/søk-autoritet, private tags og øvrig tilgang. Ingen taggpolicy velges, ingen NULL/tom-fallback. Visuell privatmerking må følge reell tenantautoritet, ikke bare et grønt kort |
| Å –6B | Kontakt-/tittelmapping, atomisk lagring, relasjonsspesifikk publication og felles preview før samlet kontakt-UI. Dagens OrganizationPerson.status er relasjonsstatus, ikke privat arbeidsstatus |
| Å –6C | Typed Places/endring av eget objekts stedskobling kontra global rettelse etter ADR-012, før ny stedskontroll aktiveres |
| Å – V3/V4/V5 | Endelig PUBLIC-detalj/filter og Musikkontoret.no-integrasjon samt eventuelle nye adminskjermer avgrenses før sine bestillinger; ingen valg tas her |

Ingen datamodell-/API-/migreringsendring er nødvendig for første
presentasjonspakke. Felles komponentprinsipper gir ikke nye brukerrettigheter.
Øvrige skjermer har egne backend-/dataporter; senere visuell aksept må være
bundet til faktisk versjon og scope. Fersk browserkontroll før implementering
må spesielt se footerens scrollcontainer/fokusdekning, personkontaktblur ved
klikk på lagre, modalfokus/retur og hva aktuell backend faktisk har lagret.

## 8. Første bestilte kodepakke – skjemabundet handling/status og korrekt reset

**Besluttet av prosjekteier 2026-10-24:** første kodepakke omfatter hovedformenes
handlingsrad/status og målrettet reset-/baseline-retting. Den tidligere anbefalingen
om å beholde nyprofilens taggtekst og lagringsstate ved reset er uttrykkelig erstattet.
Dette godkjenner ikke øvrige layout-/navigasjons-/kort-/tabellmål eller full UI-6.

**Implementert i kodeleveransen:**

- `ProfileFormActions` gjenbruker eksisterende knapper/save-pill og har én hovedsubmit, scopeforklaring, lokal reset og tekstlig status. Aktør: Opprett/Lagre aktør; person: Opprett/Lagre person. Ny profil: Nullstill profilutkast; eksisterende: Forkast profilutkast. Separate bilde-/preview-/kontakt-/koblingswrites og payloads består.
- Raden er sticky bottom:0 innen hovedformen, z-index 2, ugjennomsiktig bakgrunn og naturlig omslag. På viewport-høyde <=600 CSS-piksler går den i normal flyt; faktisk 200 % browserzoom gir denne tilstanden. Stagingkontroll avdekket at fokus kunne skjules ved viewport-/radhøydeendring. En avgrenset focusin-/resize-/ResizeObserver-kontroll i raden sentrerer bare et fokusert felt i samme hovedform når det faktisk overlapper sticky-raden; felt utenfor hovedformen og radens egne knapper berøres ikke. Scoped scroll-margin og ny browser-/tastaturkontroll supplerer dette. Dette er en nødvendig avgrensning for korte visningsflater.
- Ny aktør/person bruker samme tenantstandardregion i initiering, reset og dirty-baseline. Reset tømmer lokal taggtekst/feltfeil, setter hovedstate=idle og blir ren uten profilendringer. Eksisterende reset gjenoppretter innlastede profilfelt/tags. Aktiv tenant og separate kontaktutkast bevares. Begge reset-handlere og knappene sperrer reset under hovedsubmit. Ingen reset-write, sletting eller generell undo.
- `profileStatus` brukes av toppstatus og rad: saving → error → nye dirty felt → saved → idle. Feil/ukjent utfall overstyres ikke av dirty; global feil ryddes ikke ved reset. «Nytt profilutkast» og «Ingen ulagrede profilfelt» er lokale tilstander, ikke servergarantier. Ingen lagringstid vises fordi tidligere tidsstate ikke er sikkert profilbundet.
- Personstatus bruker bare `personDraftHasUnsavedChanges`; separat kontaktutkast har egen banner/fortsatt navigasjonsvern. Ekte browserkontroll avdekket at profilreload tømte kontaktutkast etter Lagre person. Den direkte lokale rettingen knytter tømming til person-/tenant-/standardregionbytte, ikke ny respons for samme profil. Ingen kontaktwrite legges til profilsubmit.
- Ingen API-/backend-/migrerings-/rolle-/publiserings-/telefon-/image-/PUBLIC-/importendring. 6A–6C, notat-/taggautoritet, kart og bredt navigasjonsvern har egne leveranser.

**Kontrollgrunnlag:** 52 frontendtester, inkludert 11 nye målrettede tester av
faktisk hook/reset og status/handling. Eksisterende testfiler gjenbrukes for bilde,
telefon, publication, App og navigasjonsdialog. 13 eksisterende Editor-Playwright-
reiser dekker CRUD/preview, koblinger, kontaktpublisering, sletting og navigasjon.
Fire separate PUBLIC-tester krever CI-ens egne image-fixtures/flagg; en lokal
bred kjøring feilet på manglende testaktører i UI6-basen, ikke på Editor-kontrollene.
Full påkrevd CI beholdes. TypeScript og produksjonsbuild kontrolleres.

**Ekte lokal browserbaseline og kontroll:** isolert PostgreSQL 16 og eksisterende
Django/Vite-oppsett med syntetiske profiler/bruker, uten API-mocks. Chromium via
Playwright var aktiv før kodeendring. Før: feil dirty på begge tomme NO-profiler;
etter: ren profil, tags/reset, oppretting/lagret/nye endringer/forkasting, separat
kontaktutkast og navigasjonsdialog. Skjermbredder 1440×900, 1366×768, 1024×768 og
390×844; faktisk Chromium-zoom 200 % kontrolleres separat fra viewport-emulering.
Lokal verifikasjon er ikke staging eller eieraksept.

**Leveranse og tilbakeføring:** separat review av base/head, ordinær merge og
grønn main-CI før frontend-only staging etter gjeldende runbook. Ingen API-recreate,
migrasjon eller flaggendring. Sanitert stagingevidens beskriver faktisk versjon,
bundleidentitet, kontrollert syntetisk reise, bredder/fokus/zoom og teknisk resultat.
Tilbakeføring er forrige verifiserte webimage/frontend; ingen schema/datareversering.
Allerede lagrede separate writes står fortsatt. Visuell eieraksept av de faktisk
endrede skjemaene innhentes etter teknisk verifikasjon; ingen ny formell brukertest.

**Bidrag/stopp:** avgrenset del av U3/UI-6-PROFIL, med tydelig grense mot U4.
Ingen fullført NAV/OVERSIKT/PROFIL/PRIVAT, 6B eller samlet Editor-v1. Stopp etter
bestilt kode-/stagingleveranse og eierkontrollinstruks; ikke start neste produktpakke.


## 9. Samordnet Editor – ny eierføring og kodeleveranse 2026-10-24

**Mandat:** kompakt aktøroversikt, aktørmodal, opprett/rediger aktør,
søk-først-personoversikt/detalj og opprett/rediger person. Utgangspunkt er
main `4e9340f0f606e95e0bc8603916b7acd4f7e93008`. Godkjent Import 2.0 v6
revisjon 4/O-24 er konkret designreferanse; Editor-fontene beholdes. Originalen
på 200869 byte med SHA-256
`938a40ea725772d96a70fb660a228652070047e3d1d6b3eeebe24aa324499628`
er kontrollert og åpnet i Chromium gjennom ordinær kilde→analyse→review-reise.
Den eldre lokale kopien på 199864 byte ble avvist. Ingen rekonstruksjon er brukt.
Sju eierbilder i `Desktop/Editor baseline UI design/241026` er lest som
avviksgrunnlag; nye leveransebilder bruker bare syntetiske data.

**Besluttet av eier:** gammel skjermoppbygning, ni faste personkolonner og stor
sticky-bunnrad videreføres ikke. Godkjent importfunksjon/5E, øvrige ADR-er og
begge Google Maps-aktørkart i v1 består. Ingen ny formell brukertest.

**Implementert anbefalt utforming, avventer visuell godkjenning:**

- Felles kompakt kontekstlinje, oversiktens eget søke-/filterområde og tydelig
  aktiv seksjon også på profilruter. IBM Plex Sans/Space Grotesk/fallbacks beholdes.
  Avstandsskala 4/8/12/16/24 px, brødtekst14, støtte11–12, seksjon14–16,
  profilnavn23. Kontroller40 px på laptop,44 px og inputtekst16 på mobil.
- Aktørkort har responsivt grid, navn→sted→kategorisering→handlinger, omslag
  innen kortet og initialfallback ved manglende/ødelagt bilde. Lesemodaler har
  én navneoverskrift, færre rammer, kompakte kontaktlinjer og Escape/fokusvern.
- Hovedformens Lagre/Opprett/Forkast ligger ved profilhodet i normal dokumentflyt.
  Ren profil har tom, rolig status og deaktivert redundant lagring. Endret,
  lagrer, lagret og vedvarende feil følger eksisterende profilstatusprioritet.
  Ingen fast rad kan dekke felter; fokus kontrolleres også ved resize/200 % zoom.
- Vanlige profilfelt vises direkte. Native details gir oppsummering/åpning for
  kategorisering, notat, lenker, bildeflyt og opprett/knytt kontakt. Feltene
  forblir montert; lukking kaster ikke utkast eller flytter fokus fra åpneren.
  Native validering åpner lukket seksjon; feltfeil åpnes og får lenker fra en
  navngitt feilsammendrag til riktig felt, også ved like feilmeldinger.
- Eksisterende kontaktkanaler og aktørkoblinger vises før opprett/knytt.
  Kontakt-blur, primær/offentlig, koblingsvalg og bildehandlinger beholder sine
  separate writes. Profilreset, standardregion/dirty, kontaktutkast ved reload
  og navigasjonsvern fra #89/#90 består. Ingen Lagre alt-/autosavekontrakt.
- Personoversikten viser ingen rader uten søk eller aktivt filter. Fire grupper:
  navn/tittel, aktører, kontakt og sted; øvrige felt ligger i detalj. Inngang,
  pågående lesing/søk, ingen treff og lesefeil er forskjellige tilstander.
  Tømming returnerer inngangen. Klientens søk/filter og valgt person består ved
  retur fra profil. Eksisterende innlasting/filtrering brukes; dette er ikke
  serverbasert søk, ny paginering eller endret tilgang.

**Leveransegrense:** frontendkode, målrettede tester/dokumentasjon, draft PR og
faktisk separat skrivebeskyttet review er bestilt. Samlet visuell leveranse med
laptop/mobil, lagringstilstander, eksakt kode og miljø skal godkjennes av eier
**før merge**. Deretter gjelder ordinær grønn PR-/main-CI og separat kontrollert
frontend-only staging etter runbook innen samme mandat. Lokal browserverifikasjon
er ikke stagingaksept. Ingen backend/API/migrasjon, delingsaktivering, taggpolicy,
6B/6C, PUBLIC- eller kartimplementering inngår. Hele UI-6 er ikke ferdigmeldt.


## 10. Eierbestilt retting av PR #92 – 2026-10-25

**Besluttet:** Prosjekteiers visuelle gjennomgang overstyrer tidligere meny-,
aktørkort-, resetknapp- og personlagringsføring i §§8–9. Aktørmodalen, åpen
bildeflyt desktop/mobil, søk-først-inngangen og sann statusutforming videreføres
innen uttrykkelig eiergodkjenning. Fem nye referansebilder ligger lokalt i
`Desktop/Editor baseline UI design/referanser til design 251026`; to er merket
IKKE GODKJENT og brukes bare som avviksgrunnlag. Import v6 rev.4/O-24, kontrollert
SHA-256 fra §9 og Editor-fontene består. PUBLIC-kort er visuell inspirasjon,
ikke ny PUBLIC-leveranse. Ingen ny prototype-/brukertestrunde.

**Implementert i rettingsleveransen:**

- Fast desktop-venstremeny: Aktører, Personer, Import, Eksport, Admin; aktiv også
  på profiler. Mobil har kompakt meny. Importfasene er lokale. Ekte bruker-/rolle-/
  kontorpanel med autorisert tenantbytte. Admin vises bare ved faktisk Django-
  adminadgang. Session/Login får bare additive display_name/can_access_admin.
- Like brede/høye responsive aktørkort, thumbnail til venstre, navn/sted/
  kategorisering og én faktisk tagg +N. Kontrollerte tekstgrenser; full data i
  modal. Ingen publiseringsstatus eller Rediger på kort. Eksisterende taggfarger
  og betydning beholdes. Grønn offentlig/gul intern er et framtidig ønske uten
  vedtatt/implementert taggklassifisering.
- Ingen stående Forkast/Nullstill profilutkast. Identisk Lagre/Opprett øverst og
  nederst i samme form med innsendinglås og samme validering/status. Personens
  nedre grønnknapp står til venstre for Slett person. Ny person kan ikke slettes;
  eksisterende sletterettigheter/confirm består. Normal dokumentflyt, ingen
  sticky-footer. Internt reset brukes fortsatt ved eksplisitt forlatvalg.
- Mindre vertikale mellomrom, bevarte kontroll-/skriftstørrelser. Lukket preview
  tar ingen egen bred kolonne. Region før nummer i alle berørte telefonrader.
- Personens e-post-/telefongrupper viser hver verdi én gang, offentlige valg
  under raden og lokale ekstra rader. Ingen Kontaktkanaler-/Primær-presentasjon,
  blur-/checkbox-/tillegg-writes. Alt lagres med personskjemaet gjennom eksisterende
  sekvensielle kall. Primærflagg og eksisterende offentlige valg beholdes; nye
  verdier er interne som standard. Name/title-only PATCH utelater uendret kontakt.
- Person-ID og hver kontakt-ID beholdes før senere kall/lesinger. Delvis feil
  beholder utkast og bekreftelser; retry gjenskaper ikke kjente identiteter.
  Ukjent POST-resultat sperrer blind retry og krever kontroll av faktisk resultat,
  uten navne-/verdigjetning. Lagret vises først etter alle bekreftelser. Eksplisitt
  fjerning er lokalt inntil DELETE av faktisk ID, med nødvendig etterfølgende
  tømming av hovedfelt. Ingen automatisk opprykk eller ny primær-/writepolicy.
- Kontakt-dirty inngår i rute-/meny-/tenant-/logout- og beforeunload-vern.
  Bli her / Lagre og fortsett / Forlat uten å lagre bruker samme lagringsresultat.
  Feil stanser videreføring; forkasting gjør ingen undo av allerede lagrede kall.
- Personresultater beholder fire grupper, med kompakt kategori-/taggmetadata,
  lyspærehint og bevarte filtre/valg/retur. Modalens Knyttet-indikator er fjernet;
  Knyttet til, kategorier, tags, lenker og fokusvern består. Misvisende kortkopi
  er fjernet. Field-label støtter også innpakket input i eksisterende Import.

**Bevis og stopp:** målrettet PostgreSQL-/Django, frontendtester, browserreiser og
[ny samlet visuell leveranse](../status/EDITOR_REVISION_VISUAL_REVIEW_2026-10-25.md)
skiller faktisk runtime, syntetiske data, kontrollerte transportfeil, review og
uavklart samlet eieraksept. Grønn CI er ingen visuell godkjenning. Samme PR #92,
faktisk separat review og nødvendige kontroller; stopp før merge/staging for
ny samlet godkjenning. Etter godkjenning er deployscope API + frontend, uten ny
migrasjon. Ingen full 6B/6C, eksportmotor, deling/backfill eller PUBLIC-endring.
Begge avtalte Google Maps-aktørkart består som v1-omfang.

**Regionvalg uten nummerendring (25.10):** Dagens API lagrer ikke region-only.
På lagret persontelefon spores dette som dirty og avvises med feltmelding før
noen writes eller Lagre og fortsett. Lagret effektiv region er baseline; urørt
fallbackregion blokkerer ikke navn/tittel. Nummerendring bruker valgt region
som før. Dette er eksplisitt kontraktgrense, ingen ny normaliseringspolicy.

**Delvis fjerning (25.10):** Angre gjelder bare en ennå uskrevet Fjern-markering.
Bekreftet DELETE kan ikke angres lokalt. Ved ukjent DELETE beholdes kontakt-ID-en;
retry bruker samme DELETE (404 bekrefter fravær), aldri POST. Ved forkasting før
ukjent DELETE eller hovedfeltklarering er avklart, beholdes en liten session-ref
per tenant/person. Uavklarte rader og gammel hovedfeltfallback skjules; videre
skriving for profilen krever fersk ordinær innlasting. Dette hindrer at cache
bekrefter en slettet kontakt som Lagret, også etter internt bytte tilbake.
Fjern→Angre før writes gjenoppretter opprinnelig lokalt hovedfelt, uten å reparere
et eksisterende avvik mellom hovedfelt og kontakt. Ingen ny DB-/writepolicy.


## 11. Andre visuelle retting av PR #92 – 2026-10-25

**Besluttet av eier:** Nyeste visuelle kommentarer overstyrer eldre krav om
kortdybde, at navneskrift ikke kan reduseres, fire persongrupper og nedre
aktørhandling før bilde. Ingen ny generell UX-/planleggingsrunde.

**Implementert anbefalt detaljutforming, avventer samlet visuell godkjenning:**

- Like aktørkort på 148 px høyde (før 208), responsivt antall kolonner/bredde,
  thumbnail 76×100 px, sted øverst til høyre. Navn bruker 13 px/17 px linjehøyde,
  inntil tre linjer. Representative lange navn brytes; ekstreme verdier/steder
  avkortes kontrollert og finnes fullt i modal. Én faktisk tagg +N og eksisterende
  taggsemantikk består. Ingen PUBLIC-kodeendring.
- Aktørens grønne Save står øverst ved profilhodet og helt nederst til venstre
  etter bilde, personkoblinger og preview. Nedre knapp har native formassosiasjon
  til samme hovedform, validering, status og umiddelbare lock. Separat bilde-/
  koblingslagring består. Rød Slett aktør står til høyre på lagret profil;
  eksisterende canDelete, confirm, DELETE og beskyttet 409 består. Kun bekreftet
  sletting tømmer cache/utkast og returnerer til oversikt. Personer slettes ikke.
- Opprett aktør bruker samme nederste plassering med fri luft. Tekstforslaget
  er implementert: «Opprett aktøren først. Deretter kan du knytte til personer
  eller opprette en ny kontaktperson.» Endelig tekstaksept inngår i samlet review.
- Den lange skjult-person/kontakt-forklaringen fjernes. Enkel status og faktiske
  publiserings-/kontaktregler endres ikke.
- Personresultater har fem kolonner på desktop: navn/tittel, aktører, kontakt,
  sted, kategorier og tags. Metadata flyttes ut av navnecellen. På mobil stables
  samme informasjon. Søk-først, retur/filtre, lenker og modalvern består.
- Ulagrede profilfelt vises oransje med tekst. Profiler er midtstilt innen maks
  1080 px i arbeidsområdet; oversikter og Import bruker tilgjengelig bredde.
  Primære vurderingsbilder viser hele desktop-viewporten i 1920×1080, med
  supplerende fullsidebilder, 1440/1366/1024, 390/320 og faktisk 200 % zoom.

[Ny visuell leveranse](../status/EDITOR_LAYOUT_VISUAL_REVIEW_2026-10-25.md)
gjelder runtime `213219085c3e6da214d372729a1ec91c247a0c6e`. Tidligere datert
evidens beholdes; den er ikke bevis for ny layout. Samme PR #92, separat review,
nødvendig siste-head CI og stopp før merge/staging for samlet eiergodkjenning.
Senere deployscope API + frontend uten migrasjon. Import v6 rev.4/O-24, godkjent
5E og begge v1-kart består. Ingen ny kontakt-/primær-/publiserings-/taggpolicy,
backfill/catch-up, shared-aktivering eller ferdigmelding av hele UI-6/6B/6C.


## 12. Låst kortformat og metadatafarger – 2026-10-25

**Besluttet av eier:** Aktørkortenes størrelse i runde2 er godkjent og skal
beholdes. Thumbnails skal være kvadratiske. Kategorier og tags skal ha sine
respektive eksisterende farger i hele applikasjonen på desktop og mobil.
Importbilde15 fra runde2 er avvist som misvisende. Det er ikke et nytt forslag
eller godkjent design; Import-prototype v6 rev.4/O-24 og godkjent 5E styrer fortsatt.

**Implementert:** Kort148 px / uendret responsive bredde/kolonner; thumbnail og
fallback76×76 px. Typeklasser og palett bevares: hovedkategori #6b493d, underkategori
#38a8ec, tagg #4a8755. Personoversikten mister den flate palegrønne overstyringen.
Modaler/aktørkort og PUBLIC-liste/detalj er kontrollert. En eldre PUBLIC-detalj-
variant hadde brun tagg og får samme grønne som øvrige flater. Importens eksisterende
metadata/forslag får riktig typefarge; stiplet forslagskant og eksisterende
kolonner/handlinger/status består. Valgte tags er grønne. Bare fargebevaring,
ingen implementering/nytolking av v6 eller ny Import-UX. Ingen offentlig/intern
klassifisering; legacytagger og publiseringsvilkår består.

[Ni nye avgrensede bilder](../status/EDITOR_COLOR_VISUAL_REVIEW_2026-10-25.md)
gjelder runtime `2b4ca8eb96e9e74920b3af5a1ccc6cabf59da24f` med syntetiske API-fixtures og tydelig DB-fri
bevisgrense. Import er ikke med i det nye vurderingsgrunnlaget. Tidligere PNG-er
beholdes som historikk; Import15 er tydelig markert avvist også i gammelt galleri.
Samme PR #92, separat review og siste-head CI; stopp før merge/staging for samlet
sluttgodkjenning. Senere deployscope API + frontend (PUBLIC-mal inkludert), uten
migrasjon. Ingen API-/data-/kontakt-/primær-/taggpolicyendring eller neste etappe.


## 13. Thumbnail som PUBLIC og aktørens mobilmodal – 2026-10-25

**Besluttet av eier:** Kortstørrelsen er fortsatt godkjent. Thumbnailen skal være
større og sentrert vertikalt til venstre, som i PUBLIC, også på mobil. Aktørens
lesemodal må ha grønn Rediger, og mobilmodalen må dokumenteres med eget viewportbilde.

**Implementert/kontrollert:** Oversiktens thumbnail og fallback90×90px, lik faktisk
PUBLIC-listemal. Kort148px og samme responsive bredde/kolonner, padding/gap og fonter
beholdes. Gridraden fyller innvendig høyde, bilde/fallback sentreres; tekst/sted
beholder plassering. Hovedkategori krymper ikke når bildekolonnen tar mer plass.
Øvrig kontrollert avkorting og full modalinfo videreføres. Dette overstyrer76px i§12.

Modalens eksisterende primary Rediger er allerede grønn; canWrite og handling
beholdes uten modalkodeendring. Browsertest kontrollerer synlighet, gradient,
udekket trykkpunkt og åpning av korrekt aktørredigering ved 1920/390/320. Ved320px
rulles dialogen normalt til nederste handling. Ingen sticky-footer eller ny tilgang.

[Seks nye viewportbilder](../status/EDITOR_THUMBNAIL_VISUAL_REVIEW_2026-10-25.md)
gjelder runtime `7ef04b1646dd7466f69b3494ff507e579553b346` med syntetiske API-fixtures. Eldre76px-bilder er
historikk. Samme draft PR #92; separat review/siste-head CI og samlet sluttaksept
før merge/staging består. Import v6 rev.4/O-24 og5E, eksisterende palett/person-
lagring og begge kart består. Ingen ny PUBLIC-/Import-/API-/data-/policyendring,
migrasjon/backfill eller neste etappe. Hele PR-ens senere deployscope er API+frontend.


## 14. Samlet sluttgodkjenning og teknisk staging – 2026-10-25

**BESLUTTET:** Prosjekteier har gitt samlet visuell sluttgodkjenning av PR #92s
siste vurderingsgrunnlag på4cdff63 og bestilt ordinær merge/main-CI/API+frontend-
staging. Dette overstyrer tidligere ventestatus i§9–13; øvrige scopegrenser består.

**IMPLEMENTERT/DEPLOYET/TEKNISK VERIFISERT:** Merge
`d698888ee851bd884e148b0bca8ae0b4f3219704`, main-CI40234720716 SUCCESS, 6/6.
[Evidens](../status/STAGING_EDITOR_COMPACT_2026-10-25.md) dokumenterer ekte HTTPS,
90px sentrerte thumbnails på148px kort, grønn modal-Rediger1920/390/320,
fem personkolonner/farger, faktisk nederste aktør-Lagre og manuell kontaktlagring
med bevarte ID-er. Kun syntetiske profiler/bruker ble endret og eksakt ryddet.
Eksisterende CRM-rader/media/static/miljø/safety består; ingen migrasjon/gateendring.

Dette er samlet aksept og teknisk stagingbevis for den bestilte PR-leveransen.
Det er ingen ny formell brukertest, ny Import-UX eller ferdigmelding av hele UI-6,
6A/6B/6C, begge kart eller Editor/PUBLIC-v1. Import v6 rev.4/O-24 og godkjent5E
består. Ingen neste produktetappe starter automatisk.


## 15. Editor-identitet og lesbarhet – eierbestilling 2026-11-07

**BESLUTTET AV EIER / BESTILT SAMLET TIL STAGING:** Editor heter bare «Editor CRM».
PUBLIC beholder Kreative Norge. Mobil får et kompakt grønt toppfelt med tydelig
navn, ekte bruker/rolle/kontor og utlogging. Samme bygg/person/pil-opp/pil-ned/kart/
admin-symboler brukes på desktop. Kart er etter uttrykkelig svar et deaktivert
menyvalg; ingen kartside eller provideraktivering inngår. Admin følger faktisk
adminadgang. Dette er en ny retting etter godkjent PR #92, ikke full UI-6-lukking.

Kortformat148px og kvadrat90px beholdes. Navn bruker samme fontfamilie med lettere
vekt600 (tidligere750 valgte faktisk Avenir Next Heavy). Desktop beholder13px;
mobil får17/21px navn med vanlige ordskiller og kontrollert avkorting, sted13px.
Mobil hjelpetekst/feltetiketter blir14px og input16px. Metadatafarger består.
Flere tags fyller tilgjengelig plass; +N viser bare faktisk skjulte tags, og modal
viser hele settet. Resize må gi ny tilpasning uten å endre kortets høyde.

Kontaktperson i aktørens lesekort åpner personens lesekort på mobil/desktop,
også for leser. Tilbake går til aktørkortet; Rediger krever fortsatt skrivetilgang.
Rediger aktør starter øverst. Doble synlige e-post-/telefonetiketter fjernes, men
feltenes tilgjengelige navn består. Inaktiv «Klar» ved opprett kontaktperson vises
ikke; faktisk lagring/feilstatus beholdes. Hjelpetekster forkortes uten endring av
lagringsscope, publiseringsvilkår, provideropplysninger eller nødvendige feilvarsler.

«Primærlenke» fjernes fra brukerflatene i både Editor og PUBLIC. Nettside/sosiale
lenker beholdes; eksisterende URL-data, avledede API-felt og interne kildevalg er
uendret. Ingen migrasjon/datarydding, kontakt-/taggpolicy, ny Import-UX, 6A–6C,
Google Maps-implementering eller ny brukertestrunde. Import v6 rev.4/O-24/5E består.

Leveransegangen er uttrykkelig bestilt som én prosess: målrettet implementering/
kontroll, dokumentasjon, separat review, PR/ordinær merge/main-CI, kontrollert
API+frontend-staging og sanitert evidens. Ingen ny visuell forhåndsgodkjenningsgate
innføres; ved faktisk uavklart produktvalg spørres eier. Faktiske resultater og
runtimebinding publiseres i leveranse-PR og datert evidens, ikke som planpåstand.


**Teknisk leveransestatus 07.11.2026:** [PR #94](https://github.com/fredrik-stack/kreative-norge-crm/pull/94)
er ordinært merget som fe28c5b med grønn main-CI 42401986176,6/6. Eksakt API+frontend
på staging har 18 ekte browserkontroller/18 hele viewportbilder, syntetisk cleanup,
fullrad-/media-/miljø-/safety-bevaring og tre ferske backup-/verify-/restorecheckpoints.
[Datert sanitert evidens](../status/STAGING_EDITOR_CLARITY_2026-11-07.md).
Ingen ny manuell visuell eieraksept, produksjonsdeploy, aktivering eller neste etappe er påstått.


## 16. Admin bare på desktop – eierføring 2026-11-07

**BESLUTTET / BESTILT HELT TIL STAGING:** Eier har gjennomgått og godkjent øvrige
endringer fra PR #94–96, men krever at Admin fjernes fra mobilmenyen. Denne
presiseringen overstyrer tidligere visning av Admin nedenfor mobilens femvalgmeny.
Eksisterende responsive grense beholdes: Admin er display:none ved bredde ≤900 px
og tilgjengelig fra 901 px bare under eksisterende can_access_admin-port.
Det skjulte valget skal ikke være i tilgjengelighets-/Tab-rekkefølgen. Ved resizing
skal visningen skifte uten reload. Desktop beholder samme lenke, ikon og
navigasjonsvern. Dette endrer ikke Django-adminadgang eller direkte /admin/-URL.

Ingen endring av øvrig meny, Kart, Importdesign, lagrings-/publiseringskontrakter,
API, data eller aktiveringsflagg. Leveransen er frontend-only; API/DB skal ikke
gjenskapes. Dokumentasjon og sanitert stagingevidens følger ordinær review/CI.
[Datert kontrollgrunnlag](../status/EDITOR_ADMIN_DESKTOP_ONLY_2026-11-07.md).


**Teknisk status:** PR #97 er ordinært merget som a49b9d1 med main-CI 42408479236
SUCCESS, 6/6 og frontend-only stagingverifisert. Fem originale viewportbilder, syv
responsive kontroller/Tab/nonstaff og eksakt bundlekontroll er grønne. API/DB er
uendret; én fersk backup/fullverify/isolertrestore og aktive timere er verifisert.
[Datert evidens](../status/EDITOR_ADMIN_DESKTOP_ONLY_2026-11-07.md#faktisk-staging-og-publisert-bevis).


## D2 – inaktiv kontroll for bildeansvar 2026-11-29

Managed aktørdetalj gjenbruker Field/knapper og viser ansvarlig Musikkontor.
Redaktøren velger bare blant aktørens eksisterende assignments og bekrefter
eksplisitt framtidig bildeansvar før separat transfer. Teksten sier at private
originaler og godkjenningshistorikk ikke deles. Ingen lagring ved valg alene.
Ulagret profil eller pending save sperrer kontrollen; pending transfer sperrer
profilsave/taggkontroller og navigasjon gjennom eksisterende formregister.
Tapt svar leser UUID-kvittering og gjeldende home; uavklart/stale tilstand krever
ny read-back, ingen automatisk retry. Desktop1280/mobil390 har samme kompakte
kontroll. Den aktive legacy-Editor-/bilderuten endres ikke uten authority.
Ingen reell transfer, aktivering eller ny bilde-/PUBLIC-resolver inngår.


D2-bundlen er nå teknisk stagingverifisert fra PR #134 sammen med API/0046;
gater og authority er av/tomme, så dagens legacy-Editor og bildearbeidsflyt
forblir uendret. Nye positive reiser er bare syntetisk testet, ikke forsøkt med
reelle stagingbrukere. [Datert driftsevidens](../architecture/DATA_MODEL.md#d2--teknisk-stagingverifisert-metadata-ingen-reell-image-home-2026-11-29).

### D3 – samme bildepanel i managed profiler 2026-11-29

Current home får eksisterende bildepanel med Finn bilder / Brave / URL / upload,
white zoom-out, serverpreview og én rettighetsbekreftelse. Ingen ekstra PUBLIC-
beslutning. Andre assignments ser bare PUBLIC-bildet. Bildearbeid, home-transfer
og profillagring blokkerer hverandre mens en kommando pågår. Thumbnail oppdateres
fra eksisterende authoritative projection etter bekreftet lagring. Tapt
lagringssvar leser egen UUID-kvittering; ingen automatisk ny bildebeslutning.
Dette er inaktiv kode bak eksisterende managed-porter, ikke en stagingaktivering.

D3 er nå teknisk API/frontend/kun0047 stagingverifisert på PR #136-merge. Samme
aktive legacy bildebrukerreise består; managed panelet og private home-tilganger
er fortsatt inaktive. Ingen reelle bildevalg eller nye brukerrettigheter.

Samlet 6A-grunnmur er teknisk stagingverifisert gjennom 0048, men de nye
managed brukerreisene er fortsatt inaktive. Eksisterende frontend/bildepanel
fra PR #136 er bevart uten ny redeploy i D4. Dagens Editor-redigering/PUBLIC
fortsetter; ingen reell avtaleaksept, delt skriving eller notatlagring er åpnet.
