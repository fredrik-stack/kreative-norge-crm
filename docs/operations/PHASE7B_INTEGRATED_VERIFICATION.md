# Fase 7B – analyse, privat bildevalg og dashboard

## Implementert arbeidskjede

Analysen bruker versjonert grunnlag fra immutable utkastrevisjon og kildefil.
PostgreSQL planlegger matching, profilberikelse, aktørbilde og klargjøring for
gjennomgang. Resultat og oppgavestatus committes atomisk. Kortvarige reserverte
providerforsøk har avgrensede leases og varig forsøksbudsjett. Tilgang, kilde
og relevant CRM-revisjon kontrolleres ved arbeid, resultatcommit og utlevering.
Dashboardet viser faktisk fremdrift og gjensidig utelukkende kandidatgrupper.
Bare en uttrykkelig utelatelse gir Hoppet over.

Matching bruker minimerte signaler innenfor det eksakte delingsdomenet.
E-post, E.164 med land, navn, koblinger og sted kan bidra i kombinasjon for
person. Aktørmatching kan gi identitetskontekst ved entydig organisasjonsnummer.
Selvstendige kilde-ID-er får egne resultater ved mulige dubletter. Grunnlaget
inneholder forklarbare forslag og revisjonsinformasjon.

Bildearbeidet er uavhengig av profilberikelsesnivået. Bildefunn er en
kandidatliste. Full bildebehandling skjer først når revieweren velger et
bilde. Serveren kontrollerer gjeldende adgang, image-home og checksum-deny og
lagrer et privat valg med immutable original og ferdige renditions. Et varig
valg kan gjenåpnes etter tap av transient kandidatcache. Det gir senere
fullføring tilgang til samme grunnlag uten å gjenta bildebehandlingen.
[Implementert arbeidskontrakt](IMPORT_V2_ANALYSIS_WORKER.md).

## Isolert test og lokal måling

Kjedetesten dekker KN_IMPORT/1 med AKTØRER, PERSONER, KOBLINGER og STEDER,
egne CSV-mappinger og fryste O-24-valg. Syntetiske providerresponser dekker tre
profilberikelsesnivåer, avstengt transport, separate bildeoperasjoner og
begrensede retryforsøk. Referansetestene bruker uttrykkelige medlemskap og
avtaler i isolert PostgreSQL 16.

Fremdrifts- og ressursmålingen brukte én fersk lokal Python-prosess per
sekvensielle kjøring med providertransport av. Hver kjøring fullførte fire
batchoppgaver. SQL-tallene for hver fase var konstante gjennom denne målingen.
Den avgrensede worker-cachen beregnet én full hash per uendret kildefil. Start
beregnet to hasher, og brukerlesing av første resultatpulje beregnet én.
Resultatene vokste fra 4 til 2 000 rader, om lag 400 serialiserte bytes per
kandidat med disse enkle aktørene. En full resultatpulje på 50 var om lag
24,9 kB. Status brukte 21 SQL-kall og første pulje 35.
En tilleggsmåling med 500 kandidater mot 2 000 eksisterende syntetiske
CRM-profiler ga 500 sannsynlige treff til avklaring. Workeren brukte 303 ms
og 292 SQL-kall, status 20 kall og første pulje 38. Ingen CRM-rader endret
antall. Resultatpuljen var 31,7 kB.

| Kilde | Kandidater | Oppstart, ms | Worker, ms | Maks prosess-RSS, MiB |
| --- | ---: | ---: | ---: | ---: |
| KN_IMPORT/1 XLSX | 1 | 28,64 | 179,51 | 82,2 |
| KN_IMPORT/1 XLSX | 50 | 30,60 | 187,18 | 83,0 |
| KN_IMPORT/1 XLSX | 100 | 33,71 | 202,75 | 83,4 |
| KN_IMPORT/1 XLSX | 500 | 64,67 | 283,24 | 89,3 |
| CSV 19 959 409 bytes | 500 | 144,89 | 306,63 | 263,3 |

Den store CSV-filen brukte 143,90 ms for kildeinntak og 126,36 ms for mapping.
Maks RSS omfatter innlesing og mapping i samme prosess. Dette er lokal
observasjon for syntetiske data. Providerlatens, samtidige redaktører og
produksjonskapasitet ble ikke målt.
[Måledata](../status/evidence/phase7b-integrated-local-timing.json).

