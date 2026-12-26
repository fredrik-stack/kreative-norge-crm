# Inaktive importjobber i Editor

Etter 90 dager uten aktivitet får jobbeieren et varsel i «Ny importjobb»
for det aktuelle kontoret. Varslet viser den første fristen. Åpne
«Importoversikt» for å se alle aktuelle frister øverst i listen.
Tidspunktet er norsk lokal tid. Du har 30 dager fra varslingen.

- Velg «Gjenoppta» for å beholde arbeidet og deretter «Fortsett» for å
  åpne jobben. Det å lese listen gjør ingen endringer.
- Velg «Avbryt jobb» for å avslutte en egen, åpen jobb. Dialogen viser
  navnet og konsekvensene. «Behold jobben» og Escape lukker dialogen
  uten å sende en endring.
- Når du bekrefter avbrudd, kan jobben ikke gjenopptas. Arbeidsdataene
  slettes etter 30 dager. Eksisterende CRM-profiler og bilder som er i
  bruk beholdes.
- Fullførte jobber viser resultatet. Avbrutte jobber viser status uten
  mulighet for å starte på nytt. Tidligere importhistorikk er uendret.

Editor sender jobbens sist leste revisjon sammen med handlingen og
leser listen på nytt også ved tapt svar. Ved endret revisjon kontrollerer
du den nye listen før du velger på nytt. Ved usikker status velger du
«Hent lagret status». Ingen endring gjentas automatisk.

## Kontroll

`frontend/tests/e2e/import-retention.spec.ts` dekker eier og reviewer,
direktelenke til avbrutt jobb, endret revisjon, avbrudd med tapt svar,
gjenopptak og smal skjerm. Nettleserprøvene bruker syntetiske API-svar.
De dokumenterer ikke at varsling, sletting og gjenoppretting er aktivert.
Se [retensjonsbeslutningen](IMPORT_V2_RETENTION.md) for hele omfanget.
