# Editor og første importprøve – mandat 27. desember 2026

Fredrik Forssman har bestilt endringene nedenfor, uavhengig gjennomgang
av kode og sammenligninger, ordinære merger etter grønn CI og kontrollert
staging med ny førmåling. Dette er et mandat. Full eierprøve gjenstår.
[Designregelen](../../AGENTS.md) gjelder også ved bytte av datamodell.

| Del | Referanse og godkjent endring |
| --- | --- |
| 1–2 | Lås design i rot, arbeidsflyt og PR. Bevar oversikter og lesemodaler fra #202 med de navngitte unntakene nedenfor. |
| 3 | ADR-007, 009 og 013. Mål reelle eierbegrensede bildeoppslag og tre berikelsesnivåer. Bevar bildevalg og skill forslag, godkjenning og rettigheter. Ordinært nettsøk krever egen vurdering før aktivering. |
| 4 | V6 revisjon 4 med O-24 og Editor-typografi. Oppdater KI-prompt, veiledning, kontorråd, telefonland og validering. Bevar fire ark og tre kildeinnganger. |
| 5–6 | I #202 tillates oval ved merket, kanoniske kategorier, taggvelgere, tett flyt av merker, Admin på desktop og avgrenset mobilmeny med avtalevern. Bevar tilgangskontrollen. |
| 7–8 | Grunnlag for alle fire skjemaer er ordinær Editor på `265959f7`, kontrollert mot `865f3e9a`. Gjenopprett felt og seksjoner med dagens tjenester. Aktør styrer bilde, kobling og offentlig kontakt. Fjern gjentatt visningstekst i aktørmodal. Person får egne lenker, kontaktkanaler og tittel og e-post per aktør uten automatisk publisering. |
| 9 | Fast lagringslinje i begge skjemaer og konkret bekreftelse av offentlig virkning ved lagring. Bevar utkast, konfliktvern og kvittering. |
| 10 | Prøv med syntetiske data isolert. Bare én upublisert prøveaktør kan lagres på staging. Ingen nye personer eller koblinger der. Bevar alle eksisterende data og PUBLIC. Produksjon er utenfor. |

## Førmåling 28. desember

GitHub `e35b5444` har kun dokumentasjonsendringer etter #202.
Staging kjører `38cf8ed6`, `index-yXFQpKBi.js`, skjema 0068 og delt
modus. Det er 307 profiler, 201 koblinger og 53 jobber. Arbeideren er
frisk. Aktive innstillinger for berikelse, Google og bildesøk beviser
ingen treff eller lagring. [Tidligere kontroll](EDITOR_RESTORE_2026-12-26.md).

To v6-filer med samme revisjonstekst har ulik logikk for filtrerte
kandidater. Bruk varianten med alle fire regelgrupper og verifisert
kontrollsum i [UX-spesifikasjonen](../features/IMPORT_2_0_UX_SPEC_V6.md).
Reelle bilder, oppslag og kontaktdata holdes utenfor Git.

## Navigasjon og merke i kandidatbygget

Bestillingen §5–6 tillater en skrå, dekorativ oval i #C8FA00 bak
Editor CRM. Sammenlign med #202. Tekst, grønnfarge, plassering,
lenke og bevisst nullstilling er beholdt. Admin på `/forvaltning`
samler egen avtale og tilgangsstyring der dette er aktivert, samt
søk i eget arkiv for brukere med skrivetilgang. Gjenoppretting
returnerer til Aktører i samme kontor uten automatisk publisering.

Ved 900 CSS-piksler og smalere vises bare Aktører, Personer og
utilgjengelig Kart i menyen. Konto, kontor og utlogging er separate.
Direktelenker til skrivebordsfunksjonene gir en kort henvisning.
Allerede åpne utkast bevares ved breddebytte. Avtaleaksept skjer
på skrivebordet. Serverens tilgangs- og avtalevilkår gjelder fortsatt.

Django vises kun i ordinær modus med serverens administratortilgang.
Delt staging har sperren `managed_admin_unavailable` også på innlogging.
Hvis det blir behov for Django, må det først besluttes en egen, avgrenset
driftsinngang med eksplisitt rolle, revisjonsspor og et definert utvalg
leseoperasjoner. Ingen gjenåpning av eldre skrivemuligheter.

Lokale kandidatbilder med syntetiske data dekker 1920, 1366, 901,
900, 390 og 320. Ingen visuell eiergodkjenning er registrert.

## Kategorier og merker i kandidatbygget

Bestillingen §5 erstatter de nøytrale ledetekstene i #202 med «Velg
hovedkategori» og «Velg underkategori». «Ingen hovedkategori» finner
profiler uten kategori. Skifte av hovedkategori fjerner underfilteret.
Aktører og Personer bruker den godkjente listen fra Editor. En
kontrakttest sammenligner hele rekkefølgen og foreldrene mot KN_IMPORT/1
som også brukes til jobbregler og gjennomgang. Historiske koblinger
får ikke utvide velgerne. Staging før tiltak har 6 hovedkategorier og
61 underkategorier, hvorav 14 hører til listen. Ingen av de 307 profilene
hadde en underkategori utenfor listen eller med feil forelder.
Den eksisterende nøkkelen for Konsertarrangører avviker i translitterering.
Velgeren kontrollerer navn og forelder og beholder databasens ID.

Vanlige og interne merker i delte aktørkort deler tilgjengelig linje
med 4 px mellomrom. Første av hver type og separate tellere prioriteres
ved plassmangel. Lengder måles i nettleseren etter fontlasting og ved
endring av størrelse. Kort og bilde beholder 148 og 90 × 90 px.
Avtalt hvit tekst på lyseblå bakgrunn har fortsatt lav kontrast.
Interne merker beholder svart tekst. Lokale før- og etterbilder er
kandidater. Eierprøve og kontroll av aktiv staging gjenstår.
