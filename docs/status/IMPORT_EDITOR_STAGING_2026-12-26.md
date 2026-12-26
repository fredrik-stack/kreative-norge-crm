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
