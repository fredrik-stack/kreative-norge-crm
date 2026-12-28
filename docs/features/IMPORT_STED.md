# Sted i Import 2.0

**28. desember 2026** · Levert i [staging](../status/IMPORT_BRUKERTEST_2026-12-28.md). Kontrollert med syntetiske data i PostgreSQL 16 og nettleser. Visuell og praktisk eiergodkjenning gjenstår.

## Fra profil til sluttkontroll

| Utgangspunkt | Handling og virkning |
| --- | --- |
| Ett entydig aktivt treff | Kontroller navn, stedsnivå og fylke. «Bekreft Alta, Finnmark» lagrer stedsvalget og godkjenner riktig stedsrad. Du blir på profilen. |
| Flere treff | Sammenlign stedstype, kommune, region og land. Velg riktig sted eller søk etter et annet. |
| Ingen stedsrad | Bruk «Legg til sted» på aktøren eller personen. Du kan endre eller fjerne utkastet og fortsette uten sted. |
| Ingen passende oppføring | Søk i registeret. Med opprettingstilgang kan du bekrefte en registerkilde eller opprette et nytt felles sted. **Oppføringen er straks tilgjengelig i fellesregisteret**, også om du senere avbryter importen. |
| Stedet finnes allerede på profilen | Den eksisterende aktive grunntilknytningen, råteksten, primærvalget og synligheten beholdes. Eventuell endring av en eksisterende tilknytning gjøres i Editor. |

Stedsvalget godkjenner verken profilen eller importen. Profilen knyttes til stedet ved fullføring. Nye tilknytninger er private og får ikke primærstatus fra stedsbekreftelsen. En egen bryter i synlighet gjelder det navngitte stedet på aktøren. Personsteder publiseres ikke via dette valget. Offentlige endringer har egen sluttkontroll. Geografiske råd endrer aldri jobbens Musikkontor.

## Samme sted for flere

Velg omfang i Jobbregler og massevalg. Åpne Stedsavklaring, søk opp stedet og kontroller antall i utvalget, med sted i kilden, utelatt og dekket av annet massevalg. Bekreft først når stedet passer for dem som mangler sted. Påmeldingsvalg eller arrangørens adresse brukes ikke til å utlede bosted.

Antallet før analyse gjelder kildeprofiler. Regelen lagrer et fast utvalg. Ved treff i CRM brukes forslaget bare hvis du avklarer at det skal opprettes en ny profil. En eksisterende CRM-profil får aldri automatisk sted fra massevalget. Gå gjennom og endre eller fjern enkeltforslag på profilen. Har kilden egne stedsrader, avklares de på hver tilhørende profil.

## Teknisk kontroll

- `RULE` med felt `missing_place` og modus `REPLACE` binder valgt sted-ID og registerrevisjon til de kvalifiserte profilnøklene. `KEEP` fjerner regelen for dette utvalget. Feltendringer som gjør stedsgrunnlaget usikkert krever nytt valg.
- `PROFILE_PLACE` bruker profilens vanlige gjennomgangsendepunkt. Jobbrevisjon, profilrevisjon og operasjons-ID følger samme kontrakt som andre valg. For en kilderad kontrolleres også `place_ordinal`, `expected_place_revision`, den fryste eierreferansen og aktivt sted med riktig `place_revision`. Profil og stedsrad lagres i samme transaksjon. En ny forespørsel med samme operasjon og innhold gir lesekontroll av utfallet. En foreldet revisjon avvises.
- Uten stedsrad er begge radfeltene `null`. Brukerens valg eller bekreftede jobbregel ligger i profilens `profile_place`. Det opprettes ingen kunstig kilderad. Den fryste kilden endres ikke.
- En godkjent stedsrad bindes til identiteten på profilen. Profilgodkjenningen bindes til stedsvalg og flagg. Dette gjør at en stedsrad kan godkjennes før profilen, og at identitetsbytte krever ny avklaring. «Neste» passerer ferdige stedsrader som ble avklart på profilen. En utelatt profil etterlater ingen løs stedsrad som hindrer sluttkontrollen.
- Sluttplan og fullføring kontrollerer aktive revisjoner, duplikater, primærvalg og eksisterende CRM-tilknytninger på nytt. `approved_places` teller godkjente valg inkludert tillegg fra en profil. Det er ikke et antall nyopprettede steder i registeret.

## Verifisering

Se [Django-prøvene](../../crm/test_import_profile_places.py) for gjennomgang, massevalg, omvalg, avbrudd, en endret registeroppføring etter sluttplan og faktisk skriving. [Komponentprøvene](../../frontend/src/components/ImportProfilePlaces.test.tsx) dekker et entydig treff, flere treff, direkte søk, fjerning, bekreftelse i fellesregisteret, synlighet og omfang før massevalg.
