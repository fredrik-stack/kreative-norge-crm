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

### Personskjema og felles felt, §§5, 7–9

I oversiktsfiltrene beholder eier hoved- og underkategori ved siden av hverandre også ved
320 og 390 px. Nøytral tekst kan bli avkortet i lukket felt. Ingen endret
plassering. I aktiv delt profilmodus har de fire skjemaene «Tags» og
«Interne tags» med eget søk, valg, fjerning og telling under samme
sammenfoldbare seksjon. Interne forslag ved oppretting hentes fra synlige
profiler av samme type i aktivt kontor. Katalogoppretting er fortsatt en
egen autorisert handling. Et søkeord alene lagrer ingen tag.

Ny og Rediger person følger vanlig Editor ved 265959f7, kryssjekket mot
865f3e9a. Samme kontaktgrupper, seksjoner og kompakte rutenett. De seks
lenkene er personfelt uten ny offentlig visning. Kontaktvalget «Primær»
er internt. Global tittel og den gamle globale kontaktbryteren utgår.
Dagens stedsregister erstatter historisk fritekst. En egen handling for
hver eksisterende stedskobling ligger fortsatt i Steder. Sletting fra
tidligere skrivevei er ikke gjeninnført. Begge innganger til personen har
samme skjema med tittel og kontorets e-postvalg under Aktørkoblinger.
Publiserte kontaktvalg redigeres hos aktøren. Det er fortsatt mulig å
opprette personen alene. Bunnlinjen, bekreftelse på lagring ved offentlig
virkning og direkte lagring ved privat endring følger §9.

Lokal prøve med Chromium og PostgreSQL 16, aktiv delt modus, oppdiktede
data. Opprettet uten aktør, åpnet alle seks lenkene igjen, endret e-post
og lenke samlet. To aktører med forskjellig synlighet og to titler.
Escape ga fokus tilbake og ingen skriving. Dobbeltklikk ga én tittelendring.
To ulike e-postvalg ble lest tilbake etter avbrutt svar, deretter flervalg.
Øvrige roller, titler, kanaler og offentlige valg ble sammenlignet etter
ny innlasting. Sammenligningsbilder er kandidater til eiergjennomgang.

§8 fjerner også navneflisen i personens lesemodal. Ved uteblitt
kvittering kan samme uendrede personoperasjon sendes igjen eksplisitt.
Senere redigering av en allerede lagret person gir ny innlesing.
Bekreftelsens kanalrekkefølge følger HTML-visningen med telefonregion
ved nasjonale numre. Urørte eldre lenker sendes ikke på nytt.

## Aktørskjemaene og samlet lagring (§§7 og 9)

265959f7 er referanse for den kompakte feltrekkefølgen, oppsummeringene
og søket i Personkoblinger. Beholder BRREG ved Org.nr, steder via
stedstjenesten og laget for delte profiler. Ny aktør opprettes upublisert.
Bilde kan foldes sammen under arbeidet. Ny aktør bruker bildeutkast fram
til opprettelsen. På eksisterende profil har bildebytte en egen uttrykkelig
rettighets- og lagringshandling etter at skjemaet er lagret. Bare ved
tillatt overføring kan en bruker med overføringsrett åpne administrasjon inne i Bilde.

Grunnlag for neste brukeravtale (§7). Bildeansvarlig Musikkontor skal
kontrollere kilde, bruksrett, krediteringskrav og utsnitt før bruk,
følge opp innsigelser og sørge for at bildet kan fjernes eller erstattes.
Ansvar følger aktørens registrerte bildekontor til en autorisert overføring.
Dette er et innspill til senere avtale. Gjeldende avtale og aksept er urørt.

Søk viser høyst åtte personer om gangen med tastaturvalg. Eksisterende
kobling kan redigeres eller fjernes fra denne aktøren. Lagre omfatter
aktørfelter, begge tagtypene, notat og endrede personkoblinger samlet.
Modalen viser offentlig virkning ved lagring. Avbryt bevarer utkastet.
Versjonskonflikt krever ny kontroll. Den andre aktørens kontaktvalg
og personens egne kanaler skal være uendret.

Lokalt i bygget Chromium med isolert API og PostgreSQL 16 ble publisert
prøveaktør endret sammen med tittel/rolle og kanalvalg. Avbrudd,
dobbeltklikk, inaktivering, søk, ny kobling og fjerning ble kontrollert
med ny innlesing. Egen nettlesertest dekker 2 000 syntetiske personer,
ingen treff, eksisterende kobling, piltaster, konflikt og forkasting.
Fire skjemaer ble fanget i tre bygg ved seks bredder og ved 200 %.
Ingen vannrett sideoverflyt i de 84 målingene av kandidaten.

Funn fra første gjennomgang av §9. Offentlig forhåndsvisning følger
publiseringsvalget i utkastet. Bekreftelsen inkluderer organisasjonsnummer,
valgte offentlige steder og revisjonsbundne tags ved publiseringsskifte.
Nye og endrede koblinger bruker personens offentlige stedsvalg. Et endret
sted gjør tidligere grunnlag utdatert. Ved konflikt beholdes utkastet til
brukeren forkaster og får innlest ny revisjon. Ved avbrutt opprettelse
leses kvitteringen først. Bare ved bekreftet tomt resultat kan samme
kommando med uendret operasjons-ID og bildevalg sendes igjen. Fokus i
profilskjemaene flyttes inn i synlig område over den faste lagringslinjen.
