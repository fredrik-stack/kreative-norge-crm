# Import 2.0 og Editor til staging

Eierbestillingen 25.–26. desember 2026 viderefører ADR-005, 007–009 og
011–013, UX v6 revisjon 4 med O-24 og UI-6. Den erstatter stoppunktet
etter lokal 7C. Målet er én operativ Import i Editor for eier, fra egen
kilde til rapport og gjenåpnet profil. Visuell sluttaksept gjenstår.
Produksjon og valg om publisering av virkelige opplysninger ligger utenfor.

| Del | Omfang og kontroll | Utgangspunkt |
| --- | --- | --- |
| A | Editor-navigasjon, autoriserte tags, kontaktvisning, BRREG, grønn profilfarge #017954 | Under arbeid |
| B | Felles bildevalg, nettside og eierbegrenset Brave, nye kvadratiske sett med lesbar og sperresikker eldre historikk | Under arbeid |
| C | Relasjonstitler, kontrollert datamapping, reversibelt kontorarkiv og separat rydding av bekreftede tester | [Lokal etterføring av redaksjonelle tags](../operations/SHARED_EDITORIAL_TAGS.md) krever nytt komplett godkjent grunnlag |
| D | Prototype, 7A–7C, atomisk fullføring og PUBLIC-differanse i 7D, versjonert kopi fra Sheets i 7E | Lokal 7C-retting er utgangspunkt for sammenligning |
| E | Worker, retensjon og restore, rettigheter og avtale, verifisert overgang fra gammel import med lesbar historikk og Eksport | [Worker og driftskrav](../operations/IMPORT_V2_ANALYSIS_WORKER.md) |

## Fersk kontroll før endringer

GitHub main på 865f3e9 etter #163, grønn push-CI og ingen åpen PR.
Den lokale endringen 470bee1 bygger på denne og er sikret separat.
Rekonstruert syntetisk API-kilde er kontrollert mot denne revisjonen.
Frontend på loopback serverte index-DHO3vpX8.js. Den bruker lokale
bildeforslag. Godkjent HTML på 200 869 byte har samme SHA-256 som i
[UX-spesifikasjonen](../features/IMPORT_2_0_UX_SPEC_V6.md).

Staging 26. desember før tiltak har 265959f7 i utsjekken, samsvarende
API-stikkprøver og index-Cx_LD_ni.js. Skjema 0062 med 94 tabeller og tom
videre plan. 129 aktører, 178 personer, 201 koblinger og 263 kanaler.
Én aktør og 21 personer mangler domenebinding. Det er 76 eldre tagger mot
62 kilder ved forrige mapping. 53 gamle jobber, hvorav 38 uferdige. Ingen
tilgjengelige kildefiler målt via gammel lagringskontrakt. Ingen v2-jobber.
24 relevante funksjonsvalg er fortsatt avslått. Avtale og medlemskap
mangler. Eldre kartlegging kan ikke brukes til å aktivere delt skriving.

## Leveranse og vern

Hver kodeleveranse krever egen kontroll av diff, tester, separat review og
grønn PR- og main-CI. Ved deploy varsles skrivepausen før ny baseline.
Sammenlign objektverdier, relasjoner, private filer, bildehistorikk,
sikkerhetsjournal og PUBLIC. Fullverifiser backup før og etter, og prøv
begge i nettverksisolert PostgreSQL 16. Ingen restore over levende data.
Etter nye skrivinger kreves kompatibel fremoverretting. Behold råevidens,
avtaler og personopplysninger utenfor Git. Eieren aksepterer avtalen selv.

## Eierbeslutninger 26. desember 2026

Disse beslutningene gjelder staging. Avtaletekst, juridisk referanse,
identiteter, kontaktvalg, tildelingsplan og sammenligninger per profil
ligger i lukket driftsgrunnlag utenfor GitHub.

* Eier skal ha Superadmin på alle sju kontorer, Nord som standardkontor,
  forvaltning av medlemskap og publisering av godkjente delingsavtaler.
  To ulike autoriserte kontoer skal ivareta forbudet mot selvutpekning
  og egne rolleendringer. Den særskilte medlemskapsfullmakten til
  driftsoperatøren gjelder bare etableringen og trekkes tilbake per
  kontor etter bruk. Ingen innlogging som den andre kontoen.
