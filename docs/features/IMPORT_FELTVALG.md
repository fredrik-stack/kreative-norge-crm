# Feltvalg og retting i Import 2.0

**28. desember 2026** · Se [prøverapporten](../status/IMPORT_BRUKERTEST_2026-12-28.md) for isolerte prøver, staging og eierprøve. Se [ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md) og [stedsvalg](IMPORT_STED.md).

## Velg kilde

- **Kreative Norge-importpakke** bruker de faste arkene og kolonnene i standardmalen. Kontroller antall i pakken før du fortsetter. Feltvalg i en standardpakke kan ikke omdefineres i Editor.
- **Egen CSV eller XLSX** brukes også for eksport fra Checkin. Dra én fil til Importfil eller bruk Velg fil. Kontroller filnavn, format og jobbnavn. Bytt fil før lagring ved behov. Grensen er 20 MB. Et manuelt jobbnavn beholdes når filen byttes.
- **Google Sheets** gir en kopi av de valgte fanene. Når jobben er lagret, brukes denne kopien ved gjenåpning og retting. Ingen ny pålogging hos Google er nødvendig for å lese en allerede lagret kopi. Endringer i originalarket kommer ikke inn i kopien.

Ved feil i en egen Excel-fil oppgir Editor manglende overskrift eller den doble overskriften og kolonnene. Tom formatering ytterst til høyre ignoreres bare når alle verdiene i disse kolonnene er tomme i hele arket. En verdi i H30 krever overskrift i H selv om H2 er tom. Tomme mellomkolonner flyttes aldri. Kravene til formler, filgrenser og standardpakke gjelder fortsatt.

## Kontroller mapping

Velg faner og kontroller «Hva inneholder fanen …?» for hver fane. En tydelig overskrift som «Personnavn» eller «Aktørnavn» gir et forslag. «Navn», «E-post» og «Telefon» alene avgjør ikke hvem opplysningene tilhører.

| Kilde | Handling |
| --- | --- |
| Deltakerliste | Velg **Bare personer**. Kontroller at Navn, E-post og Telefon følger personen. Flere e-post- og telefonkolonner kan brukes samtidig. Tomme kontaktceller gir ingen kanal. |
| Virksomhetsliste | Velg **Bare aktører**. Kontroller aktørnavnet og velg høyst én offisiell e-post og telefon per aktør på raden. En kontaktopplysning eller nøkkel alene kan ikke danne en aktør. |
| Blandet liste | Velg **Både aktører og personer**. Kontroller navnene og hvem hver kontaktkolonne tilhører. Velg «Avklar per rad» hvis eieren varierer. Du kan utelate én kontaktverdi. Kontroller også hvem et sted gjelder og om det er grunnlag for en kobling. |
| Sted og Fylke | Bruk begge på samme stedsrad. Stedet følger valgt profil. Adresse foreslås utelatt. «Hvor vil du delta?» er et påmeldingsvalg og kan ikke brukes på profilen. |
| Nasjonale telefonnumre | Velg riktig utvalg i Jobbregler og kontroller telefonland for numrene som trenger det. Et nummer med eksplisitt landskode fra kilden beholder landskoden. Kildens råverdi forblir tilgjengelig. |

I en blandet fane svarer du også på «Hva betyr hver rad?». Forslaget bygger på de valgte navnekolonnene. Kontroller eksempelet fra arket.

- **Aktører med kontaktpersoner** knytter personen på raden til aktøren på samme rad selv når tittelen er tom eller mangler. En enslig profil forblir alene. Editor henter aldri den manglende profilen fra forrige rad.
- **Uavhengige aktører og personer** gir separate profiler. Utelat eventuelle koblingsfelt som tittel. Et varsel om null koblinger minner deg på å kontrollere valget.

Bruk kilde-ID når samme aktør eller person står på flere rader. Gjentatte kontaktverdier for samme person og aktør gir én tilknytning. Ved like navn uten ID må du avklare hvilke opplysninger som hører sammen. Velg **Behold som separate profiler** for navnebrødre. Motstridende kildehenvisninger må rettes.

Kontroller antall personer, aktører, koblinger, stedstilknytninger, personkontakter og hovedkort. Tallene gjelder hele kilden før utvalg og sammenligning med CRM. Fem forskjellige aktører med hver sin kontaktperson gir fem hovedkort. De samme radene gir ti hovedkort når profilene skal stå hver for seg. En liste med elleve deltakere og én telefon og e-post per person skal gi elleve personer, 22 personkontakter og ingen aktører eller koblinger. Velg **Bekreft mapping og fortsett** når antallet stemmer. Feltvalget gir ingen egen tillatelse til eksterne søk.

