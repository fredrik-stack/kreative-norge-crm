# Import 2.0 – privat lagringsgrunnmur

## Mandat og leveransegrense – 2026-11-29

Privat storage, syntetisk7A og bildeinstrumentering er ordinært merget gjennom
PR #150/#152/#151 etter separat review og grønn siste-head-CI. Nytt eiermandat
29.november autoriserer kontrollert teknisk staging etter grønn samlet main-CI.
Reell upload og funksjonsaktivering inngår ikke. Faktisk driftsbevis føres separat
nedenfor; kodeleveranse alene er ingen aktiveringspåstand.

Legacyimporten beholdes. Alle gamle ImportJob får workflow_version1; ingen
konvertering, filflytting, kildeinventar eller rekonstruksjon av historisk tapte filer.
Legacy Admin kan ikke opprette/lese/endre v2-jobber; workflowversjonen er ikke et skjemafelt.
V2 bruker samme jobbidentitet med workflow_version2, beskyttet mot legacy-endepunkt
og preview/commit. Kilde-ID-er er aldri CRM-ID-er eller fullmakt.

## Privat persistens

`IMPORT_PRIVATE_ROOT` er et separat absolutt mode 0700 hostområde uten symlinks,
utenfor repo, static, imageoriginaler, renditions og delivery. Staging Compose
monterer `/srv/kreative-norge/imports-private` bare i API, aldri web. Hostområdet
er opprettet og teknisk verifisert root:root med mode 0700; faktisk API-recreate bevarer en
privat canary med mode 0600. Samme hostmount skal brukes ved senere recreate. Ingen offentlig
URL/FileField/mediafallback. `IMPORT_V2_ENABLED` er fail-closed/defaultOFF.

ImportFileSnapshot har UUID, jobbreferanse, oppretter, manifestversjon1,
ORIGINAL/REPORT, monoton filversjon, tilfeldig storagekey, SHA256, størrelse,
avgrenset kildebeskrivelse og tilgjengelighet. Ingen providertransport lagres her.
Original/rapport publiseres create-only med fsync av fil og katalog før READY-raden
committes. 20MiB er en teknisk innlesingsgrense, ikke en kapasitetspåstand.
Identitetsfelt og tombstones er SQL-beskyttet. Jobb/bruker har PROTECT-referanser.
Fil- og DB-commit er forskjellige grenser: DB-feil kan etterlate en privat orphan;
ingen bakgrunnsrydding eller overskriving skjuler dette. Ukjent commitutfall må leses
tilbake. Manglende/korrupt fil kan ikke presenteres som tilgjengelig.

## Backup, retensjon og gjenoppretting

Eksisterende Borg brukes. Valgfri `IMPORT_PRIVATE_ROOT` i backupkonfigurasjonen
krever separat validert privat root og samme `.maintenance.lock` som Django.
Backup tar sharedflock før pg_dump og holder den gjennom arkivering. Ingestion og
sletting tar exclusiveflock før DB-låser; ingen fil kan forsvinne mellom dump og
arkiv. Installer kopierer også `import_files.py`. Root arkiveres eksplisitt og
registreres i backupmanifestet. De sju reviewede backupfilene inklusive
import_files.py/install.sh ble installert ved 7A. `IMPORT_PRIVATE_ROOT` ble
lagt til `backup.env`. Nøkler og Borg 14/8/12 består.

### Stagingunntak for backuptjenestens låsefil