* Eier har bekreftet mandatet og godkjent en midlertidig avtale, versjon
  1. Bare eier selv kan akseptere den for egen konto. Produksjon krever
  senere ferdigstilling og kontroll av brukeravtale og personvernerklæring.
* Overgangen er godkjent ved uendret grunnlag og uendret offentlig innhold.
  Behold alle 307 profiler med opprinnelige ID-er og riktig bildeansvar.
  Kopier 12 notater med tekst og bevar 27 uttrykkelig tomme felt.
  Behold de 11 interne taggene innenfor eget kontor. Fullfør
  redaksjonell mapping med 14 nye kilder og 47 manglende koblinger.
  Bare identiske par av navn og slug kan bruke samme begrep.
* Bevar eksplisitt hver av 19 synlige flertydige titler. La fem skjulte
  koblinger stå uten tittel. Følg godkjent plan for øvrige koblinger.
  Bevar 213 offentlige kanalvisninger på 181 personvisninger.
  Ikke bruk den globale tittelen som kilde for nye koblinger.
* 215 entydige stedsforslag kan knyttes privat. 70 tvetydige og 22
  tomme felt får ingen automatisk kobling. Behold gammel tekst og
  utsett byttet til strukturert tekst som eneste grunnlag.
* [Retensjon](../operations/IMPORT_V2_RETENTION.md) og lesbar historikk
  for alle 53 gamle jobber er endelig godkjent. Behold original status
  og datoer, også for de 38 uferdige. Ingen konvertering, ny kjøring
  eller gjenopptak av gamle jobber.
* Reelle registeroppslag og eierbegrensede bildesøk er godkjent innenfor
  eksisterende rammer. Bruk BRREG og Brave også ved kontroll av
  automatisk bildesøk uten hjemmeside. Ingen ny betalt modelltjeneste
  eller høyere kostnadsgrense er godkjent.
* Tillatt skriveprøve er én gjenkjennelig upublisert prøve hos Nord.
  Ingen reelle profiler brukes til testskriving. Prøven beholdes
  upublisert til eier er ferdig, med kontrollert opprydding og revisjonsspor
  etterpå. Offentlig endring prøves på isolert grunnlag.
* Eget Google-prosjekt for staging er godkjent. Bruk
  [Google Sheets med lesetilgang](../operations/IMPORT_V2_GOOGLE_SHEETS.md).
  Innlogging og samtykke utføres personlig. Ingen synkronisering.

## Sikkerhetskopier og isolerte prøver

Ved kontroll 26. desember var ordinær Borg-rotasjon 14 daglige,
8 ukentlige og 12 månedlige. Den verifiserte Storage Box-katalogen
hadde 26 ordinære arkiver, datert 2. august til 25. desember. Eieren
kontrollerte i Hetzner-konsollen at daglig Cloud Backup var aktiv,
med sju tilgjengelige kopier. Den siste var omtrent ti timer gammel.
Ingen Cloud Snapshots var registrert. Automatisk Storage Box-snapshot
var av og manuelle snapshots var ikke brukt. Ingen innstillinger ble
endret under kontrollen.

I et eget midlertidig Borg 1.2.8-lager med syntetiske referanser ble
uavklart sletting og tap av lokal bekreftelse avvist. Bekreftet
gjenopptak, eksport og full verifisering besto. En eldre liste over
aktive kilder som inneholdt en slettet referanse ble avvist. Kall til
operatørcontaineren var simulert i denne prøven. En separat PostgreSQL
16-prøve uten nettverk verifiserte faktisk pg_dump og gjenoppretting
to ganger med én slettet og én bevart jobb. Det ordinære lageret og
driftsoppsettet må prøves og kontrolleres etter installasjon.

Den isolerte databasetesten av alle fem migrasjoner brukte en kopi av
den faktiske skjemastrukturen. Den bekreftet 94 til 103 tabeller og
nettverksisolert tilbakeføring. Ingen endring av staging følger av
de lokale prøvene.
