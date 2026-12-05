# Import 2.0 – godkjent retensjonsretning og åpne gjennomføringsporter

**Eierbeslutning: 2026-11-29. Status: produktpolicy vedtatt; samlet retensjon er ikke implementert eller operativt verifisert. Reell upload er fortsatt HOLD.**

Dette presiserer ADR-013s navngitte før-reell-lagring-port. Beslutningen autoriserer
ikke fysisk sletting av eksisterende data, bilder eller backuphistorikk. Ingen
scheduler, purge, nye rettighetsunntak eller SQL-bypass innføres med dokumentet.

| Materiale | Godkjent målretning |
| --- | --- |
| Aktiv importjobb | Beholdes mens arbeidet pågår. |
| Inaktiv, uferdig jobb | Varsles etter 90 dager før kontrollert sletting. Varslingsfrist og unntak er uavklart. |
| Original, rådata, analysegrunnlag, utkast og rapport med personopplysninger | 30 dager etter fullført eller avbrutt jobb. |
| Minimal historikk/kvittering | Egen dataminimert sporbarhetspolicy; endelig varighet og feltsett er uavklart. |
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

Minimal sporbarhet bør avgrenses til nødvendig tilfeldig jobb-/operasjonsreferanse,
status, relevante tidspunkt, resultat-/versjonskoder og slettingsbevis. Dette er en
foreslått dataminimering, ikke godkjent endelig feltliste eller oppbevaringstid.
Kildenavn, rå verdier, kontaktopplysninger, providerpayload og hele revisjonsutkast
skal ikke omklassifiseres til «kvittering» for å beholde dem uten egen vurdering.
7D-fullføringskvitteringen finnes ennå ikke; 7A-beviset omfatter jobb, manifest,
kilde, DraftState og append-only DraftRevision, ikke en ferdig 7D-kjede.

## Nødvendig samordning før gjennomføring

1. Definer entydig fullført/avbrutt/inaktiv, klokkekilde og relevante tidsstempler.
   7A har ingen fullføringsmotor. Avklar varslingsfrist, unntak, eierskap og
   dataminimert kvitteringsvarighet før scheduler eller reell upload.
2. Kartlegg hele jobbens rå/avledede data og alle gyldige bilde-/CRM-referanser.
   Kontroller tilgang, stale/revisjon og samtidighet. Sletting av importarbeidsdata
   må ikke slette et tatt-i-bruk-bilde eller en annen gyldig referanse.
3. Samordne DB, immutable revisjoner, manifest, tombstones og audit. Eksisterende
   SQL-vern skal bestå inntil en uttrykkelig godkjent, testet retensjonsoperasjon
   finnes. Ingen generell guards-off-, superuser- eller legacybypass er godkjent.
   Audit/minimalhistorikk må selv dataminimeres, ikke kopiere slettet råinnhold.
4. Bruk samme storageflock og faste DB-låsrekkefølge som lagringskontrakten.
   `delete_snapshot` kan registrere permanent tombstone før unlink/fsync og tåle
   crash/retry. Det er bare en filprimitiv: ingen rute/scheduler, ingen samlet
   rådata-/revisjons-/bilde-/backupretensjon. Flerstegsfeil krever deterministisk
   gjenopptak og fersk read-back før materialet erklæres utilgjengelig.
5. Registrer dataminimerte slettingsbeslutninger utenfor et eldre restorepunkt,
   slik at en eldre DB-tombstone ikke er eneste fasit. Endelig autoritativ plassering,
   integritet, tilgang og recovery for denne historikken må implementeres og prøves.
6. Borg arkiverer en konsistent DB og privat importroot under sharedflock.
   Generell 14/8/12-retensjon er ikke endret til 30 dager. Eldre krypterte arkiver
   kan fortsatt inneholde bytes etter aktiv sletting. Ingen purge av disse er
   utført eller godkjent her. Nødvendig avklaring av backupkopiers lovlige levetid,
   tilgang og expiry består før retensjonsporten kan åpnes; 30-dagersmålet er ikke
   bevist av en vellykket live-unlink.
7. Storage Box-snapshots og Hetzner Cloud Backups er egne kopilag. Deres faktiske
   innhold, retention/expiry, tilgang og restorepunkter må inventeres og inngå i
   gjennomføringsplanen. Borg-policy alene beviser ingen sletting i disse lagene.
8. Restore skjer i karantene uten Editor/API/PUBLIC-tilgang. Kontroller alle
   manifester/checksums og hele implementerte referansekjeden. Avstem mot senere
   autoritative slettinger, fjern/avskjær utløpte rå-/revisjons-/fil-/bildekopier med
   godkjent mekanisme og kjør negative tilgangs-/gjenoppstandelsestester FØR åpning.
   Et arkiv som passerer pg_restore eller filchecksum alene kan ikke åpnes dersom
   senere slettinger ennå ikke er avstemt. Manglende slettingsgrunnlag er fail-closed.

## Faktisk status og port

Manifest-/tombstonevern, privat filprimitiv, samordnet backup og full manifest-
verifikasjon ved isolert restore er implementert. Jobbens samlede tidsstyrte
retensjon, varslingsløp, rå-/revisjonspurge, referansebeskyttet bilderydding og
sikker avstemming av senere slettinger på tvers av alle backuplag er ikke levert.
Ingen eksisterende brukerdata eller historiske arkiver slettes under dette mandatet.

Før reell upload kreves avklarte åpne produktvalg, godkjent gjennomføringskontrakt,
implementering, positive/negative isolerte tester (inkludert crash, concurrency,
stale og eldre restore) og operativ verifikasjon. Også eksplisitt tilgang/avtale-
grunnlag og relevante aktiveringsporter må foreligge. Reell import forblir
HOLD etter teknisk stagingverifikasjon av 7A og 7B-A–E.
[Samlet stagingverifikasjon](PHASE7B_INTEGRATED_VERIFICATION.md).

7B-D lagrer valgt kildegrunnlag, reviewer, tenant/image-home-binding, alt-tekst,
kreditering, godkjenning og asset-/renditionreferanser i jobbens analysekjede.
Disse dataene kan identifisere personer og inneholde opplysninger om valgte
bilder. En framtidig retensjonsoperasjon må rydde jobbens historikk og bare
frigjøre et bildegrunnlag når gyldige referanser fra andre valg, analysejobber,
profiler og releases er kontrollert. Uvalgte providerresultater blir i tmpfs og
kan utløpe uten at det varige godkjente valget forsvinner.

## Reviewdata fra 7C

Append-only `ImportReviewRevision` kan inneholde redaksjonelle feltvalg,
kontaktopplysninger, private notater, valgte CRM-mål og kilde- eller
bildereferanser. De følger jobbens arbeidsretensjon også i gamle
revisjoner. En senere kontrollert purge må håndtere reviewreferansene før
analyse og kilde, respektere bevaringsplikt og validere alle gjenværende
bildehenvisninger. Ved restore må senere slettingsbeslutninger avstemmes før
tilgang åpnes. Stagingverifikasjon av migrasjon 0062 åpner ingen retensjons-
eller importgate. [Staging- og restorestatus](PHASE7C_STAGING_VERIFICATION.md).
