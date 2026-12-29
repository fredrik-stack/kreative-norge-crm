# CRM-treff i Import 2.0

[Eierbeslutningen 29. desember i ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
bevarer den fryste analysen. Gjennomgangen supplerer den med aktuelle,
tilgjengelige CRM-treff i samme delingsdomene. Å åpne trefflisten eller
søke i CRM bruker ingen eksterne oppslag og skriver ingen profiler.

## Identitet og støtte

- «Finnes i CRM» betyr at redaktøren har valgt en fortsatt gyldig
  eksisterende profil. Ett eller flere navnetreff alene er forslag.
- Visningsnavn og opprinnelig kilde bevares. Treffnøkler sammenligner
  også skrivemåter med og uten selskapsendelse, skilletegn,
  ordmellomrom, aksenter og norske bokstavvarianter. For personer kan
  fornavn og etternavn stemme selv om et mellomnavn er utelatt.
- Treff på organisasjonsnummer, nettsted eller kontaktverdier beholdes.
  Ulike gyldige organisasjonsnumre krever egen avklaring. Samme telefon,
  e-post eller navn gir ingen automatisk sammenslåing.
- Sted og kommune gir støtte ved samsvar med tilstrekkelig geografisk
  kontekst. Ved to navnelike aktører kan dette endre rekkefølgen.
  Når en eksisterende aktør blir valgt, kontrolleres aktuelle personer
  mot aktive relasjoner for kontoret. Å velge aktør velger ingen person.

## Fra søk til fullføring

«Søk i CRM» er tilgjengelig også ved tom treffliste. Oppgi 2–255 tegn av
navnet. Søket bruker Editors delte navneoppslag med samme arkivavgrensning,
sortering og maksimum 50 treff. Presiser søket ved avkorting. Skillet
mellom eget kontor og en mulig ny kontortilknytning vises uten å gi
tilgang til andre kontorers private data.

Et søketreff kan velges bare for aktuell kandidat, analyse, reviewer,
revisjon, profilversjon og kontortilknytning. Søketeksten inngår ikke
i avgjørelsen. Valget av eksisterende profil bindes til CRM-ID og
profilversjon. Vanlig feltavklaring, tilgang til bilder, kontroll av
offentlige konsekvenser og samlet fullføring gjelder fortsatt.

Ved gjenåpning kan en eldre jobb få treff som den første analysen manglet.
Fortsett med gyldige valg. En tidligere beslutning om ny profil må
vurderes på nytt dersom treffgrunnlaget er endret. Hvis en tidligere
valgt profil er endret eller utilgjengelig, stoppes godkjenningen.
Søk på nytt og kontroller profilen eller velg uttrykkelig at dette er en
annen profil. Et utgått treff faller aldri automatisk over til ny profil.
Endringer etter godkjenning kontrolleres igjen før samlet lagring.

`crm.test_import_matching_round2` prøver syntetiske navnepar,
nummerkonflikt, to kommuner, tilknytning, ulik kontortilgang,
manuelt treff ved nullresultat, eldre fryst analyse og samme CRM-ID etter
fullføring. Testene sier ingenting om en bestemt eiers jobb eller
om brukertesten er godkjent.
