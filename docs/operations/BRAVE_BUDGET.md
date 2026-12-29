# Felles prøvebudsjett for Brave i staging

[Eierbeslutningen 29. desember i ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
gir en samlet ramme på 25 USD. Ved bekreftet pris 5 USD per 1 000 kall
tilsvarer det **5 000 reservasjoner for bilder og nett til sammen**.
Rammen gjelder hele prøven. Ingen automatisk nullstilling ved månedsskifte,
deploy, nytt utkast, utgått svar eller sletting av en import.

## Drift etter aktivering 29. desember 2026

Aktiv på staging fra b0c34a9. Bryteren er satt i kjørekonfigurasjonen
for både API og arbeider via Compose-overstyring. Ved nyoppretting må
samme overstyring videreføres og faktisk verdi kontrolleres i begge.
Ikke forutsett at den ligger i miljøfilen. Bevar samme regnskap.

Eier har videreført samlet ramme. Et periodisk varsel kontrollerer
høyeste reserverte plass hver time og varsler ved første måling på
minst 3 750 av 5 000 (18,75 USD). Målingen krever tilgjengelig
driftsmaskin og SSH. Den kan være forsinket. Applikasjonen stopper
uavhengig ved 5 000. Verifiser med spørringene nedenfor ved driftsavvik.

## Før oppstart

1. Ta ordinær verifisert sikkerhetskopi. Kontroller at alle API-prosesser og
   arbeidere bruker samme database, nøkkel, eier og stagingadresse. Stans
   betalte oppslag mens kode, skjema og innstillinger endres.
2. Kjør ordinær migrering. Etter 0073 oppretter 0074 én tom tabell
   `crm_bravetrialreservation`. Ingen tilbakefylling eller endring av
   `crm_importsitesearch`, CRM-profiler eller tidligere importvalg.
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
det kontrollerte offentlige navnet, SOCIAL avgrenser til Instagram og
Facebook og REFINED legger til ordene «offisiell kontakt Norge».
Frie søketillegg fra importfila eller klienten er ikke tillatt. Privat
overlapp kontrolleres også for de utvidede spørringene. Tidligere
OFFICIAL-uttak i 20-prøven sperrer gjentakelse. Samme navn eller
organisasjonsnummer deler grense per analyse. Identisk spørring bruker
ikke en ny plass. Forhåndshenting krever særskilt godkjent utvalg.

Brave-treff gir ingen direkte feltoverføring. Nettsted vises som domene.
Sosialt treff vises som tekst med HTTPS-adresse til profilen, uten
spørringsparametere eller fragment. Resultatene vises i høyst to minutter.
Kontroller en uavhengig kilde før manuell registrering.

Bildesøk fra Editor, opprettingsutkast, arbeider og manuell fornyelse går
gjennom samme tellende transport. Eieren må fortsatt ha riktig tilgang til
det aktuelle kortet. Gjeldende bilderegler for personvern, valg av bilde,
rettigheter og tidsbegrensning gjelder uendret.

## Regnskap, feil og tilbakeføring

En kort PostgreSQL-lås tildeler neste plass i området 1–5 000. Før
utsending er reservasjonen varig. Nettsøk reserveres i den autoriserte
gjennomgangstransaksjonen. Bildesøk bruker en egen kort transaksjon i
samme database fordi Editor kan rulle tilbake etter at et søk er betalt.
Ingen tellerlås holdes under nettverkskallet. En utløpt reservasjon
frigjør samtidig kapasitet, uten å gi ny kostnadsramme. Ved tapt svar
eller ukjent utfall gjentas oppslaget ikke automatisk.

Tabellen inneholder plassnummer, formål, tidspunkt, tidsgrense, status,
varighet og antall godkjente treff fra transporten. Bare nettsøk har
hemmelig nøklede kontrollsummer for å avverge dubletter. Ingen bruker,
jobbhenvisning, søketekst, domener, treff, URL-er eller bilder lagres
i regnskapet. Antall treff viser verken relevans eller bruk. Forbruk
beregnes konservativt ut fra høyeste reserverte plass. Tell også tapte
svar. En billett med LEASED etter fristen har ukjent utfall.

```sql
SELECT count(*) AS reservations, coalesce(max(id), 0) AS used,
       5000 - coalesce(max(id), 0) AS remaining,
       coalesce(max(id), 0) * 0.005 AS usd_reserved
FROM crm_bravetrialreservation;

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
hold oppslag avstengt. Nedmigrering er bare prøvd med tom tabell i
isolert PostgreSQL 16. Å fjerne en brukt tabell ville miste regnskapet.

`crm.test_brave_trial` bruker syntetiske svar og tester konkurranse om siste
plass, avbrudd, 429/feil i eksisterende transporttester, gammel historikk,
personvern og tilbakerulling av en ytre transaksjon.
