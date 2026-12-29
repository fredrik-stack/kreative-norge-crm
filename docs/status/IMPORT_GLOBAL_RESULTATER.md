# Import 2.0 – reell modellprøve i staging

**Målt 29. desember 2026.** GPT-6.2 Sol er valgt for én avgrenset
femaktørjobb. Modellens svar er lest på nytt via tjenestelaget.
Innlogget ende-til-ende-prøve i staging og eiergodkjenning gjenstår.
[ADR-014](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) gjelder videre
for samme formål og datagrunnlag.

## Versjon og datakontroll

[PR #230](https://github.com/fredrik-stack/kreative-norge-crm/pull/230)
fikk uavhengig gjennomgang og ny kontroll etter retting av målingen av
avståelser. Alle seks jobber besto på
[PR](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52616292039)
og [main](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/52621296158).
Staging kjører `bba1a9e1eff33646fc672e7314944ba2441e76b4` med 0077.
Den første skrivepausen tok 377 sekunder. To sikkerhetskopier med
isolert gjenoppretting besto. Konfigurasjonsbyttet etter sammenligningen
tok ytterligere 13 sekunder. Den nye nøkkelen er tilgjengelig bare for
arbeideren i ordinær drift. Tidligere nøkkel forble urørt.

- Før migrering var det 11 621 rader i 111 tabeller. Én rad i
  migrasjonsloggen kom til. Ingen endring i de 64 eksisterende jobbene,
  inkludert 69 og 73. Ingen tidligere valg konvertert.
- Etter den nye prøven ble alle 11 622 tidligere rader gjenfunnet
  uendret. Tilleggene var begrenset til importtabeller. Uendret innhold i
  mediefilene, offentlig API og 123 offentlige sider med 181 personkort.
  130 aktører, 178 personer og 201 koblinger ble bevart.

## Blind sammenligning

Den dedikerte Global-nøkkelen ga HTTP 200 på modellisten. Alle fem
modell-ID-er nedenfor fungerte med Responses og strengt skjema.
[Modellkatalogen](https://developers.openai.com/api/docs/models/) og
kontolisten viste ingen nyere generell kandidat enn Astra 6.3 ved
kontrollen. Eldre Sol- og Astra-varianter ble ikke tatt med som ekstra
kandidater. Modell-ID-ene for GPT-6 er navngitte versjoner uten eget
datert øyeblikksbilde i kontolisten. Gjenta kontroll ved leverandørendring.

Hver metode fikk samme ti virksomheter med korte, selvstendig formulerte
tekstalternativer. Fasit var låst før første kall og vurderte valgene uten
modellnavn. Den eksisterende avsnittsregelen fikk tekstene som en
om-side. Ingen nettinnhenting eller metabeskrivelse i denne sammenligningen.
Åtte saker hadde et alternativ klart for bruk. Én gjaldt en annen
virksomhet, én hadde for lite informasjon. Dette er en kontrollert prøve
av valg mellom tekster. Den måler ikke fritekstskriving.

Alle fikk `medium`, 3 000 inndata, 4 096 utdata inkludert resonnering
og 120 sekunder. Rekkefølgen ble stokket og rotert. 50 av 50 gyldige
svar, uten avkorting, tidsavbrudd eller omforsøk. Alle fem modellene
kjente igjen feil virksomhet og avsto også ved svakt belegg. Ingen
valgte feil virksomhet eller et udokumentert utsagn.

| Metode | Brukbar uten endring av 10 | Krever redigering | Riktig avståelse | Median / p95 i ms | USD | USD per brukbar |
|---|---:|---:|---:|---:|---:|---:|
| Avsnittsregel | 3 | 0 | 2 | – | 0 | 0 |
| gpt-5.4-mini-2026-03-17 | 7 | 1 | 2 | 1 313,5 / 2 720 | 0,007159 | 0,001023 |
| gpt-6-luna | 8 | 0 | 2 | 894 / 1 834 | 0,000813 | 0,000102 |
| gpt-6.1-terra | 8 | 0 | 2 | 1 533,5 / 2 995 | 0,005024 | 0,000628 |
| gpt-6.2-sol | 8 | 0 | 2 | 810,5 / 1 502 | 0,006948 | 0,000869 |
| gpt-6.3-astra | 8 | 0 | 2 | 1 818 / 3 622 | 0,028352 | 0,003544 |

Regelen overså fem brukbare alternativer. Sol ga **50 prosentpoeng**
høyere andel brukbare forslag uten økt feilrate, over kravet på ti.
Sol, Luna, Terra og Astra valgte de samme ferdigformulerte tekstene.
Norsk kvalitet og relevans skiller dermed ikke disse fire. Sol hadde
lavest median og p95. Med ti svar per modell er p95 høyeste observerte
tid, og forskjellen til Luna er usikker. Luna var rimeligst. Det er
foreløpig ingen dokumentert kvalitetsgevinst ved å bytte modell per
oppgave eller bruke Astra som ekstra kontroll.

## Fem komplette grupper hos Nord

Eier godkjente én ny prøve. Den ble klargjort gjennom de ordinære
domenetjenestene med kontroll av kontor, rolle, avtale, revisjon og
kildegrunnlag. Handlingene ble utført av driftsoperatør på eiers mandat
og er knyttet til eierkontoen. Ingen personlig nettleserøkt ble brukt.
De fem offisielle kildene var holdt utenfor sammenligningen. Prøven har
seks syntetiske kontaktpersoner, seks koblinger og sju steder. Ingen
kontaktopplysninger, CRM-data, interne opplysninger, bilder eller
Brave-resultater ble sendt til modellen.

Fire nye identitetsforslag. Ett eksisterende treff krevde et valg.
Operatøren kontrollerte én offentlig profil med samsvarende navn,
kontorspesifikk nettadresse og ingen konflikt før valg i utkastet.
Ingen feltforslag er tatt i bruk. Alle fem kort står åpne. Stedsvalg
gjenstår for redaktøren. Prøven er sperret for fullføring og publisering.

Etter gruppevalg ble alle fire analyseoppgaver fullført. Oppslag ble
startet via samme gjennomgangstjeneste som kortene bruker. Den ordinære
arbeideren utførte ett samlet kall per aktør med Sol. Serverens tider
var 893–2 289 ms, median 1 975 ms. Gjenlesing returnerte valgbare forslag
på fem kort uten nytt kall. Tiden omfatter ikke redigering eller venting
frem til visning i nettleseren.

| Oppgave | Resultat | Begrensning |
|---|---|---|
| Beskrivelse | 5 av 5 valgte det klarerte utdraget | Ett tilgjengelig utdrag per aktør |
| Kategori | 5 av 5 valgte riktig alternativ blant to | Fire konsertarrangører og én musikkbransje |
| Nettsted og profiler | 1 av 5 ga nettsted. Fire svar oppga utilstrekkelig belegg | Den kombinerte vurderingen krever dokumentasjon av juridisk arrangør. Ingen sosiale profiler ble foreslått. |
| CRM-identitet | Behandlet i ordinær matching | Modellen velger aldri CRM-profil |
| Bilde | Ingen modellbehandling | Utenfor mandatet |

**Anbefaling.** Behold Sol for denne prøven. Skill belegg for egne
domener og profiler fra belegg for juridisk arrangør i en senere
kontrollert sammenligning. Undersøk også feil arrangør, arena,
billettformidler og uoffisiell profil. Krever egen avklaring av nytt
utvalg og eventuelle ekstra kall utover gjeldende jobb. Ingen
konklusjon om beste modell for identitet, profiler, kategori eller bilde.
Ikke send de samme fem på nytt.

## Kostnad, gyldighet og neste kontroll

Beløpene er beregnet fra rapportert bruk med
[Global-satsene](IMPORT_KI_PROEVE.md#global-priser-og-rammer), avrundet
oppover per kall. Faktura er ikke kontrollert. Sammenligningen brukte
0,048296 av 2 USD. Jobben brukte 0,009904 USD. Samlet 0,058200 av
10 USD. Alle fem kallplassene er brukt. Varsel kom ved fjerde kall.
Brave hadde 4 989 av 5 000 plasser igjen ved målingen. Ingen nye
Brave-kall i serverprøven. Brave har eget tak på 25 USD.

Forslagene i denne jobben utløper **30. desember 2026 kl. 21.41 norsk tid**.
Kildefilen har separat tidsstyrt sletting innen 24 timer. Kontroller
sletting, arbeiderens opprydding og beholdt fullføringssperre ved
utløp. Stagingbeslutningen om Global varer videre. Se
[driftsveiledning](../operations/IMPORT_MODEL_TRIAL.md).

Lokal Chromium med simulert Sol bekreftet samtykke, forslag, valg av
beskrivelse, lagring og gjenåpning med kilde. Tilkobling til både ny
og åpen Chrome-fane for staging ble avvist fordi Codex-appen manglet
nettverkspolicy. Kontroller synlige kort, kanalvalg, bilder, automatisk
forhåndshenting, lagring og gjenåpning i en innlogget nettleser før
samlet eiertest. Eiertesten er ikke godkjent. Fordeling mellom kontorer
er fortsatt utsatt.