Staging har fra 5. desember 2026 et eiergodkjent
`10-private-import-lock.conf`-tillegg for `kreative-norge-backup.service`.
Det føyer kun den eksisterende
`/srv/kreative-norge/imports-private/.maintenance.lock` til `ReadWritePaths`.
Filen er root:root og mode 0600. `ProtectSystem=strict` er beholdt, og
resten av importkatalogen er skrivebeskyttet i backupens sandbox. Samme
inode brukes til shared flock og Djangos exclusive flock. Kontroller den
effektive unit-konfigurasjonen og låsens inode ved senere driftsendringer.
[Stagingbevis og bakgrunn](PHASE7B_INTEGRATED_VERIFICATION.md#fersk-stagingpreflight).

Isolert PG16-restoresmoke leser ALLE manifestelementer fra den restaurerte DB-en,
henter det private filområdet og verifiserer versjon, key, SHA256, størrelse og
availability. Referanser uten arkivert root, missing/corrupt og gjenoppståtte slettede
filer avviser restoregaten. Eksisterende FK-er bevarer jobb→fil-kjeden. Senere
kandidater/beslutninger/kvitteringer må inngå i samme kjedekontroll når de finnes;
7D-kjeden er ikke implementert eller bevist av lagringsgrunnmuren alene.

**Samlet retensjonsgjennomføring: HOLD.** Eier har godkjent90-/30-dagersretningen,
brukte bilder etter eksisterende ADR-er og providerkandidater≤30 min uten persistens.
Borg 14/8/12 består. [Detaljert beslutning, alle kopilag/restore og åpne valg](IMPORT_V2_RETENTION.md).
Ingen scheduler/samlet DB-/revisjons-/bilde-/backuppurge er implementert eller
operativt verifisert. Varslingsfrist, unntak og minimal kvitteringsvarighet er
fortsatt uavklart. Ingen eksisterende data/backuphistorikk slettes her.

Operatorfunksjonen `delete_snapshot` har ingen HTTP-rute eller scheduler. Den
krever eksplisitte policy-, godkjennings- og backupreferanser, committer en
permanent tombstone før unlink/fsync, og kan fortsette samme sletting etter crash.
Den sletter ikke DB-rådata, avledet utkast eller gamle backupkopier. Operatør må
samordne hele jobbens retensjon og backupens expiry/purge; liveunlink lover ingen
rett til gjenoppretting av utløpt materiale. Gjenoppretting skal kontrollere senere
slettinger før reell adgang. Automatisk garbage collection er ikke innført.

## Migrering og rollback

0055 er additiv: workflow_version(default1), tom manifesttabell og SQL-vern.
Ingen datamigrering/seed. Før semantiske v2-writes kan reversering prøves isolert;
reversering avvises når v2-jobber finnes. Etter lagring: gateOFF, bevar DB/filer/
manifest/tombstones og rett fremover. Kode-only rollback må beholde schema og
filområde. Ingen live restore eller schema-reverse inngår i dagens mandat.

## Før første reelle upload

Krever godkjent merge/deploy, fersk baseline og skrivepause etter driftskontrakten,
privat hostmount/permissions, installert samordnet Borgkonfigurasjon, pre/postbackup,
fullverify, isolert PG16-restore av samme arkiv, retensjonsplan inklusive DB-rådata/
bilder/backup og eksplisitt tilgang/avtalegrunnlag. Syntetiske lokale tester erstatter
ikke dette. Ikke slå på shared/writer/kontakt/sted/PUBLIC-gater for å åpne importen.

## Lokal verifikasjon

Målrettet PG16-kjøring:11/11 lagringstester grønne etter reviewrettinger; Borggrunnmurens eksisterende
68 tester grønne. Videre kontroller og separat review føres i leveransePR på eksakt
head. Ingen av disse resultatene er et stagingbevis.

## Faktisk operativ mount/backup – 2026-11-29

API/frontend `82e98419` og additive0055–0056 er teknisk stagingverifisert:87 tabeller,
alle 53 legacyjobber fortsatt v1, alle 84 gamle tabellers verdier bevart og alle 3 nye tabeller
tomme. Pre/postBorgarkiv har bestått fullverify og isolert network-nonePG16restore
med eksakt fullrad-/schemakontroll. Postarkivet gjenoppretter også faktisk privat
importroot/canary med riktig checksum/mode. Alle 16 gater OFF og instrumentering av.

Dette beviser operativ mount/recreate/arkivering med en syntetisk filprobe; ingen
reelle importjobber/filer er opprettet. Positiv manifest-/utkastkjede med 4 filer og
87 tabeller er separat isolert test, ikke livebackfill eller7D-kvitteringsbevis.
Ingen eksisterende data/backuphistorikk/bilder slettet. [Samlet bevis og grenser](PHASE7A_STAGING_VERIFICATION_2026-11-29.md).