Automatisk eksternt aktørsøk krever tydelig virksomhetsgrunnlag. Eksempelvis må en egen liste ha riktig profiltype og et identifiserbart aktørnavn fra en kolonne som «Aktørnavn», «Virksomhet» eller «Organisasjon». Å velge Aktører for en generell «Navn»-kolonne er ikke tilstrekkelig. Se også [vilkårene for nettsøk](../operations/IMPORT_SITE_SEARCH.md).

## Rett en eksisterende jobb

1. Åpne den lagrede jobben. Velg **Mapping** fra Jobbregler eller **Rett feltvalg** fra Gjennomgang. Eldre Checkin-jobber kan leses. Eldre feltkoblinger uten profiltype eller radbetydning for blandede faner må avklares før en ny revisjon. Eksisterende jobber endres først ved bekreftelse.
2. Velg riktig profiltype og kontroller forslagene. Sammenlign nytt antall med «Lagret nå». Se hvilke jobbregler, utelatelser, utvalg, kandidatvalg og bilder som må vurderes på nytt. «Tilbake til gjennomgang uten endring» lar den tidligere revisjonen stå.
3. Velg **Bekreft ny revisjon og fortsett** bare når konsekvensene stemmer. Dette bruker den samme jobben og kildekopien. Tidligere revisjoner beholdes i historikken etter gjeldende retensjonsregler. Ingen CRM-profiler endres i dette steget.
4. Kontroller utvalg og jobbregler, start analysen på nytt og gjennomgå resultatene. Bare feltvalg med fortsatt verifiserbart grunnlag tilbys for gjenbruk. Identitet, godkjenninger og bilder må vurderes på nytt. Stopp før fullføring dersom personer, kontaktvalg, koblinger eller offentlige endringer avviker.

## Kontrakt og prøver

- Nye blandede feltvalg krever `link_rows` per fane over HTTP. Serveren tar imot `true` for koblede rader og `false` for uavhengige profiler. Forhåndsvisningen gir `row_groups` for like navn. Besvar hvert spørsmål med `true` for samme profil eller `false` for separate profiler. Klienten må avklare alle spørsmål før lagring. [Regresjonsprøvene](../../crm/test_import_row_links.py) sammenligner forhåndsvisning og faktisk serverkø for CSV, XLSX og en isolert Google-kopi.
- For lokalt uttrekk fra en kontrollert standardpakke kan du bruke `python -m scripts.import_group_sample inn.xlsx ny.xlsx A1 A2 A3 A4 A5`. Oppgi valgte aktør-ID-er og en ny fil i en privat mappe. Verktøyet følger aktørenes egne koblinger til personene og tar med kontaktrader og stedstilknytninger etter profiltype og ID. Verktøyet leser uttrekket tilbake med importparseren før det skrives. Beskytt begge filene som kildedata.
- En ny feltkobling over HTTP krever `profile_type` lik `actor`, `person` eller `mixed` per valgt fane. `contacts` inneholder kanaltype, kolonne og eier, eventuelt en eier per fysisk rad med verdi. Personkontaktens referanse bygger på fane, fysisk rad, kolonne og type. Kildeverdien og kolonnehenvisningen følger kontakten. Den eldre `phone`-formen for «Mobil / kontor» kan fortsatt leses.
- `POST jobs/{id}/source/` med fane og kolonne leser utfylte kilderader for eieravklaring. Med `expected_revision` og `mapping` beregnes en skrivefri konsekvensvisning. Begge følger tilgangskontrollen for den private jobben.
- Første feltvalg bruker `MAPPING`. En retting bruker `REMAP` og en signert referanse til forhåndsvisningen. Serveren kontrollerer jobb, bruker, kilde, revisjon, feltvalg og eventuelle mellomliggende gjennomgangs- og bildevalg på nytt. Et gammelt grunnlag avvises. Operasjonsreferansen kan brukes til å kontrollere utfallet ved tapt svar.
- En regel videreføres bare når hele det fryste målutvalget fortsatt har samme kildegrunnlag. Stedsregler krever også uendret kandidatsett. Endrede utvalg går tilbake til hele jobben med mindre det manuelle utvalget fortsatt er gyldig. Tidligere godkjenninger blir aldri godkjenninger i den nye revisjonen.
- [Django-prøvene](../../crm/test_import_field_mapping.py) dekker blant annet formaterte ytterkolonner, kanaltilhørighet, gjenåpning, tapt svar, endret revisjon, ny analyse, fullføring og faktiske kontaktverdier i isolert PostgreSQL. [Frontend-prøvene](../../frontend/src/components/importMapping.test.ts) dekker flere faner og kolonner, tvetydige navn og gamle feltvalg. [Nettleserprøven](../../frontend/tests/e2e/import-v2-live.spec.ts) dekker korrigering fra Jobbregler med bevart manuelt utvalg.