### Valgte bilder

Separat sekvensiell måling med 900 × 650 syntetiske bilder og in-memory
kildehenting. Tallene er medianer i millisekunder. Godkjenning omfatter serverens
varige databasecommit. Etter bekreftet svar tillater UI-et videre arbeid med
en gang. Lokalmålingen omfatter Python-tid, mens Chromium-reisen sjekker den
synlige overgangen og gjenåpningen.

| Valgte bilder | Open Graph-parsing | Kildehenting fra minne | Prosessering | Lagring av asset/renditions | Forberedelse samlet | Varig godkjenning | Gjenåpning |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,13 | 0,00 | 134,93 | 40,21 | 211,55 | 23,60 | 21,19 |
| 10 | 0,07 | 0,00 | 115,16 | 36,11 | 187,25 | 22,47 | 21,11 |
| 50 | 0,07 | 0,00 | 115,41 | 35,99 | 186,97 | 22,71 | 21,19 |
| 100 | 0,07 | 0,00 | 115,91 | 36,72 | 188,47 | 22,78 | 21,27 |

Prosessering av det valgte bildet utgjorde mesteparten av forberedelsestiden.
Gjenåpningen brukte det lagrede bildet og den eksisterende godkjenningskvitteringen.
Kun den kontrollerte kilden ble brukt for den enkelte forberedelsen. Offentlig
release, reserve/activate og off-server-ankring ligger utenfor det private
servicekallet.

På Linux ble dedikert `tmpfs` med mode 0700 og cgroup v2 med null swap
verifisert i en container med `--network none`. Prøven avviste et
overlappende backupområde. Gjeldende cache-ID mistet lesetilgang ved utløp.
Opprydding av den utløpte filen ble verifisert. Godkjent bildevalg forble
tilgjengelig i den isolerte database- og bildekjeden.
[Sanitert Linux-prøve](../status/evidence/phase7b-transient-linux.json).

### Chromium og isolert restore

Den syntetiske Chromium-reisen dekker tap av startsvaret, trygg gjenlesing,
lukking av nettleseren, restart av analyseworker, faktiske matchutfall i
dashboardet, endring av bildecrop og privat godkjenning som gjenåpnes. En avgrenset
nettleserfixture verifiserte at bare det åpnede bildeforslaget utløste
forhåndsvisning. API-testen verifiserte faktisk ephemeral WebP-rendering,
`no-store` og avvisning før transport ved utløpt kandidat.
Avenir Next ble faktisk rendret. Chromium målte 390, 1366 og 1440 px uten
horisontal overflow. Et read-only syntetisk Unix-socket endepunkt representerte
checksum-deny-protokollen.

[1366 px](../status/evidence/phase7b-integrated-browser/integrert-laptop.png) ·
[1440 px](../status/evidence/phase7b-integrated-browser/integrert-desktop.png) ·
[390 px](../status/evidence/phase7b-integrated-browser/integrert-mobil.png) ·
[Privat bildevalg](../status/evidence/phase7b-integrated-browser/bildevalg-mobil.png) ·
[Chromium-evidens](../status/evidence/phase7b-integrated-browser/chromium.json).

Den integrerte nettverksisolerte PG16-restoren sammenlignet alle 93 tabeller,
seks kildefiler, seks analysekjøringer, 21 oppgaver, 22 forsøk, 52
analyseresultater, 13 reviewresultater, sju forberedelser og fire
godkjenningskvitteringer. Sju immutable bildefiler hadde lik størrelse og
SHA-256. Én aktiv lease beholdt den opprinnelige databaseidentiteten.
Ingen worker startet i restorekarantenen. Provosert kildefilkorrupsjon ble
avvist. [Sanitert restorebevis](../status/evidence/phase7b-integrated-isolated-restore.json).

Den isolerte oppgraderingen 0057–0061 bevarte fingeravtrykkene for alle 90
eksisterende tabeller, inkludert tidligere analysekjøringer. Sammenligningen
skilte ut de eksplisitte nye modellkolonnene og de forventede
migrasjons-/innholdstype-/tillatelsespostene. Ingen nye grants ble tildelt.
