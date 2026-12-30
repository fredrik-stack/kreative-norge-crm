# Felles prøvebudsjett for Brave i staging

[Eierbeslutningen 30. desember i ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
gir en kumulativ ramme på **250 USD** gjennom utvikling, test og staging.
Ved bekreftet pris 5 USD per 1 000 kall gir det **50 000 reservasjoner for
bilder og nett til sammen**. OpenAI har egen ramme uten overføring.
Ingen automatisk nullstilling ved månedsskifte,
deploy, nytt utkast, utgått svar eller sletting av en import.

## Drift etter aktivering 29. desember 2026

Aktiv på staging fra b0c34a9. Bryteren er satt i kjørekonfigurasjonen
for både API og arbeider via Compose-overstyring. Ved nyoppretting må
samme overstyring videreføres og faktisk verdi kontrolleres i begge.
Ikke forutsett at den ligger i miljøfilen. Bevar samme regnskap.

Etter migrasjon 0078 gir applikasjonen et driftsvarsel i
`crm.services.brave_budget` ved varig reservasjon nummer **37 500
(187,50 USD)**, både fra nett- og bildesøk. Operatørprøven returnerer
også varsel fra og med denne grensen. Drift følger opp loggen og varsler
eier. Den separate timekontrollen via SSH ble oppdatert 30. desember og
leser begge tabellene og OpenAI-regnskapet. Kontrollen ble verifisert mot
276 nye og fire eldre debeter uten uavklarte plasser. Krever tilgjengelig
driftsmaskin og SSH. Følg opp dersom målingen uteblir.
Appvarselet er ingen bekreftelse på at en ekstern melding er mottatt.

## Før oppstart

1. Ta ordinær verifisert sikkerhetskopi. Kontroller at alle API-prosesser og
   arbeidere bruker samme database, nøkkel, eier og stagingadresse. Stans
   betalte oppslag mens kode, skjema og innstillinger endres.
2. Kontroller tellingene i begge tabeller før migrering og etterpå.
   0078 etter 0077 utvider primærnøkkelen på `crm_bravetrialreservation`
   fra smallint til integer før `brave_trial_limit` endres til 1–50 000.
   PostgreSQLs smallint stopper ved 32 767. Sett av tid til eksklusiv
   tabellås under denne atomiske skjemaendringen. Ingen datamigrering,
   nye nøkler, endrede tilganger eller tilbakefylling. Eksisterende
   unikhetskrav, skjerming og formål beholdes. Velg aldri falsk migrering.
3. Kontroller tellingene nedenfor før aktivering. Stopp ved avvik eller
   usikkerhet om forbruk, og avstem mot leverandørens oversikt.
4. Sett `BRAVE_SHARED_BUDGET_ENABLED=true` i **både API og arbeider**.
   Standard er av. Prøven krever staging som `PUBLIC_SITE_ORIGIN`,
   `BRAVE_IMAGE_SEARCH_USER_ID` for den autoriserte aktive eieren og
   konfigurert nøkkel. Alle vanlige tilgangskrav for bilder og
   [virksomhetssøk](IMPORT_SITE_SEARCH.md) gjelder fortsatt. Bryteren
   alene starter ingen oppslag.

Ved avskrudd utvidelse før første reservasjon gjelder de tidligere grensene.
Etter første reservasjon stanser betalte Brave-oppslag i staging dersom
utvidelsen slås av. Oppstart med feil opprinnelse eller uten korrekt
eierkonfigurasjon gir ingen utvidet tilgang.

## Hva koster et kall

Et nettsøk eller bildesøk bruker én plass, også ved avbrudd. For nettet
finnes inntil tre ulike formål per aktør i samme analyse. OFFICIAL bruker
det kontrollerte offentlige navnet, SOCIAL avgrenser til Instagram,
Facebook, YouTube, TikTok og LinkedIn, og REFINED legger til ordene
«offisiell kontakt Norge».
Frie søketillegg fra importfila eller klienten er ikke tillatt. Privat
overlapp kontrolleres også for de utvidede spørringene. Tidligere
OFFICIAL-uttak i 20-prøven sperrer gjentakelse. Samme navn eller
organisasjonsnummer deler grense per analyse. Identisk spørring bruker
ikke en ny plass. Forhåndshenting krever særskilt godkjent utvalg.

Brave-treff gir ingen direkte feltoverføring. Nettsted vises som domene.
Sosialt treff vises som tekst med HTTPS-adresse til profilen. Kjente
sporingsparametre fjernes. Identitetsbærende Facebook-ID beholdes.
Resultatene vises i høyst to minutter.
Kontroller en uavhengig kilde før manuell registrering.

Bildesøk fra Editor, opprettingsutkast, arbeider og manuell fornyelse går
gjennom samme tellende transport. Eieren må fortsatt ha riktig tilgang til
det aktuelle kortet. Gjeldende bilderegler for personvern, valg av bilde,
rettigheter og tidsbegrensning gjelder uendret.

## Regnskap, feil og tilbakeføring

En kort PostgreSQL-lås tildeler neste plass etter kontroll av begge
tabeller. `site_search.search` skriver enten i den tidligere 20-prøven
eller fellesregnskapet. Derfor summeres høyeste ID fra hver tabell.
Fire gamle og 276 nyere reservasjoner tilsvarer eksempelvis 1,40 USD
reservert og 49 720 plasser igjen. Før
utsending er reservasjonen varig. Nettsøk reserveres i den autoriserte
gjennomgangstransaksjonen. Bildesøk bruker en egen kort transaksjon i
samme database fordi Editor kan rulle tilbake etter at et søk er betalt.
Ingen tellerlås holdes under nettverkskallet. En aktiv LEASED gir
midlertidig venting. Utgått LEASED, FAILED, ukjent status eller hull
i nummerserien stanser alle nye Brave-reservasjoner. Et sent svar etter
fristen kan ikke åpne rammen. FOUND, EMPTY, RATE_LIMITED og REVOKED
beholdes med full reservasjon. Ledig beløp alene gir ingen tillatelse.
Ved mistanke om dobbeltbelastning, ukjent pris eller fakturaavvik,
stans tjenesten og avstem mot leverandøren. Ingen automatisk gjenåpning,
statusretting eller gjentakelse etter ukjent belastning.

Tabellen inneholder plassnummer, formål, tidspunkt, tidsgrense, status,
varighet og antall godkjente treff fra transporten. Bare nettsøk har
hemmelig nøklede kontrollsummer for å avverge dubletter. Ingen bruker,
jobbhenvisning, søketekst, domener, treff, URL-er eller bilder lagres
i regnskapet. Antall treff viser verken relevans eller bruk. Forbruk
beregnes konservativt ut fra høyeste reserverte plass. Tell også tapte
svar. En billett med LEASED etter fristen har ukjent utfall.

```sql
WITH ledger AS (
  SELECT 'shared' AS scope, id, outcome, lease_until FROM crm_bravetrialreservation
  UNION ALL
  SELECT 'legacy', id, outcome, lease_until FROM crm_importsitesearch
), accounts AS (
  SELECT scope, max(id) AS high, count(*) AS rows_seen,
         count(*) FILTER (WHERE outcome NOT IN ('FOUND','EMPTY','REVOKED','RATE_LIMITED','LEASED')
           OR (outcome='LEASED' AND lease_until <= statement_timestamp())) AS unresolved
  FROM ledger GROUP BY scope
)
SELECT coalesce(sum(rows_seen), 0) AS reservations, coalesce(sum(high), 0) AS used,
       coalesce(sum(unresolved), 0) AS unresolved, coalesce(sum(high-rows_seen), 0) AS gaps,
       50000 - coalesce(sum(high), 0) AS remaining,
       coalesce(sum(high), 0) * 0.005 AS usd_reserved, coalesce(sum(high), 0) >= 37500 AS warn
FROM accounts;

SELECT purpose, outcome, count(*) AS attempts, sum(offered) AS results,
       count(*) FILTER (WHERE outcome = 'LEASED' AND lease_until <= now()) AS unknown,
       round(avg(elapsed_ms)) AS mean_ms
FROM crm_bravetrialreservation
GROUP BY purpose, outcome ORDER BY purpose, outcome;
```

Ved stans eller tilbakeføring, fjern tilgangen til Brave-nøkkelen i API og
arbeider før eldre kode kjøres. Bevar tabellen, innholdet og historisk
20-prøve. Før eventuell gjenåpning må regnskapet kontrolleres også mot
forbruk etter siste sikkerhetskopi. Hvis tellegrunnlaget er usikkert,
hold oppslag avstengt. Foretrekk tilbakerulling av kode med 0078 beholdt.
Nedmigrering til 0077 krever at ingen ID overstiger 5 000. En høyere
ID skal gi avslag på hele nedmigreringen. Ikke slett reservasjoner eller
endre nummer for å passere en gammel grense.

`crm.test_brave_trial` bruker syntetiske svar og tester konkurranse om siste
plass, avbrudd, 429/feil i eksisterende transporttester, gammel historikk,
personvern og tilbakerulling av en ytre transaksjon.
