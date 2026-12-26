# Retensjon i Import 2.0

**Endelig eierbeslutning 26. desember 2026.** Beslutningen presiserer
[ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
og vedtaket 29. november. Implementering, isolerte feiltester og operativ
restorekontroll kreves før bruk av virkelige kilder.

| Materiale | Godkjent målretning |
| --- | --- |
| Aktiv importjobb | Beholdes mens arbeidet pågår. |
| Inaktiv, uferdig jobb | Jobbeier varsles i Editor etter 90 dager uten aktivitet. Deretter har eier 30 dager til å gjenoppta arbeidet. Driftsansvarlig følger opp. Ingen automatiske unntak. |
| Original, rådata, analysegrunnlag, utkast og rapport med personopplysninger | 30 dager etter fullført eller avbrutt jobb. |
| Minimal historikk/kvittering | 12 måneder. Kun tilfeldig referanse, tidspunkt, status, antall, versjon og slettingsbevis. |
| Godkjent bilde tatt i bruk | Eksisterende ADR-007/008/009/011 og gyldige referanser gjelder. |
| Ferdigbehandlet, utilknyttet importbilde | 30 dager etter fullført/avbrutt jobb, bare når ingen annen gyldig referanse finnes. |
| Uvalgt providerkandidat | Eksisterende maksimalt 30 minutter; ingen persistent lagring eller backup. |
| Generell Borg-backup | Uendret 14 daily, 8 weekly, 12 monthly. |

## Arbeidsdata og minimal historikk

Arbeidsdata omfatter filbytes, råtekst, normaliserte kandidatverdier, kontaktdata,
analyse-/provideravledede forslag, mapping-/regelutkast og rapportinnhold. Kopier i
DB-revisjoner, feil-/arbeidsrapporter og avledede lagre omfattes også; det holder
ikke å fjerne originalfilen eller den nyeste DraftState alene.

Matchresultatene fra 7B-B ligger i PostgreSQL og peker via oppgaven og kjøringen
på immutable utkastrevisjon og kildemanifest. Ordinalen identifiserer kandidaten
innen revisjonen. CRM-ID-er og signalene knyttet til personprofiler kan være
personopplysninger også uten kontaktverdier. Resultatradene omfattes av jobbens
arbeidsretensjon og bør fjernes sammen med utkast- og analysekjeden før den
minimale kvitteringen står igjen. Fjerningen skal ikke berøre CRM-profiler som
var foreslått i matchresultatet. En eldre restore må avstemmes mot samme
slettingsgrunnlag før tilgang gjenåpnes.

7B-C lagrer valgt nivå, logisk operasjon, forsøkskvittering, avgrensede
kildeforslag, kildeidentitet og hentetid i analysekjeden. Selv offentlig
registertekst, beskrivelser og nettlenker kan inneholde personopplysninger.
Providerresponsen, rå HTML og modellprompt ligger utenfor varig arbeidsdata.
Berikelsesresultatene og forsøkskvitteringene følger jobbens senere
arbeidsretensjon og inngår i restoreavstemming før arbeidsdata åpnes igjen.

Etter sletting av arbeidsdata beholdes den minimale kvitteringen i 12 måneder.
Kildenavn, råverdier, profilreferanser, kontaktopplysninger, providersvar og
hele revisjoner inngår aldri i minimumskvitteringen. Fullføringsplanen i 7D,
rapporten, profilnavn og før/etter i resultatet følger arbeidsdataene.

Bare drift har tilgang til eldre sikkerhetskopier. Eksisterende rotasjon
gjelder. Slettingsbevis som kreves for sikker restore må oppbevares minst
til alle berørte kopier er utløpt, også dersom kvitteringen utløper før det.
Etter restore skal nyere slettingsbeslutninger være gjentatt og kontrollert
før data kan åpnes. Ingen ekstra fysisk rydding i eldre arkiver er godkjent.
Importretensjon skal aldri slette etablerte CRM-data eller tatt-i-bruk-bilder.

## Gjennomføring ved migrasjon 0067

Databasens klokke styrer fristene. Siste aktivitet er siste tidspunkt for
jobb, utkastrevisjon, analysestart, review, bildebehandling, godkjenning eller
manuell fornying. Verken lesing, automatisk polling eller omstart teller.
Drift kjører daglig kontroll. Etter 90 døgn legges varsel i jobbeierens
Editor hos riktig kontor. Alle egne varsler er med også utenfor de 200
nyeste jobbene. Ny frist er 30 døgn fra faktisk varsel. Gjenopptak
nullstiller fristen. Bare eieren med aktuell tilgang kan gjenoppta eller
avbryte, med kontroll av revisjon. Avbrudd stopper køen og lukker jobben.

Ved fullføring eller avbrudd gjelder 30 døgn. Filområdet er låst mot
backup og ny opplasting. Sletting tar domenelås, kontrollerer jobben,
avviser aktive transportforsøk og tar bildelagerets eksklusive lås.
Bare utløpte jobber i versjon 2 omfattes. Eldre importhistorikk ligger
utenfor denne operasjonen. SQL kontrollerer frist, antall og
opprinnelig filreferanse. Unntaket for DELETE gjelder bare under den
samme transaksjonen som oppretter slettingskvitteringen. Vanlige
fremmednøkler, revisjonsvern og bildeforbud består.

Dette omfatter alle utkast, kontaktvalg, bilderettigheter, godkjennings-
og reviewhistorikk, alle forsøk og fornyinger, resultater, fullføringsplan,
etterarbeid, rapport, original og manifest. Blant bildene kan bare
originaler og varianter med både nye filer og nye metadata fra import
ryddes. Andre jobber, bildesett, valg, utgivelser, historiske hendelser og
andre gyldige referanser beskytter bildet. Godkjent CRM-innhold overlever
oppryddingen. Sletteoperasjonen gjør ingen endring i sikkerhetsloggen.

## Avbrudd og gjenoppretting

`maintain_imports` krever eksplisitt databaseidentitet. Daglig kjøring
bruker `check` for antall og tilfeldige kilde-ID-er, og `apply` med
uavhengig kontrollsum av både historikk og akkurat det varslede utvalget.
`notify` oppretter varsler og avstemmer utløpte minimumskvitteringer etter
12 måneder. Den fjerner ingen arbeidsdata. Ved avbrudd brukes
`recover` etter kontroll av gjeldende database, aldri på en eldre kopi.

1. Før COMMIT fsync-es lokal venteliste og intensjon i separat driftsområde.
   De er ikke slettingsbevis. Uklar status eller ukjent fil stanser arbeidet.
2. Etter COMMIT må en ny lesing bekrefte kvitteringen før et varig bevis
   opprettes. Opprydding av hver fil kontrollerer referanser på nytt og
   sammenligner innholdet før unlink og fsync. Gjenopptak tåler manglende
   bytes etter en fullført fjerning. Usikkerhet medfører driftsavvik.
3. Arbeidskvitteringen utløper etter 12 kalendermåneder. Det eksterne
   beviset inneholder bare tilfeldig UUID, tidspunkt, status og versjon.
   Det er uavhengig av den eldre sikkerhetskopien. Drift beholder det
   minst til alle kopier, inkludert Cloud Backups og snapshots, er utløpt.
4. Gjenopprett i nettverksisolert PostgreSQL 16 med navnet
   `restore_smoke`. Bruk bare kopier under `/run/kn-import-restore/`
   i katalogene `imports`, `originals`, `renditions` og `proof`.
   Ingen live-volumer, apptilgang eller stagingkonfigurasjon er tillatt.
   Valider Borg-identitet og senere slettingshistorikk fra separat
   driftskilde før `maintain_imports restore`. Manglende kontrollsum,
   uavklart intensjon, ugyldig rot eller manglende bevis betyr stans.
5. Gjenta avstemmingen og kontroller gjenværende filer før åpning. En
   vanlig restore-smoke alene godkjenner aldri åpning av en eldre kopi.
   Normal rotasjon består. Ingen endring av tidligere arkiver inngår.

## Verifisert lokalt 26. desember 2026

`bash scripts/verify_import_restore.sh` bruker en lokal API-avbildning,
PostgreSQL 16 uten nettverk, migrasjon opp/ned/opp og en faktisk eldre
pg_dump. To jobber ble opprettet. Én ble slettet etter at kopien ble tatt.
Etter to avstemminger gjensto én kilde, én jobb og én kvittering.
Negative tester dekker uavklart COMMIT, feil historie, feil filområde og
aktivt eller delt bilde.


## Operatør i staging

[Aktivering 26. desember](../status/IMPORT_EDITOR_STAGING_2026-12-26.md)
er gjennomført. Timeren er aktiv, første bevisarkiv er verifisert og
testen av tjenesten med tom kø er bestått. Følgende installasjonstrinn
beskriver førstegangsetableringen. Behold låsefilen og bevisrekken ved
senere vedlikehold. Ikke kjør `init` på nytt.

Installer backupmodulene sammen etter 0067 med timeren inaktiv.
Kontroller at API, arbeidere og operatør har riktig databaseidentitet,
at det private importlageret inngår i backupkonfigurasjonen, og at den
delte tmpfs-katalogen er montert. Opprett en tom `.maintenance.lock`
i privat importrot med root som eier, gruppe root og modus 0600 før
oppstart. Behold filen og samme inode under drift. Backup åpner låsen
kun for lesing under systemd med `ProtectSystem=strict`. Før første opplasting kjøres
`/usr/local/lib/kreative-norge-backup/import-retention.sh init`.
Dette krever tom historikk, null nye jobber og null kvitteringer.
Kjør `check`, en vanlig sikkerhetskopi, full verifisering og isolert
gjenoppretting før `kreative-norge-import-retention.timer` aktiveres.
Timeren kjører daglig fra 06.20 UTC. Drift følger opp feil og manglende
kjøringer i systemd og journalen.

`run` tar samme vertslås som sikkerhetskopiering. Krypterte Borg-arkiver
med prefiks `kn-import-erasure-staging-v1-` ligger utenfor vanlig rotasjon.
Ved sletting skrives først et kontrollert mellomarkiv med tidligere bevis
og planlagte tilfeldige referanser. Endret utvalg stopper kjøringen.
Etter lokal kvittering, filopprydding og kontroll av nøyaktig samme utvalg
leses det endelige bevisarkivet tilbake byte for byte. Hopp i serien eller
uavklart mellomarkiv sperrer ny sikkerhetskopi og frigivelse av restore,
også når antall kilder er null. Uregistrerte kildefiler stopper kontrollen.

Undersøk alltid containeren `kn-import-retention` og bevar driftsområdet
`/var/lib/kreative-norge-import-erasure` ved avbrudd. Bruk bare `recover`
når alle planlagte slettinger kan bekreftes mot gjeldende database og
lokal historikk. Ved tap av lokal historikk, delvis transaksjonsserie eller
usikkerhet om commit skal drift holde kopiene isolert og avklare hvert
avvik. Ingen automatisk godkjenning eller overskriving av mellomarkiv.
`export <ny-privat-katalog>` gir en separat beviskopi og kontrollsum for
avstemmingen ovenfor. Kontroller også Storage Box og Cloud Backups før
frigivelse. Ingen sletting eller forkorting av deres historikk inngår.
