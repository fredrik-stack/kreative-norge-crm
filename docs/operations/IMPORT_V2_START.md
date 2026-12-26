# Import 2.0 – start og historikk

## Aktivert på staging 26. desember 2026

Etter [kontrollert overgang](../status/IMPORT_EDITOR_STAGING_2026-12-26.md)
er [Import](https://staging.northernsound.no/import) felles inngang.
Eldre beskrivelser av avslåtte funksjoner nedenfor gjelder de angitte
leveransene. Se også [historikk og eksport](#tidligere-importhistorikk-og-overgang-26-desember-2026).

Ved driftskontroll med etablert delt skriving skal både `/admin/` og
`/admin/login/` gi 403 med `managed_admin_unavailable`. Den tidligere
aktørinngangen under kontoret skal gi 403 med `managed_legacy_route_closed`.
Sjekk at svarene inkluderer `no-store`. Den tidligere videresendingen til
adminlogin gjelder bare før overgangen. Ved avvik skal drift bevare den
nye datatilstanden, holde berørte skrivere stengt og rette fremover.

## Mandat, avhengighet og faktisk grense – 2026-11-29

Privat storageA, 7A og bildeinstrumentering er ordinært merget i PR #150/#152/#151
etter separat review/CI. API/frontend `82e98419` og additive0055–0056 er teknisk
stagingverifisert med87 tabeller, tom migrasjonsplan og tre nye tabeller tomme.
[Samlet driftsbevis](PHASE7A_STAGING_VERIFICATION_2026-11-29.md) omfatter mount,
recreate, backup/fullverify/restorer og full data-/safetybevaring. Ingen reell
upload eller funksjonsaktivering; alle 15 tidligere gater og IMPORT_V2_ENABLED er OFF.

ADR-013,5E,UXv6rev4/O-24 og UI-6 er styrende. Ingen reelle brukere, medlemskap,
avtaler, assignments eller grants er opprettet. [Lagring/retensjon/restoreporter](IMPORT_V2_STORAGE.md)
består: vedtatt produktpolicy er ikke samlet implementert/verifisert retensjon.

## Levert startreise

`ImportJob.workflow_version=2` har separat privat source-/draftstate og append-only
revisjoner. Gamle jobber forblir v1; legacy API/preview/AI/commit/Admin kan ikke
skrive v2. Ingen konvertering/rerepreview sletter historikk. Migrasjon0056 oppretter
tomme drafttabeller, unique operation/revision, source-/domene-/jobbscope og SQL-
vern for immutable revisjoner og sammenhengende commitkjede. Draftstate har
egen stabilid og unik jobbreferanse, kompatibelt med eksisterende fullrad-
bevaringskontrollers id-kontrakt. Ingen CRM-tabell
oppdateres av7A. Semantisk historikk avviser schema-reverse; bevar og rett fremover.

Kildevalg PACKAGE/CUSTOM/CHECKIN lager én privat originalmanifestreferanse og
første utkast i samme DB-commit etter create-only/fsync-filpublisering.
Create UUID+innholdsdigest gir samme jobb ved retry; annet innhold avvises.
Oppretter/reviewer må ha eksplisitt aktivt medlemskap, riktig SharingDomain,
gjeldende avtale/aksept og MANAGE_IMPORT_DRAFT-capability. Ingen Django-superuser/
gruppestøtte gir nysharedtilgang. Kun oppretter og nåværende reviewer kan lese/
endre den private jobben, fortsatt med fersk kontroll. Lesere har ingen draftwrite.

Egne `/api/tenants/{id}/import-v2/`-innganger:context,jobs,jobs/{id},source,
read-back,create-read-back og schemaavledet template/promptdownload. API svarer
private/no-store. Gate `IMPORT_V2_ENABLED` er defaultOFF og krever eksplisitt
STRICT_TENANT_ACCESS_ENABLED/SHARING_ACCESS_ENABLED; lokalsyntetisk test kan bruke
disse, men dagens mandat aktiverer ingen staginggate. Ingen legacybypass for å
åpne7A. Ingenanalyse-/approval-/PUBLIC-/commitendepunkt er eksponert.

Utkastlagring bruker expected_revision, operationUUID, digest, atomisk revisjon
og read-back. Tapt svar gir ukjent status inntil UUID-resultat er kontrollert;
feil/stale er aldri «Lagret». Gjenåpning bruker samme immutable fil og reviderte
valg. Endret mapping lager ny revisjon og opphever gamle regelmål eksplisitt;
original/revisjonshistorikk består. Kilde tilgjengelighet verifiseres mot faktiske
bytes, ikke bare filreferansen. Slettesnapshot blokkerer lesing også med stale ORM.

## Eiergjennomgang av startreisen – lokal retting 2026-12-06

«Ny importjobb» viser importveien før jobbvalg og fil. Standardpakken går til
pakkekontroll. Egen CSV/XLSX og Checkin-Excel går til mapping. Musikkontor og
reviewer velges uttrykkelig. Telefonland kan avklares senere.

Ved første filvalg i en ny jobb foreslår Editor filnavnet uten endelse dersom
navnefeltet er urørt og tomt. Filendelsen velger CSV eller XLSX for egen fil.
Innført eller bevisst tømt jobbnavn beholdes ved filbytte. Felthjelp og fokus
viser hva som må rettes. Serveren validerer fremdeles opplastingen og
bekrefter lagring. Uendret retry etter usikkert svar bruker samme create-ID.
Ny jobb eller endrede valg får egen operasjon.

[Revisjonen 25. desember](IMPORT_V2_UX_DECEMBER.md) viser originale kolonner
og eksempler i sammenfoldede rader. Tvetydige kolonner krever valg før
samlet bekreftelse. Telefon kan avklares per fysisk rad.
Pakkekontrollen viser rader og struktur per ark. Jobbregler viser omfang og
faktisk virkning med én kontroll før analyse.

## KN_IMPORT/1 og mapping

Samme schema.py driver mal, KI-prompt, validator og mappingfelt. XLSX bruker
`dc:identifier=KN_IMPORT/1` i docProps/core.xml og nøyaktig AKTØRER,PERSONER,
KOBLINGER,STEDER med feltene i schema.py. Pakke-ID-er er lokale, aldri CRM-ID-er.
CSV er UTF8(inklBOM),separator komma/semikolon/tab; XLSX leser valgte ark, inline/
sharedstrings og bool med blank/false bevart. Ingen formulevaluering/nettverk.
ZIP/XML, filstørrelse, antallark/rader/kolonner/cellestørrelse er avgrenset.
20MiB samlet logisk XLSX-tekst og160tegn perkolonnenavn begrenser også
shared-string-/JSON-amplifikasjon, selv når ZIP/XML-filen er liten.
Feil versjon/struktur vises som konkret kode. Kildeidentiteter/proveniens spores
til ark, originalrad og kolonne/mapping. Råverdier overskrives ikke.

Person med flere kontaktrader konsolideres én gang; utenkontakt er gyldig.
Kontakt-ID tilhører én person. Koblings-ID beholder samme aktør/person-par med
flere kontaktvalg per kanal. Motstridende ikke-tomme verdier/feilreferanser
bevares som reviewproblemer; ingen siste-rad-vinner. Publiseringsverdier forblir
kildedata til senere review/sluttkontroll, aldri aktive publiseringsvalg.

Egen CSV/XLSX og Checkin-Excel går gjennom eksplisitt mapping til samme struktur.
Bare sikre eksakte forslag fylles; tvetydighet står som «Krever valg».
Hver kolonne må mappes, utelates eller uttrykkelig utsettes til review. Region/
Mobil–kontor/flere navn blir ikke skjult tolket eller automatisk splittet.
Kildenavn «Distrikt» bevares. Mappingrader starter sammenfoldet.

## O-24 og jobbvalg

Musikkontor må velges uttrykkelig i Jobb og fil (starter uten valg).
API krever target_tenant_id som matcher serverens autoriserte arbeidskontekst;
manglende eller feil kontorvalg avvises før lagring. Andre autoriserte kontorer
velges gjennom eksisterende Editor-kontorvelger før oppretting. Teksten
forklarer separat fremtidigtilknytning uten oppdatering av profil/bilde. Reviewer,
telefonland og tre profilnivåer lagres. Fire scopes:ALL,TYPE,FILTERED,MANUAL.
Tre serverfiltre: manglendehovedkategori,manglenderelevantunderkategori og
telefonutenavklartland. Ukjente ikke-tomme kategorier regnes ikke som tomme;
Kreativteknologi/Litteratur har ingen universeltpåkrevd underkategori.

Utvalget fryses som konkrete kandidatnøkler, inklusive helejobben over50-visning.
Feltendring reevaluerer aldri målsettet; nytt scope/filter/manualvalg lager nytt
sett. Lagrede regler beholder tidligere målsett selv om sammefilter nå er tomt.
Alle fire grupper er tilgjengelige ved hvert profilfilter, også vednulltreff.
Nulltreff viser tom liste/effekt0, uten reservekandidater. «Ingenendring» trekker
bare tilbake dette feltvalget for dette settet; kilder og andre sett bevares.
Kategori/tag har ADD/REPLACE/REMOVE; underkategori krever etablert hovedkategori.
Stedsregel påvirker bare valgteprofiler medstedsopplysninger og deres antalllike
verdier; ikke felles Place, andreprofiler eller assignments. Ingen kart/koordinater.

## UI-kontrakt og verifisering

`ImportV2Page` gjenbruker EditorShell,Field,navguard,knapper,paneler,tabeller og
UI-6s eksisterende fontfamilier/fallbacks. IBM Plex Sans/brødtekst14px,
Space Grotesk/overskrifter,støtte12px og eksisterende mobil14/16px-input består.
Ingen globalstiler/fontskala er endret. Kontrollerte tabellrulleområder og50-raders
visning brukes på desktop/mobil. Browser-aktiv baseline er verifisert førUIarbeid.
Analyseknappen er ærlig deaktivert til7B; ny prototyperunde er ikke bestilt.

Første actualAPI/PG16/Chromium: tre reiser på1366×768/100profiler,
1440×900/500profiler og390×844/100profiler består, med opplasting/mapping/O24,
gjenåpning, ekte tapt create-svar etter commit/read-back, stale og kontrollert
nulltreff. Faktisk14px/fontfamilie/ingenhorisontaloverflow er assertet.
20målrettede PG16-kontrakttester består,inkludert samtidige faner,rollback,
multikontakt,blank/false,sourcekonflikter,500mål,SQLcommitkjede oggater/autorisasjon.
Fire faktiske Chromiumreiser består også mot helt fersk PG16/0056: tagsautosave,
manuelt målsett, mapping-navsave og feilet jobbinnlasting inngår. Uavhengig backend-
og UI-re-review er uten blokkerende funn på9cf9e0a; sistehead-CI følger PR #152.

## Videre til7B

Krever godkjent merge av avhengigeA/7A,operativstorage/retensjon/restore og eget
7Bmandat. Neste produktsteg er vedvarende PGarbeidsreservasjon/restart/retry/
staleresultat,målrettet matching/berikelse og bildekandidater etter ADR-013.
7A har ingen worker/analyse,reviewgodkjenning,fullføringsplan/kvittering eller
etterarbeidskø. Bildekrav/diagnose følger egen leveranse; ingen nyytelsesgaranti.


## Faktisk isolert restore – 2026-11-29

[Sanitert resultat](../status/evidence/phase7-import-restore-2026-11-29.json):
nytt network-none PostgreSQL16 fra eksisterende lokalimage, eksakt radlikhet for
alle87 tabeller fra den ferske syntetiske E2E-databasen.3jobber/3draftstates/
35revisjoner,3originaler og1rapportsnapshot er gjenopprettet; alle4filer har riktig
manifestversjon/størrelse/checksum/READY og0brutte kjeder. Bevisst filkorrupsjon
avvises. Kildedatabasen er bevart; lokal testtrafikk var stanset under kontrollen.
Dette verifiserer faktisk levert jobb→kilde→draft/kandidatgrunnlag→rapportkjede.
Reviewbeslutninger og7D-fullføringskvitteringer finnes ikke og er ikke påstått
restaurert. Dette lokale beviset dokumenterer ikke off-serverBorg/fullverify eller operativ
stagingmount; disse føres som separate driftsbevis. Ingen reelle data var del av testen.

Sanitert faktisk Editor-evidens fra syntetiske APIreiser:
[1366×768](../status/evidence/phase7-import-1366.png),
[1440×900](../status/evidence/phase7-import-1440.png),
[390×844](../status/evidence/phase7-import-390.png).
Fullsidebilder dokumenterer runtime, ikke ny manuell eieraksept.

Full CI avdekket at eksisterende canonical-/kontakt-/PUBLIC-/notatbevaring
sorterer hver tabell etter `id`. Draftstate bruker derfor egen vanlig `id` og
fortsatt unik jobbreferanse. Eksisterende snapshotkontroller er beholdt; ingen
bevaringsgate er svekket. Rettet0056 prøves i en ny tom syntetiskdatabase, mens
tidligere testdatabaser bevares. Full siste-head-CI på integrerthead består med 1038 tester, ett etablert skip; den
godkjente rettingen og eksisterende bevaringskontroller er med.

## Typografi gjennom 7B–7E – eierpresisering 2026-11-29

IBM Plex Sans, Space Grotesk, eksisterende størrelser/vekter/fallbacks og godkjent
UI-6-skala skal videreføres gjennom alle senere importetapper. UXv6rev4/O-24
består; ingen separat importfontskala eller nytt designsystem er godkjent.

## Retensjonsbeslutning og gjenværende gjennomføring

[Godkjent 90-/30-dagersretning og uavklarte gjennomføringsvalg](IMPORT_V2_RETENTION.md)
er produktpolicy, ikke implementert samlet retensjon. Reell upload forblir HOLD
inntil nødvendige produktvalg, implementering, tester og operativ verifikasjon,
samt eksplisitt tilgang/avtalegrunnlag, foreligger.

## Navneforslag i nye kilderevisjoner

Ved pakkekontroll og eksplisitt mapping foreslår serveren visningsform for
navn skrevet helt med store eller helt med små bokstaver. Bindestreker,
apostrofer, æ, ø, å og samiske bokstaver beholdes. Kjente forkortelser,
korte initialer og juridiske suffikser skrevet med store bokstaver bevares.
Blandet skrivemåte beholdes. Listen over forkortelser kan ikke avgjøre
alle egennavn. Originalen til hvert endret felt følger kandidaten i
`original_fields`, også etter regler og gjenåpning. Den private kildefilen
er uendret. Motstridende kildeverdier avklares fortsatt separat.

Regelen gjelder kun ny kandidatsammenstilling. Den leser aldri tilbake over
en redaksjonell feltavgjørelse og endrer ingen CRM-profil, registrert
stedsidentitet, offisielt registertreff eller eldre utkastrevisjon. Eksisterende
stedsidentiteter velges eksplisitt i gjennomgang. Visning av original ved
siden av forslag følger grensesnittleveransen.

## Tidligere importhistorikk og overgang 26. desember 2026

Før kontrollert overgang skal drift tømme gamle køer, stanse skrivere,
sikre førverdier og prøve ny reise isolert. Eksisterende
`SharingDomainAuthority` stenger deretter gamle API-er i middleware,
også gammel GET som tidligere skrev feilrapport. Den eksisterende
tjenestesperren avviser gamle jobber selv ved flaggretur. Ingen jobb endrer
versjon. Etter nye skrivinger beholdes autoriteten og feil rettes fremover.

Under delt profil med tilgang til Import går /import, /import-export og
/import-v2 til samme inngang. Velg **Importoversikt** og utvid **Tidligere
importhistorikk**. Bare egne tidligere jobber hos aktivt kontor er med,
også uten nylige jobber. Alle 53 opprinnelige statuser, inkludert 38
uferdige, skal forbli uendret. Det er ingen ny kjøring, konvertering eller
gjenopptak. Kildestatus og lagrede rapporter leses separat. Et nytt
avviksuttrekk lages i minnet fra bevarte rader, uten å oppdatere jobben.
Dette er en leseflate, ingen egen regel om evig lagring.

Eksport beholder oppretting og lesing av kontorets kø gjennom en egen
kontrollert operasjon for redigerer, gruppeadmin og superadmin med
gyldig avtale. Filgenerering var og er uferdig. Nedstenging av Import
åpner ingen gammel skriver og sperrer ikke den delte eksportkøen.
