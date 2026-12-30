# Import 2.0 – drift av en avgrenset modellprøve

## 30. desember 2026 – stående rammer for staging

[Gjeldende kostnadsrammer og bolker](IMPORT_C1_BUDGET.md) erstatter tidligere økonomiske begrensninger for nye prøver. Tidligere jobb- og tilgangsgrenser må fortsatt respekteres.

[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) gjelder hele
stagingperioden. Standard Global er vedtatt for dette grunnlaget. Nye
datatyper, endret formål og produksjon krever egne beslutninger.
[Prøveplanen](../status/IMPORT_KI_PROEVE.md) beskriver kilder, krav og
Global-priser. Konfigurasjonen er stengt som standard.

## Før kjøring

1. Bruk eget Global-prosjekt og egen prosjektnøkkel med tilgang til å lese
   modellisten og opprette Responses. Kontroller at deling til trening er av.
   Eier har avklart avtaler, behandling uten regiongaranti og
   [misbrukslogger](https://developers.openai.com/api/docs/guides/your-data/)
   i inntil 30 dager med dokumenterte unntak. Lokal sletting og
   `store=false` endrer ikke disse loggene. Gammel nøkkel røres ikke.
   Bruk skjult terminalinntasting med ekko avslått og verifisert SSH-vert.
   Send nøkkelen direkte via standardinn til en ny, eksklusiv fil utenfor
   repoet. Bare drift leser vertsfilen. Ingen nøkkel i argument, historikk,
   logger, GitHub, chat, miljøvariabler eller nettleserklienten til CRM.
2. Kontroller pris og tidligere bruk også etter gjenoppretting. Stopp ved
   ukjent saldo eller pris. Verifiser tilgjengelige modell-ID-er via
   `GET /v1/models` med den nye nøkkelen. Logg bare offentlige modellnavn
   og status. En listet modell må også lykkes i den reelle prøven.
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
5. Følg [sikkerhetskopi og gjenoppretting](BACKUP_AND_RESTORE.md).
   Etter 0076 oppdaterer 0077 bare begrensningen `import_model_tier_cap`.
   Kontroller plan, regnskap og alle eksisterende jobber før og etter.
   Ingen tilbakefylling eller omkjøring. Øv på tilbakeføring med tomt
   prøveregnskap. Ikke reverser med nye reservasjoner.

## Isolert sammenligning

Kjør `crm.services.import_v2.model_comparison.run` i én kortlivet separat
prosess på staging med verifisert kode, uten CRM-tilgang eller logger
for innhold. Sett stagingmiljø og stagingopprinnelse som nedenfor, tom
`IMPORT_MODEL_SCOPE` og debug av. Monter dedikert nøkkel som for arbeideren
og den samme varige, private katalogen på `/var/lib/import-comparison`.
Bruk aldri tom erstatningsmappe ved ny start. Verifiser at tidligere
reservasjoner ikke er tapt. Nettleser og ordinær arbeider starter aldri prøven.

Lever to separate bytefølger fra beskyttet minne. `raw` er en JSON-liste
med ti forhåndsklarerte virksomheter med fortløpende indeks fra 0 i
formatet nedenfor, kun utdrag og `require_website=false`.
`key` er fasiten, en liste med ett objekt per virksomhet hvor alle lokale
ID-er har forhåndsvurdert karakter. `READY` kan brukes direkte, `EDIT`
krever redigering, `WRONG` gjelder feil virksomhet og `WEAK` mangler
tilstrekkelig belegg. Kontroller begge mot separat fryste SHA-256-verdier
(`digest`, `key_digest`). Bruk opprinnelig innsamlingstid i hele
Unix-sekunder (`issued`) og listen over verifiserte modell-ID-er
(`models`). Fasit, kildeadresser og kontekstdata sendes aldri.

Metodene får samme tekstalternativer. Regelsammenligningen bruker
`OfficialPage` med avsnitt på en om-side. Den måler tekstvalg uten
nettinnhenting og metabeskrivelse. Modellrekkefølgen stokkes og roteres.
Den låste fasiten avgjør hvert valg uten kjennskap til modell. Skill
korrekt gjenkjent feil virksomhet fra trygg avståelse av annen grunn
og uriktig påstand om feil virksomhet. Ved kontrollert stans skilles
tidligere komplette runder fra den ufullstendige runden. Bare
summer, tid og kostnad føres. Bruk 3 000 inndata, 4 096 utdata inkludert
resonnering, `medium` og 120 sekunder per kall. Ved feil virksomhet,
ugyldig svar eller ukjent utfall stanser kjøringen. Bevar den eksklusive
filen `global-01.jsonl` og siste reservasjon. Ingen automatisk omstart.
Overvåk feltet `warning` i løpende regnskap. Varsle ved 1,50 USD.
Bare en komplett sammenligning som oppfyller [kvalitetskravet](../status/IMPORT_KI_PROEVE.md)
kan begrunne åpning av den separate jobben.

## Kildepakke og serverinnstillinger

Legg én godkjent JSON-fil på privat minnelager. Monter mappen skrivebeskyttet
for API og [ordinær arbeider](IMPORT_V2_ANALYSIS_WORKER.md). Bruk en vanlig
fil med eierlesing og uten gruppe- eller andrerettigheter. Bekreft SHA-256 av
eksakte filbytes med ansvarlig godkjenner. En kontrollsum beviser samsvar med
den klarerte filen. Manuell kildekontroll er nødvendig for faktisk opphav,
rettigheter, språk, riktighet og fravær av personopplysninger.

| Innstilling | Krav i både API og arbeider |
|---|---|
| `IMPORT_MODEL_SCOPE` | Tom verdi eller eldre `ISOLATED` stenger. `STAGING_JOB` krever at vilkårene for én ny jobb og varig bruk av valgte felt er oppfylt. |
| `IMPORT_MODEL_STAGING_JOB_ID` | Eksakt numerisk ID for den ene godkjente nye stagingjobben i Nord (`musikkontoretnord`). Tom eller avvikende verdi sperrer `STAGING_JOB`. Ingen adgang til å bytte jobb under prøven. |
| `IMPORT_MODEL_MANIFEST` | Absolutt sti til filen, maksimalt 1 MiB. |
| `IMPORT_MODEL_SHA256` | 64 små heksadesimale tegn, bundet til filens godkjente innhold. |
| `IMPORT_MODEL_TASKS` | Ved betinget videreføring på én ny jobb er valgene `EXCERPT,IDENTITY` eller `EXCERPT,IDENTITY,CATEGORY`. Høyeste trinn må ha klarert belegg. |
| `IMPORT_MODEL_ID` | Valgt modell-ID fra `crm/services/import_v2/model_rates.py`. Ingen standard eller reserveleverandør. |
| `IMPORT_MODEL_TARIFF` | Nøyaktig resultat av `model_rates.tariff(model_id)` etter separat prisbekreftelse, eksempelvis `GLOBAL_STANDARD_gpt-6.2-sol_2000_100_10000`. Uoverensstemmelse stenger. |
| Miljø | `IMPORT_WORKER_ENVIRONMENT=staging`, staging som `PUBLIC_SITE_ORIGIN`, debug av og ordinære porter for Import 2.0, analyse, utvidet berikelse og gjennomgang åpne. |

I ordinær import kan bare arbeideren ha prosjektets servernøkkel montert i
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
`api.openai.com/v1/responses`, valgt modell, Standard, strengt skjema,
ingen verktøy, ingen historikk, `store=false` og 60 sekunder. Kø og svar har hver 75 sekunders frist. Den frosne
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

| Trinn | Kall | Inn / ut | Øvre reservasjon per kall med Astra |
|---|---:|---:|---:|
| Separat sammenligning | 10 per modell | 3 000 / 4 096 | 187 840 mikro-USD |
| Jobb med virksomhetsalternativer | 5 | 6 000 / 4 096 | 211 840 mikro-USD |
| Jobb også med kategori | 5 | 5 000 / 4 096 | 203 840 mikro-USD |

Den isolerte prøven avstemmer mellom hvert kall og reserverer før
utsending. Hvert trinn har eget tak på 2 USD innenfor 10 USD totalt.
Den ordinære jobben med fem virksomheter belaster bare høyeste valgte
trinn og beholder alle reservasjoner. Ingen ny bruk av eldre
`EXCERPT`-konto. [Prislisten](../status/IMPORT_KI_PROEVE.md) gjelder
korte forespørsler uten regionpåslag. Bruk `service_tier=default`.
For GPT-6 velges [eksplisitt hurtigbuffer](https://developers.openai.com/api/docs/guides/prompt-caching/)
uten skrivepunkter. Rapporter eventuelle lesetreff til riktig sats.
Uventet skrivetillegg, tjenestenivå, modell eller ugyldig forbruk sperrer
videre bruk. Inndata avgrenses konservativt etter forespørselens
UTF-8-lengde og plass til innramming. Modell-ID, pris og kildepakke er
bundet til godkjenningen. Endring krever ny kontroll av grunnlaget.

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
siste sikkerhetskopi før eventuell gjenåpning. Ved tilbakeføring etter bruk beholdes
0077 og regnskapet. Sperr tilgang til prøvejobber ved tilbakeføring til kode
som mangler fullføringssperren. Ikke nedmigrer en brukt regnskapstabell.
Gjenopprett i karantene uten nøkkel, arbeidere eller eksterne oppslag.


Før produksjon må [den samlede vurderingen](../development/STAGING_AND_DEPLOYMENT.md#obligatorisk-beslutning-før-produksjonssetting)
være fullført. Ved fremtidig valg av Europe må prosjekt, behandling,
ZDR, eget endepunkt, nye satser og blokkerende tester tilpasses samlet.
Det er ingen automatisk veksling mellom regioner.

## Del B fra 30. desember 2026

[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) styrer denne
prøven. De gamle plassene, oppdragene og nøklene skal stå urørt. Ingen
produksjonsaktivering. Bruk den dedikerte Global-nøkkelen i en kortlivet
operatørprosess uten loggføring av forespørsler eller svar. API og nettleser
skal aldri ha nøkkelen. Monter verken Brave-nøkkel eller fasit i modellprøven.
Bruk separat prosess uten modellnøkkel for Brave. Tillat bare driftsmål.

1. Kontroller faktisk aktivering, Nord, avtalerevisjon, eier, datamiljø,
   tidligere reservasjoner og modellpriser før kjøring. Les CRM med
   tilgangskontroll og lesetransaksjon. Ikke bruk treffene i ekstern trafikk.
2. Opprett kun ved førstegangsoppsett et varig regnskap med
   `research_campaign.provision`. Ikke opprett på nytt ved manglende fil,
   tilbakeføring eller utløp. Monter regnskapet under /ledger. Første grunnlag
   er 48 296 mikro-USD og hele tidligere reservasjonen på 254 800 mikro-USD.
   Avstemt historisk bruk er 58 200 mikro-USD. Ingen dobbeltføring av den
   bekreftede delen. Nye beløp reserveres innen 25 USD, 3 holdes av til
   eiergruppene. Varsel ved 18,75. Brave har eget tak på 5 000 endelige
   reservasjoner. Start med elleve brukte. Maks 400 nye i prøven og 50
   i eierdelen. Ikke kjør både operatør og ordinær bilde-/søkejobb på samme sak.
3. Monter en operatørkontrollert, eierlesbar fil /grant/approved.json
   uten gruppetilgang, med separat SHA-256 i KN_RESEARCH_PIN. Bruk kun
   versjon fra research_web.VERSION, issued og expiry i sekunder UTC,
   owner, office, agreement, cases med plassnummer som tekst og kun
   name og place, og strategies med modell, handlingstak og utdatatak.
   Bind samme navn og sted til hvert nummer i hele forsøket. Plassene
   1–8 er kalibrering, 9–40 låst metode og 41–45 avtalt eiertest.
   Utløp og styrt sletting innen 24 timer. Ikke monter kontrollfasit.
4. Kjør research_campaign.run per klarert forsøk. Ingen betaling ved
   gjenåpning. Tell søk, åpning og tekstfunn separat. Webkontekst 128k,
   ekstra innramming 8 192, inntil 8 192 ut. Ved åtte handlinger reserveres
   440 448 mikro-USD for Sol, 1 521 792 for Astra. Hver handling avsettes
   konservativt til 10 000 mikro-USD. Avstem fakturerte søk og tokenbruk
   mot prosjektets Analytics i UTC. Oppgi forskjell mellom beregnet og
   fakturert beløp. Se [priser](https://developers.openai.com/api/docs/pricing)
   og [søkegrenser](https://developers.openai.com/api/docs/guides/tools-web-search).
5. Ved PENDING beholdes full reservasjon og videre modellkjøring stanses.
   Les prosjektets tidsavgrensede bruk, antall kall, tokenfordeling, verktøy,
   modell, cache og beløp. Bare entydig avstemming kan lukke posten, med
   opprinnelig maksimum, kontrollerte tellere og referanse til periode.
   Ukjent resultat gir aldri ny plass. Ingen omkjøring ved manglende belegg.
6. Kontroller identiteten uavhengig før feltbygging. Kjør
   research_sources.official på bekreftet full adresse og kombiner dens
   svar med det isolerte modellresultatet i research_build.build_actor.
   Operatøren kontrollerer fakta, lenker, tilhørighet, rettigheter og
   fravær av persondata før manifestet bindes. Ingen automatisk publisering.
   Ingen råtreff eller resultater fra Brave i manifestet.
7. Knytt bare den nye Nord-jobben til IMPORT_RESEARCH_STAGING_JOB_ID.
   IMPORT_RESEARCH_MANIFEST og IMPORT_RESEARCH_SHA256 skal peke på
   kontrollert, skrivebeskyttet og tidsavgrenset materiale. Bruk nøyaktig
   job_id, tenant_id, user_id, revision, basis, issued_at, expires_at,
   actors og model_id. Se kontrakt i research_package.load. Verifiser
   fravalg, utløp, godkjent utkast og sperret sluttplan. Ved avvik, fjern
   tilgangen til materialet og stopp videre forsøk. Bevar sperremarkør,
   regnskap, eierjobber og redaksjonelle valg ved tilbakeføring.
