# C3 · Eksterne oppslag i ordinær Editor

[ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
gjelder også eldre innganger. Personer behandles lokalt. For ENK og
underenheter under ENK kan redaktøren bruke fil, CRM, manuell registrering,
egen bildeopplasting og avgrenset BRREG-kontroll av foretaket. Ingen
modellbruk, nettsidehenting eller eksternt bildesøk.

## BRREG

Bruk organisasjonsnummer ved kjent nummer, ellers et tydelig foretaksnavn.
En importert person eller et fakturaforhold er ikke et søkegrunnlag.
Registrert navn, nummer, enhetstype, organisasjonsform og relevant status
kan vises for ENK eller uavklart form. Adresse, kommune, nettside og kontakt
fra slike treff skal ikke følge med. Et BRREG-treff gir ingen automatisk
klarering. Det samme gjelder en innlimt lenke.

## Midlertidig klarering av bilder i staging

For en **lagret** aktør der ekstern bildeinnhenting er godkjent, må drift
først bekrefte kontor, aktør, virksomhetsnavn, nummer og aktiv juridisk
form mot BRREG. Kontroller også overordnet enhet ved underenhet. Avstå ved
ENK, personnavn, motstrid, ukjent form eller usikker identitet. Bekreft
eventuelt offentlig sted og offisielt nettsted uavhengig. Ingen private
opplysninger, treff fra Brave eller personlige profiler kan brukes til dette.

Sett `EDITOR_IMAGE_CLEARANCES` i privat serverkonfigurasjon før omstart av
Editor-prosessene. Standardverdien er `[]`. Bruk en JSON-liste med nøyaktig
ett objekt per klarert kombinasjon av kontor og aktør. Ingen konkrete
aktører eller oppslagsverdier skal inn i Git.

| Felt | Krav |
| --- | --- |
| `tenant`, `actor` | Heltall for aktørens lagringskontor og lagrede aktør-ID |
| `name`, `number` | Eksakt lagret virksomhetsnavn og gyldig nisifret organisasjonsnummer som tekst |
| `website` | Eksakt lagret, klarert HTTPS-adresse uten brukerinfo, port, spørring eller fragment. Tom streng ved manglende adresse |
| `form` | Kontrollert kode fra positivlisten i `crm/services/editor_brreg.py` |
| `parent` | `null` for hovedenhet. For BEDR eller AAFY kreves et objekt med egen `number` og godkjent `form` for overordnet enhet |
| `place` | Kontrollert offentlig stedsnavn eller tom streng |
| `issued`, `expires` | ISO 8601-tidspunkter med tidssone, maksimalt 24 timer fra kontroll til utløp |

Kontroller at den aktuelle aktøren får bildehandlingene i Editor og at
en uklarert aktør fortsatt har manuell opplasting. Eksisterende tilgang,
bildetilhørighet, tjenestetilgang og budsjett gjelder i tillegg. Bare
klarert navn, eventuelt sitert, eller navn med klarert sted, «logo» eller
«profilbilde» kan brukes ved bildesøk. Direkte bilde-URL må være på det
klarerte nettstedet. Opprettelsesutkast har ingen lagret identitet og
bruker manuell opplasting.

Ved endret grunnlag eller tvil, fjern raden og last konfigurasjonen på nytt
i alle prosesser. Bekreft at bildesøk er sperret. Utløp, endret identitet
eller endret klarering sperrer også tidligere signerte søkeresultater.
Lagrede bilder, eksisterende jobber og redaksjonelle valg endres ikke.
Klarering i Editor og klarering i Import 2.0 er separate.

## Eldre innganger

Den eldre importens modell- og nettsideoppslag og automatisk oppfriskning
av Open Graph for aktører er stengt. Eldre innstillinger eller tvungen
oppfriskning åpner dem ikke. Lokale regler og eksisterende data er bevart.
Testene i `crm/test_editor_c3.py` bruker syntetiske aktører og erstattede
transportfunksjoner, uten eksterne oppslag.
