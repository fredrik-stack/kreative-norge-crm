# Import 2.0 – drift av en avgrenset modellprøve

**Av som standard. Ingen fullmakt til modelltrafikk følger av denne instruksen.**
[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) beskriver eierens
vilkår. [ADR-013 §4](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
setter grensen til ett modellkall per aktør. [Prøveplanen](../status/IMPORT_KI_PROEVE.md)
beskriver foreslåtte trinn. Den lokale kontrakten er prøvd med syntetiske data og
simulert transport. Tilgjengelighet, avtale, pris og regional behandling hos
leverandøren må verifiseres før eventuell bruk.

## Før en eventuell aktivering

For et prosjekt merket Global må støtte for regional behandling per
forespørsel være verifisert før bruk av EU-endepunktet. Alternativet
er et eget prosjekt med Europe for lagring og behandling.
[Regioninnstillinger](https://developers.openai.com/api/docs/guides/data-residency/)
og [effektiv Zero Data Retention](https://developers.openai.com/api/docs/guides/your-data/)
kontrolleres separat for prosjektet. En API-nøkkels navn dokumenterer
ingen av delene. Den eldre integrasjonens nøkkel brukes ikke.

1. Dokumenter eierens godkjenning av konkret formål, kilder, trinn, behandlingsgrunnlag,
   eget prosjekt, databehandleravtale, underleverandører, europeisk behandling,
   oppbevaring, sletting og deaktivering av trening. Kontroller Zero Data Retention
   og fravær av overføring til andre regioner. `store=false` alene dekker ikke dette.
2. Bekreft modellversjon, tokenberegning, pris med påslag og kapasitet. Tell
   integrasjonsprøven innenfor godkjent trinn. Avstem tidligere bruk fra samme
   prosjekt, også etter gjenoppretting. Stopp ved ukjent pris eller saldo.
3. Avklar utvalget separat. Bruk en ny jobb med godkjente offentlige virksomheter.
   Jobb 69 og 73 sperres også i koden. Utelat andre eierjobber, tvetydige
   personnavn og enkeltpersoner. Verifiser rettigheter og opprinnelse for hvert
   utdrag, hver lenke og hvert kandidatvalg. Et domene identifisert via Brave
   kan ikke omklassifiseres ved å hente det på nytt. Ingen rå eller avledede
   Brave-data, kundemateriale, CRM-utdrag, kontaktdata, interne vurderinger,
   tagger eller bilder inngår i pakken, testfasiten eller regnskapet.
4. Planlegg fjerning av både fil og midlertidige arbeidsrader ved avsluttet vurdering
   og senest innen 24 timer fra innsamling, tidligere ved strengere kildevilkår.
   Bruk isolert lagring med utløp, uten kopiering til logger, feiltjenester, CI,
   GitHub eller varige sikkerhetskopier. I isolert prøve må også databasen og
   eventuelle øyeblikksbilder ha avklart sletting. Bare godkjente summer kan beholdes.
   Hold prøven stengt hvis fjerning innen fristen ikke kan sikres ved driftsstans.
5. Følg [sikkerhetskopi og gjenoppretting](BACKUP_AND_RESTORE.md) for ordinære
   data. Etter 0075 oppretter 0076 to tomme tabeller. Migrer før ny API- og
   arbeiderkode startes. Kontroller migrasjonsstatus, uendrede eksisterende
   jobber og regnskap. Ingen tilbakefylling eller omkjøring av tidligere jobber.

## Kildepakke og serverinnstillinger

Legg én godkjent JSON-fil på privat minnelager. Monter mappen skrivebeskyttet
for API og [ordinær arbeider](IMPORT_V2_ANALYSIS_WORKER.md). Bruk en vanlig
fil med eierlesing og uten gruppe- eller andrerettigheter. Bekreft SHA-256 av
eksakte filbytes med ansvarlig godkjenner. En kontrollsum beviser samsvar med
den klarerte filen. Manuell kildekontroll er nødvendig for faktisk opphav,
rettigheter, språk, riktighet og fravær av personopplysninger.

| Innstilling | Krav i både API og arbeider |
|---|---|
| `IMPORT_MODEL_SCOPE` | Tom verdi stenger. `ISOLATED` tillater bare utdragsvurdering uten feltkommando. `STAGING_JOB` krever at vilkårene for én ny jobb og varig bruk av valgte felt er oppfylt. |
| `IMPORT_MODEL_STAGING_JOB_ID` | Eksakt numerisk ID for den ene godkjente nye stagingjobben i Nord (`musikkontoretnord`). Tom eller avvikende verdi sperrer `STAGING_JOB`. Ingen adgang til å bytte jobb under prøven. |
| `IMPORT_MODEL_MANIFEST` | Absolutt sti til filen, maksimalt 1 MiB. |
| `IMPORT_MODEL_SHA256` | 64 små heksadesimale tegn, bundet til filens godkjente innhold. |
| `IMPORT_MODEL_TASKS` | Kun `EXCERPT` i isolert prøve. Ved betinget videreføring på én ny jobb er valgene `EXCERPT,IDENTITY` eller `EXCERPT,IDENTITY,CATEGORY`. Høyeste trinn må ha klarert belegg. |
| `IMPORT_MODEL_TARIFF` | `GPT54_MINI_EU_075_450_110` etter prisbekreftelse. Alle andre verdier stenger. |
| Miljø | `IMPORT_WORKER_ENVIRONMENT=staging`, staging som `PUBLIC_SITE_ORIGIN`, debug av og ordinære porter for Import 2.0, analyse, utvidet berikelse og gjennomgang åpne. |

Bare arbeideren kan ha prosjektets servernøkkel montert i
`/run/secrets/import_model_api_key` som ordinær, privat fil uten symlenke,
for eksempel modus 0400. Ingen nøkkel i API, nettleser, kildepakke,
kommandolinje, Django-innstillinger eller repo. Kontroller utgående trafikk
og slå av logging av kropper, autorisasjonsfelt og lokale variabler.

Pakken har følgende lukkede kontrakt.

| Felter | Innhold |
|---|---|
| `job_id`, `tenant_id`, `user_id`, `revision` | Heltall for den klarerte jobben, kontoret, eieren som både starter og gjennomgår, og gjeldende utkastrevisjon. |
| `basis` | Kontrollsum fra `jobs.digest(rules.effective(draft.payload))` for den autoriserte revisjonen. Beregn lokalt. Bare kontrollsummen brukes her. |
| `issued_at`, `expires_at` | ISO 8601 med tidssone. Utløp maksimalt 24 timer etter utstedelse. Sett av tid til sletting før absolutt frist. |
| `tasks` | Liste med samme rekkefølge som innstillingen. Maksimalt ett samlet kall per valgt aktør i kjøringen. |
| `actors` | Liste med én rad per unik nullbasert kandidatindeks. Kun `EXTENDED` for identifiserbare virksomheter uten kildekonflikt. |

Hver virksomhet krever `ordinal`, nøyaktig offentlig `name`, kontrollert
HTTPS-kilde `url`, `provenance` lik `INDEPENDENT_PUBLIC_BUSINESS`, boolsk
`require_website` og `excerpts` med korte kontrollerte norske utdrag på
inntil 400 tegn hver. Sett `require_website` til sann der nettstedet først
må bekreftes på kortet. Sen bekreftelse låser opp samme forhåndsklarerte
grunnlag. Endret domene eller annen virksomhet sperrer det.

For trinn 2 kan `identity` inneholde kandidater med `evidence` og `fields`.
Tillatte felt er kontrollert `org_number`, `website` på kildens domene og
godkjente profiladresser for støttede sosiale kanaler. Trinn 3 kan dessuten
ha `categories` med gyldige par av `category` og `subcategory` fra gjeldende
importskjema. Alle valg må være selvstendig klarert. Ingen fritekst fra
modellen, genererte profiler, frie påstander eller bildevurdering er åpnet.
For lange og ugyldige pakker gir ingen tilbud.

## Fra samtykke til manuelt feltvalg

Forhåndsvisningen gir egen modellramme og utvalg ved siden av Brave.
Samtykke grupperes ved analysestart. De to tillatelsene kan velges hver for
seg. Uten eksplisitt modellvalg opprettes ingen modelloppgave.
`POST analysis/selection/` med formål `MODEL` ber om behandling av godkjent
kort. `GET review/<ordinal>/model/` leser status. Kontroll av avtale, tilgang,
fil, revisjon, identitet og pakke skjer også i arbeideren før og etter kall.
Identitetstvil og manglende bekreftet nettsted bruker ingen plass.

Den ordinære arbeideren deler to samtidige plasser med øvrige leverandører.
Høyst én plass kan tilhøre modellen. Bare det klarerte navnet, lokale
kandidat-ID-er og de tillatte alternativene går ut. Transporten er låst til
`eu.api.openai.com/v1/responses`, `gpt-5.4-mini-2026-03-17`, strengt skjema,
ingen verktøy, ingen historikk, `store=false` og 20 sekunder. Den frosne
analysen endres aldri. Den eldre syntetiske analysestien for modellstrukturering
får ingen ekstern transport. Råd og avståelser er tillegg til kortet.

I `STAGING_JOB` kan `MODEL_SOURCE` hente en verdi fra det konkrete
tilbudet etter ny kontroll. Serveren godtar bare kilde-ID og felt med
gjeldende revisjon og eventuelt CRM-feltstempel. For valgte felt beholder
utkastets gjennomgangshistorikk verdien og den godkjente offentlige
kildeadressen (`model_url`) etter at forslagene utløper. Serveren henter
adressen fra pakken. Modellen velger aldri CRM-identitet,
kontakt, publisering eller godkjenning. Hele prøvejobben er sperret for
fullføring til CRM og publisering. Ved analysestart gjelder sperren også
når redaktøren velger bort KI eller utvalget er tomt. Den består ved ny
revisjon, utløp og avstenging.
Sluttplanen viser `model_trial=true` uten godkjennbar versjon.
Vanlig tilgang, feltkonflikter og [retensjon](IMPORT_V2_RETENTION.md) gjelder.

## Regnskap og stans

| Aktivt trinn | Maks kall | Inndata / utdata | Reservasjon per kall | Maks USD |
|---|---:|---:|---:|---:|
| Utdrag | 100 | 3 000 / 400 | 4 455 mikro-USD | 0,4455 |
| Med virksomhetsalternativer | 5 | 6 000 / 700 | 8 415 mikro-USD | 0,042075 |
| Med kategori | 5 | 5 000 / 900 | 8 580 mikro-USD | 0,042900 |

Hver forespørsel belastes én gang i høyeste aktiverte trinn. Den ene
stagingpakken kan inneholde høyst fem aktører. Samme kort får aldri et
nytt kall i samme analyse for å gå videre til en annen oppgave. De tre
uavhengige regnskapstakene summerer til 0,530475 USD, under samlet grense
på 10 USD. Første trinn holder seg under 0,50 USD. De øvrige 295 plassene
i hvert av trinn 2 og 3, bildetrinn og blindprøve er stengt. Prisgrunnlag er
0,75 og 4,50 USD per million tokens med 10 prosent regionalt påslag.
Applikasjonen bruker byteantall i hele forespørselen med tillegg for innramming
som konservativ kontroll. Bekreft faktiske leverandørgrenser før bruk.

`crm_importmodelbudget` reserverer full kostnad i låst transaksjon før kall.
`accounted` avstemmes med oppgitte tokens, avrundet opp til hele mikro-USD.
Ukjent utfall teller fullt. Ingen frigivelse av brukte plasser, automatiske
omforsøk eller nullstilling ved ny jobb, endret pakke, omstart eller sletting.
Uventet modell eller overskredet tokenramme med rapportert bruk sperrer nye
reservasjoner. Oversikten varsler ved minst 75 prosent av trinnets kall.
Kontroller også regnskap før og etter hver avgrensede prøve.

```sql
SELECT tier, calls, confirmed, calls - confirmed AS unknown,
       reserved / 1000000.0 AS usd_reserved, accounted / 1000000.0 AS usd_accounted,
       halted
FROM crm_importmodelbudget ORDER BY tier;

SELECT status, count(*) AS cards,
       count(*) FILTER (WHERE expires_at <= now()) AS expired,
       round(avg(elapsed_ms)) AS mean_ms
FROM crm_importmodeloffer WHERE status <> 'CLOSED' GROUP BY status ORDER BY status;
```

`crm_importmodeloffer` inneholder midlertidig tillatelse, bindinger, status,
valgt lokal ID og årsakskode. Ingen råtekst eller råsvar lagres der.
Antall `EXHAUSTED` viser hvor mange ellers kvalifiserte kort som ble
stanset av regnskapet. Bare en uavhengig redaksjonell vurdering kan
fastslå hvor mange av dem som ville gitt et nyttig forslag.
Stagingarbeideren rydder utløpte rader ved hjerteslag. Ett tomt `CLOSED`-stempel
per kjøring holder jobben sperret for fullføring frem til jobbsletting. Det
har ingen aktørindeks fra jobben, kilde, tider fra prøven eller svar. Tilgang sperres
ved selve fristen. Fjern pakken i det private lageret og avslutt den
isolerte prøven straks vurderingen er ferdig. Arbeideren sletter ikke
operatørens fil. Verifiser at ingen midlertidige rader eller filkopier
gjenstår. All sletting av jobben beholder det anonyme regnskapet.

Ved avvik deaktiveres nøkkelen hos leverandøren og fjernes fra arbeideren.
Stans arbeideren, sett tom `IMPORT_MODEL_SCOPE` i begge prosesser og
kontroller på nytt etter omstart. Avstem alle tapte svar og bruk etter
siste sikkerhetskopi før eventuell gjenåpning. Ved tilbakeføring beholdes
0076 og regnskapet. Sperr tilgang til prøvejobber ved tilbakeføring til kode
som mangler fullføringssperren. Ikke nedmigrer en brukt regnskapstabell.
Gjenopprett i karantene uten nøkkel, arbeidere eller eksterne oppslag.
