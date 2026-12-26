# Editor

## Aktiv delt visning, 26. desember 2026

`ManagedProfilesPage` bruker 7C-oppsettet med aktiv avtale og delte
tjenester fra ADR-011 og ADR-012. `ManagedCards` bruker faste aktørkort,
personrader og en lesemodal med navigasjon over samme filtrerte liste.
`ManagedActorFields` brukes ved oppretting og redigering. Bildeansvar,
sted og kontaktkoblinger har egne lagringsoperasjoner.
[Se arbeidsflyt og kontrastmålinger](../operations/EDITOR_CARD_AND_REGISTRY.md).
Historiske beskrivelser av eldre redigering nedenfor gjelder tidligere modus.

## 7C – redaksjonell gjennomgang

Gjennomgang bruker eksisterende Editor-shell og typografi. På desktop og
laptop har kø, aktiv kandidat og Matcher og kilder egen rulling. O-21 og
O-22 bruker serverens problem- og køkontrakt til avklaring og navigasjon.
Feltautosave beholdes per kandidat, med eksplisitt gjenvalg ved endret
CRM-grunnlag. Bildevalget vises når serveren har kvittert for privat lagring.
Smal skjerm beholder Editor og viser reviewets desktopgrense.
[Syntetisk nettleserbevis og status](../operations/PHASE7C_STAGING_VERIFICATION.md).

## 7B – analyse og privat bildevalg

Analysetabben viser serverberegnet fremdrift, nylige jobber og de fire gruppene
Klare, Trenger valg, Blokkert og Hoppet over. Nylige jobber viser registrert
jobbhistorikk. Åpning av en jobb henter verifisert fremdrift og resultatstatus.
Klare kandidater kan tas videre til gjennomgang når 7C er tilgjengelig. Gjeldende reviewer kan velge, bearbeide
og gjenåpne et privat bilde. Grensesnittet viser først godkjent bildevalg når
serveren har bekreftet varig lagring. Eksisterende EditorShell, UI-6 og
fontstack brukes også ved laptop-, desktop- og mobilbredder.
[UX v6 §7](../features/IMPORT_2_0_UX_SPEC_V6.md#7-analyse-og-dashboard).
[Arbeidskontrakt](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7B-A – vedvarende arbeidsgrunnlag

Den avgrensede 7B-A-flaten viser grunnlagskontroll og faktisk fremdrift bak en egen port. UI-6, typografi og O-24 gjelder som før.
[Kontrakt og verifikasjon](../operations/IMPORT_V2_ANALYSIS_WORKER.md).

## 7A – aktiverings- og retensjonsgrense, 2026-11-29

Privat lagring og reviderte utkast er merget. `IMPORT_V2_ENABLED` og de15
forutgående6A/6B/6C-gatene forblir OFF i levende staging. Ingen nysharedtilgang via
superuser/grupper/legacyfallback. [Godkjent retensjonsretning](../operations/IMPORT_V2_RETENTION.md)
er ikke implementert samlet retensjon; reell upload er HOLD. Se den gjeldende
7B-statusen ovenfor.


## Import 7A – eksisterende Editor-typografi, kodeleveranse 2026-11-29

Start/mapping/jobbregler gjenbruker UI-6-fontfamilier,14pxbrødtekst/12pxstøtte og mobil14/16px. Faktiske API-/Chromiumreiser1366×768,1440×900 og390×844 er verifisert med100/500profiler. Ingen generell redesign eller analyse/review/fullføring. [Detaljer](../operations/IMPORT_V2_START.md).

## 6C – implementert stedsreise bak egne gater – 2026-11-29

Fra aktør-/personprofil åpnes en egen stedsside i samme Editor-design. Den bruker
selvstendig serverkontrollert Place-context, eksisterende felt-/knapp-/navigasjons-
komponenter og responsive flater. Redaktøren kan søke/velge, bekrefte offentlig
kilde, opprette manuelt med geografisk kontekst, gjenbruke og lagre flere steder.
Primær, rolle, originaltekst, privat/offentlig valg og historikk er eksplisitte.

Stale og ukjent commit bevarer utkast; UUID/read-back hindrer replay. Semantisk
tilbakeførte felt blir rene. Angre fjerning gjenoppretter hele raden og håndterer
nytt primærvalg. Tregt georåd låser hele stedsutvalgsreisen; forkast/status kan
ikke bytte grunnlaget mens svaret hentes. Rådene forklarer kode/regelversjon,
og lokal bekreftelse av aktivt Musikkontor oppretter ingen assignment.

Faktiske syntetiske Chromium/API/PG16-reiser på1280/390px dekker oppretting,
gjenbruk, similarity, primær/rolle/public/private, gjenåpning, navigasjonsvern,
reelt mistet HTTP-svar etter commit og stale-utkast. Dette er teknisk testing,
ingen ny visuell eieraksept eller reell shared-aktivering. [Bevis og status](../operations/STRUCTURED_PLACES.md).

## 6B – implementert, inaktiv kontaktreise

Kontaktreisen fra PR #140–143 samler personnavn, flere e-poster/telefoner,
intern primær, aktørkoblinger, rolle/tittel og relasjonens offentlige kanalvalg.
Aktørsiden gjenbruker eksisterende canonical person eller oppretter én ny med
én eksplisitt egen assignment i samme servertransaksjon. Preview bruker samme
kontaktprojeksjon som PUBLIC, også før første lagring. Gamle kontaktkilder vises
ikke som fallback i target. Private notater/tags bruker eksisterende managedprofil.

Sticky lagring, dirty/navigasjonsvern, stale-utkast, scoped UUID-read-back og
beskyttelse mot treg statuslesing/scopebytte er implementert. Lesere får ingen
ny aktørkobling som automatisk utkast. Kontaktgaten og alle6A-gater er fortsatt
av. Dette er teknisk kodeleveranse; faktisk redaksjonell kontaktomlegging er
ikke aktivert. [Test-/stagingstatus og dataporter](../operations/CONTACT_RELATIONS.md).

## Admin i responsiv meny – 2026-11-07

[UI-6 §16](../features/UI_6_FELLES_SPEC.md#16-admin-bare-på-desktop--eierføring-2026-11-07)
skjuler .editor-admin-link ved eksisterende mobilgrense ≤900 px. Over 900 px vises
lenken fortsatt bare ved faktisk can_access_admin. CSS styrer responsive synlighet;
rollen, direkte /admin/-adgang og navigasjonsvernet er uendret. Eldre mobilbilder
med Admin er historikk. [Kontrollgrunnlag](../status/EDITOR_ADMIN_DESKTOP_ONLY_2026-11-07.md)
binder frontend-only deploy a49b9d1 til grønn main-CI og fem viewportbilder.
API/DB/adgang er uendret.


## Editor CRM-identitet og mobil lesbarhet – 2026-11-07

[UI-6 §15](../features/UI_6_FELLES_SPEC.md#15-editor-identitet-og-lesbarhet--eierbestilling-2026-11-07)
er ny eierføring etter PR #92. [Implementert kode og lokale bevis](../status/EDITOR_CLARITY_REVIEW_2026-11-07.md)
beskriver grønn mobilhero, delte SVG-ikoner, deaktivert Kart, vekt600 i samme fontfamilie,
mobilnavn17px/sted13px og hjelpetekst14px. Kort148px/kvadrat90px består.
OverviewTags måler resterende bredde/høyde med ResizeObserver og fonts-ready;
+N gjelder faktisk skjulte tags. PersonOverviewModal gjenbrukes fra kontaktkort,
med reader/canWrite-port og nullstilling ved parent-/tenantbytte. Aktørruten
ruller til toppen ved ny ID/ferdig innlasting. Første kontaktetikett er sr-only,
gruppens overskrift synlig én gang. Idle Klar skjules; faktiske writeutfall består.
Primærlenke er fjernet fra UI/preview, ikke URL-data eller avledede API-felt.
Manuell lagring/ID-/retry-/publiseringskontrakter og øvrige scopegrenser består.
[PR #94](https://github.com/fredrik-stack/kreative-norge-crm/pull/94) er ordinært merget
som fe28c5b med main-CI 6/6. Eksakt API+frontend er teknisk stagingverifisert;
[18 kontroller/18 bilder, cleanup/bevaring og backup](../status/STAGING_EDITOR_CLARITY_2026-11-07.md)
er separate faktiske stagingbevis. Ingen migrasjon eller ny aktivering.


## Samlet sluttgodkjent runtime på staging – 2026-10-25

Eier har samlet godkjent PR #92 på4cdff63. Ordinær merge d698888 og main-CI 6/6
følges av teknisk stagingverifisert API+frontend. [Datert evidens](../status/STAGING_EDITOR_COMPACT_2026-10-25.md)
binder kode/images, HTTPS-bundle, syntetisk browserreise og eksakt databevaring.
§10–13 i UI-6 er gjeldende innen denne leveransen; [§14](../features/UI_6_FELLES_SPEC.md#14-samlet-sluttgodkjenning-og-teknisk-staging--2026-10-25)
registrerer aksept/status. Eldre ventestatuser er historiske. Ingen ny arkitektur,
Import-UX, API-/tagg-/kontaktpolicy, migrasjon, gateaktivering eller neste etappe.


## Siste thumbnailretting, runde4 – 2026-10-25

[UI-6 §13](../features/UI_6_FELLES_SPEC.md#13-thumbnail-som-public-og-aktørens-mobilmodal--2026-10-25) erstatter76px-thumbnailen
med90×90px, samme mål som PUBLIC-listen. Oversiktskortets godkjente148px høyde,
responsive bredde/kolonner, gap, padding og fonter beholdes. Gridraden fyller
kortets innvendige høyde (`align-content:stretch`), og kun bilde/fallback sentreres
vertikalt med `align-self:center`. Tekst/sted beholder sin plassering. Hovedkategori
krymper ikke på smal skjerm; annen kontrollert avkorting innenfor tekstkolonnen/full modalinfo består.

Aktørmodalens Rediger er allerede grønn primary-knapp under eksisterende canWrite.
Ingen modalkode eller ny tilgang/posisjonering er innført; browsertest kontrollerer
grønn gradient, synlig/udekket knapp og faktisk redigeringsnavigasjon ved 1920/390/320.
Ved320px rulles dialogen for å vise footeren. [Nye viewportbilder](../status/EDITOR_THUMBNAIL_VISUAL_REVIEW_2026-10-25.md)
bruker syntetiske API-fixtures; de er ikke stagingaksept. Tidligere76px-bilder er
historikk. Import og PUBLIC er ikke endret i denne runden.

## Siste farge-/thumbnailretting, runde 3 – 2026-10-25

[UI-6 §12](../features/UI_6_FELLES_SPEC.md#12-låst-kortformat-og-metadatafarger--2026-10-25)
låser eiers godkjente kortformat fra runde2: 148 px høyde og eksisterende
responsive bredde/kolonner. Kun thumbnail/fallback endres fra 76×100 til 76×76.
Personoversiktens metadata beholder typeklasser category/subcategory/tag og de
samme brune/blå/grønne fargene som øvrige aktør-/personchips, på desktop og mobil.
Flat palegrønn metadata-overstyring er fjernet. I eksisterende importtabell har
faktiske verdier og forslag samme typefarge; forslag har stiplet kant og beholder
sin separate kolonne/handling/status. Valgte tags er grønne. Dette er bare
fargeretting, ingen Import-UX-endring eller implementering av godkjent v6.
PUBLIC-detaljens eldre variant får samme eksisterende grønne tagg som liste og
cutovervariant. Ingen publiserings-/taggpolicy eller dataendring.

Forrige Importbilde15 er avvist av eier, ikke godkjent Importdesign.
Import v6 rev.4/O-24 er fortsatt styrende. [Nye avgrensede bilder og bevisgrenser](../status/EDITOR_COLOR_VISUAL_REVIEW_2026-10-25.md).

## Gjeldende layoutretting, runde 2 – 2026-10-25

[UI-6 §11](../features/UI_6_FELLES_SPEC.md#11-andre-visuelle-retting-av-pr-92--2026-10-25) overstyrer eldre kort-/kolonne-
og handlingsplasseringer. Aktørkort er 148 px høye, lik bredde i samme responsive
grid, min 300 px når plass finnes; thumbnail 76×100 px, navn 13/17 px på inntil
tre linjer og sted øverst høyre. Ekstreme verdier avkortes kontrollert; full
informasjon finnes i modal. Personoversikten har fem kolonner: navn/tittel,
aktører, kontakt, sted, kategorier/tags. På mobil stables de samme gruppene.

Aktørens øvre Save er ved starten av profilhodet; nedre Save ligger etter alle
seksjoner, også bilde, koblinger og forhåndsvisning. Ytre submit peker med native
`form="organization-profile-form"` til samme hovedform; separat bilde-/koblings-
form og eksisterende native/feltvalidering beholdes. Ny aktør har samme footer
med Opprett og luft rundt knappen. Ny enkel koblingstekst er implementert som
forslag til samlet visuell godkjenning.

Slett aktør er gjenopprettet til høyre for nedre Save på lagret profil. UI og
hook krever dagens canDelete (superadmin/gruppeadmin), eksplisitt confirm og
bruker eksisterende tenantavgrensede DELETE. Felles ref-lås hindrer samtidige
profilwrites; navigasjonsvernet venter under sletting. Kun bekreftet DELETE
fjerner aktør/koblinger fra lokal cache, tømmer utkast og returnerer til oversikten;
personer beholdes. 403/409/ukjent resultat beholder profil/utkast og synlig feil,
ingen lokal sletting eller ny backendkontrakt. Serverens beskyttelse består.

Ulagrede profilfelt får `dirty`-tone (oransje med tekst); saving/error prioriteres
som før. Den lange forklaringen om offentlige kontakter på skjult person er
fjernet; eksisterende enkel skjult-status og faktiske publiseringsvilkår består.
Profiler er midtstilt innen maks 1080 px i arbeidsområdet; oversikter og Import
bruker tilgjengelig bredde. Dette viderefører eksisterende responsive ramme.
[Ny viewport-evidens](../status/EDITOR_LAYOUT_VISUAL_REVIEW_2026-10-25.md) er lokal,
ikke stagingaksept eller samlet eiergodkjenning.

## Gjeldende rettingsleveranse – 2026-10-25

[UI-6 §10](../features/UI_6_FELLES_SPEC.md#10-eierbestilt-retting-av-pr-92--2026-10-25)
overstyrer de daterte beskrivelsene av toppmeny, kortenes handlinger, resetknapper
og umiddelbare kontaktwrites nedenfor. Desktop har venstremenyen Aktører →
Personer → Import → Eksport → Admin (sistnevnte bare ved faktisk adminadgang).
Mobil bruker kompakt meny i dokumentflyten. Brukerpanelet viser faktisk navn,
plattformrolle separat fra aktiv tenantrolle og autorisert kontorvalg.
`/import` og `/export` viser hver sin eksisterende arbeidsflate;
`/import-export` er kompatibel Import-inngang. Ingen ny eksportmotor.

Aktørkort har samme mål per responsiv layout, bilde/fallback til venstre,
begrenset navn/sted/kategorisering og én tagg med faktisk +N. Status og Rediger
finnes i lesemodalen. Hele verdier beholdes der. Eksisterende taggsemantikk og
farger består. Lukket forhåndsvisning reserverer ingen egen bred profilkolonne.
Profilene har samme submit øverst og nederst, én umiddelbar innsendinglås og
ingen stående forkast-/nullstillknapp. Internt reset brukes av navigasjonsvernet.
Region står før nummer i DOM/tab-rekkefølge. Kontroll- og skriftstørrelser består;
vertikale mellomrom er redusert. `Field` binder også innpakket enkeltinput til
synlig label; sammensatte kontroller beholder egne tilgjengelige navn.

Personprofilen bruker `usePersonForm`: hver e-post/telefon vises én gang,
med lokal verdi/region/offentligvalg og ekstra rader også før oppretting.
Ingen skriver ved blur, avkrysning eller radtillegg. Person og alle kontaktrader
lagres sekvensielt med Lagre/Opprett person. Lagret vises først etter alle
bekreftelser. POST-ID-er beholdes umiddelbart, også om senere kall feiler;
retry bruker kjente ID-er. Ukjent POST-resultat låser nye opprettingsforsøk,
og må avklares ved kontroll av faktisk lagret resultat. Ingen navne-/verdimatching.
Ved delvis lagring viser meldingen hva som er bekreftet og hva som gjenstår;
forkasting endrer bare lokale utkast, ikke vellykkede writes. Bekreftede kontakt-
endringer oppdaterer også den lokale lagrede baselinen før neste kall.

Nye hovedkontakter oppstår gjennom dagens Person-feltkontrakt, ID-ene leses fra
samme write-respons. Uendrede email/phone utelates fra PATCH; teknisk is_primary
beholdes uten synlig primærvalg. Ekstra kontakter skrives med faktisk ID eller
eksplisitt POST. Eksisterende offentlige valg beholdes; nye er interne som standard.
Tom lagret verdi avvises og betyr aldri fjerning. Fjern er lokalt inntil lagring,
med dagens sletterettigheter; ny uskrevet ekstrarad fjernes bare lokalt.
Hovedkontakt fjernes ved DELETE av kjent ID før Person-feltet tømmes. Det er
flere kall, uten atomisk garanti eller automatisk opprykk av andre kontakter.

Kontaktendringer inngår i samme dirty-/beforeunload-vern. Meny, rute, tenant og
utlogging gir Bli her / Lagre og fortsett / Forlat uten å lagre. Ingen autosave.
En blokkert rute videreføres maksimalt én gang selv når lagringsbekreftelse og
routeroppdatering ankommer samtidig. Avviste muterende JSON-kall returnerer feil
til montert skjema fremfor automatisk logout; eksisterende lesebaserte auth-
kontroller og bildeflytens separate feilbehandling består.

Dette er kodeleveranse før samlet eiergodkjenning, merge og staging. Senere deploy
må ha API + frontend, ingen ny migrasjon. [Datert vurderingsgrunnlag](../status/EDITOR_REVISION_VISUAL_REVIEW_2026-10-25.md).

## Samordnet kompakt Editor – kodeleveranse 2026-10-24

[Ny eierføring og implementering i UI-6 §9](../features/UI_6_FELLES_SPEC.md#9-samordnet-editor--ny-eierføring-og-kodeleveranse-2026-10-24)
er gjeldende for de berørte oversiktene, lesemodalene og profilskjemaene.
Personoversikten krever søk/filter før rader vises og bruker fire informasjonsgrupper;
initial backendinnlasting og klientfilter består. `tenantDataError` og utsatt søk
skiller feil/pågående arbeid fra tom inngang/ingen treff. Ingen ny API-kontrakt.
Profilhandlingene er inne i riktig hovedform ved profilhodet, i normal flyt.
`ProfileSection` beholder monterte felter; `Field` navngir enkeltkontroller og
sammensatte grupper separat. Feilsammendrag åpner seksjon og fokuserer riktig felt.
Lesedialoger har Escape, fokusavgrensning og retur til tilgjengelig åpner.
Koblings-/kontakt-/bildehandlinger har sine eksisterende writes. Foregående
sticky-fokusmekanisme er erstattet av en layout uten overliggende handlingsrad;
fokus-/resize-/zoomgarantien beholdes og kontrolleres i browser.
Visuell godkjenning før merge og senere teknisk staging gjenstår. Eldre avsnitt
nedenfor beskriver foregående leveranser og historiske anbefalinger.


## UI-6 førstepakke – profilhandlinger og lokal reset

[Spesifikasjonen §8](../features/UI_6_FELLES_SPEC.md#8-første-bestilte-kodepakke--skjemabundet-handlingstatus-og-korrekt-reset)
beskriver implementert rad/status, konsistent nyprofil-baseline og valgt resetretting.
Personens kontaktutkast bevares ved profilreload, med separat banner/navigasjonsvern.
Profilreset endrer ikke globale feil eller allerede lagrede/separate områder.
Ingen tidspunkt vises uten sikker profilbinding. Ingen endret API-/writekontrakt.
[Datert teknisk stagingbevis](../status/STAGING_UI_6_PROFILE_ACTIONS_2026-10-24.md)
dekker rettet sticky-fokus/resize og 200 % zoom på `3ede68f`; eieraksept gjenstår.


## Historisk UI-6-FELLES-spesifikasjonspublisering 2026-10-24

[Detaljspesifikasjonen](../features/UI_6_FELLES_SPEC.md) beskriver gjenbruk,
anbefalte layout-/felt-/handlingsregler og fire skjermer. Lagringsmatrisen skiller
profilsubmit fra umiddelbare kontakt-/koblingswrites, bilde/preview og sekvensiell
Lagre og fortsett. Ingen samlet atomisk lagring, autosave eller undo loves før
respektive backendkontrakt finnes. Første anbefalte kodepakke er en skjemabundet
handlings-/statusrad, ikke full UI-6-ferdigstilling. Bare dokumentasjon er levert;
ingen ny visuell verifikasjon eller eiergodkjenning av nye produktvalg.


## Tverrgående UI/UX-plan 2026-10-24

[Samlet ferdigstillingsplan](../status/EDITOR_PUBLIC_UI_COMPLETION_PLAN_2026-10-24.md)
plasserer navigasjon/Musikkontor, oversikter, profilskjema og private arbeidsdata
i navngitte UI-6-leveranser; kontakt-/lagringsopplevelse i 6B og steder i 6C.
Import 7A–7E, eksport fase 8 og Editor-aktørkart har egne ferdigkriterier før
samlet Editor-v1-aksept. Eksisterende godkjenninger nedenfor er avgrensede og
daterte, ikke ny visuell verifikasjon. Overlaygrunnmur er ikke ferdig privat
notatvisning/søk/lagring; flytting, tilgang og samlet omlegging gjenstår. Ingen
nye adminflater utledes av roller eller modeller. Browser-aktiv Codex før faktisk
UI-implementering og relevant senere staging-/eiergodkjenning består.


**Status:** implementert grunnløsning; fase 2-standarder for kontaktpublisering implementert; fase 4E synlig telefonregion/servernormalisering og fase 4F synlig importjobbregion er teknisk stagingverifisert gjennom fase 4H; tre owner-smoke-funn i telefonlenker, intern aktørtelefon og effektiv PUBLIC-status er rettet og teknisk stagingreverifisert 2026-08-29; siste UI-polish etter andre owner-smoke er også teknisk stagingreverifisert og manuelt eiergodkjent 2026-08-29; `PHASE 4 = CLOSED / VERIFIED`; fase 3D.1 offisiell bildekandidatflyt teknisk aktivert og visuelt godkjent i staging; fase 3D.2 med precision/zoom er gjennomført og merget til `main` med PR #33, fullverifisert lokalt, CI-grønn, historisk live Brave-verifisert og visuelt eiergodkjent; Brave er operativt deaktivert for ordinære Editor-sluttbrukere frem til sluttbrukeravtalegaten er dokumentert oppfylt

React-editoren støtter tenantvalg, rollebasert tilgang, aktører, personer, relasjoner, kontaktkanaler, søk, taksonomifiltrering og import/eksport-side.

Editoren har håndtering av ulagrede endringer og egne URL-er for oversikter og detaljvisninger.

## Godkjent sted- og actor-only kartmål – ikke implementert

[ADR-012](../decisions/ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md)
legger senere til strukturert OrganizationPlace og PersonPlace. PersonPlace er
strukturert profil-/matchingdata uten koordinat-, Google-persondata-, markør-
eller kartscope.

En autorisert bruker kan i normalflyten søke, velge eller kontrollert opprette
source-backed/brukerbekreftet canonical Place, knytte det til canonical aktør
eller person og lagre typed relasjon uten plattform-superadmin. OrganizationPlace
kan publiseres eksplisitt med publication-capability; globale konflikter og
registerendringer eskaleres separat.

Editor får først etter egne implementeringsgater en actor-only kartarbeidsflate
synkronisert med en fullverdig resultatliste. Vanlig bruker ser bare canonical
Organizations assigned til aktiv tenant; plattform-superadmin kan bruke
tillatte filtre i samme SharingDomain. Kartprojectionen er dataminimert og
gjenbruker godkjent PUBLIC-image projection/fallback uten nye image writes.

Google er valgfri kartadapter og skal kunne være deaktivert uten at sted,
lister, søk, importreview eller tenantforslag slutter å fungere. Browser-aktiv
Codex er hard gate før wireframes/prototype blir kart- eller Import 2.0-runtime.
Google-aktivering krever også restore-sikker providerdata og egne, juridisk
godkjente Customer Application-vilkår; disse er separate fra consent,
personverninformasjon og attribusjon.

## Implementert Aktørbilde-flyt bak featureflag

Når `IMAGE_ASSET_FEATURE_ENABLED=True` for et miljø, viser Organization-editoren seksjonen `Aktørbilde`. Kildereisen presenteres i denne prioriterte rekkefølgen:

1. `Finn bilder` fra aktørens offisielle nettside og Open Graph
2. Brave Image Search
3. direkte, innlimt bilde-URL
4. manuell opplasting av JPEG, PNG eller WebP

Alternative kilder blir synlige etter at den offisielle discoveryen er forsøkt. Redaktøren velger fortsatt ett konkret bilde og må eksplisitt prosessere og godkjenne det; discovery, søk, kandidat-preview, opplasting og processing kan ikke opprette eller erstatte en aktiv selection alene.

### Deterministisk og synlig Brave-søk

Det foreslåtte søket starter alltid med lagret aktørnavn. Nøyaktig én lagret kommune legges automatisk til; ingen eller flere kommuner gir ikke automatisk stedstillegg, og ved flere kommuner må redaktøren velge én eksplisitt. Kategori og aktivt tilknyttet person kan legges til med egne valg. Tags brukes aldri. Det brukes ingen AI til å bygge, utvide eller rangere søket.

Den eksakte søketeksten og hvilke CRM-kilder den bygger på vises før søk og kan redigeres manuelt. UI-et viser også hvilke tilgjengelige kilder som ikke er brukt. Kommune-, kategori- og personchips gjelder bare så lenge det deterministiske forslaget er urørt; ved første manuelle tekstendring nullstilles alle chips og ID-er. Backend avviser `query_edited=true` kombinert med et nonempty refinement og signerer da provenance kun som `manual_edit`, slik at ingen skjulte refinement-signaler påvirker lokal rangering. Backend sender den eksakte teksten til Brave med de eiergodkjente parameterne `country=NO`, `search_lang=nb`, `safesearch=strict`, `spellcheck=false` og `count=30`, og rangerer resultatene deterministisk med offisielt domene som sterkeste lokale signal. `nb` er godkjent fordi Braves offisielle `search_lang`-enum ikke støtter `no`.

Full providerrespons lagres aldri. Bare eksakt query og normaliserte nødvendige kandidatfelt bæres i kortlivede, bruker-/tenant-/aktørbundne signerte referanser; appen oppretter ingen kandidatmodell eller søkehistorikk. Dette følger begrensningen for lagring/caching i Braves standardvilkår, og valgt bilde må fortsatt rettighetsgodkjennes av redaktøren. Den lokale signed-refen varer omtrent 30 minutter, mens Brave opplyser at providerens standard query-logger kan beholdes i opptil 90 dager; Zero Data Retention krever Enterprise/egen avtale.

Nær søkefeltet opplyser Editor at søket utføres via Brave, at teksten kan lagres hos provider i opptil 90 dager og at sensitiv eller intern informasjon ikke skal skrives inn. Nær resultatene står den separate rettighetspåminnelsen om å kontrollere at bildet kan brukes. Braves gjeldende Terms punkt 4(c) krever at hver End User er bundet av en skriftlig avtale med Customer med forpliktelser vesentlig tilsvarende 3(b), og Customer har ansvar for nødvendige privacy notices/samtykker. Dette er en manuell operativ avtaleplikt, ikke en egen samtykkemotor i Editor. Staging returnerte historisk 30 ekte kandidater gjennom `search_lang=nb` uten å eksponere credentialen; credentialen er nå deaktivert, og ordinære Editor-sluttbrukere får ikke Brave før avtalegaten er dokumentert oppfylt.

### Processing, fokus og godkjenning

Redaktøren kan se servergenererte kandidatpreviews uten hotlinking, velge `Foto`/cover eller `Logo`/contain og prosessere bare det valgte bildet. Brave-gridet kan bruke providerens thumbnail for rask kandidatvisning. Når en fjernkandidat velges, henter klienten eksplisitt et privat preview med `original=true` fra den signerte originale bilde-URL-en; den samme signerte originalen brukes senere av serverprocessing. Foto forklares som en fyllende modus som kan beskjære, mens Logo viser hele motivet uten beskjæring.

Foto har fokusforvalgene Venstre/Midt/Høyre og Topp/Midt/Bunn som snarveier til samme presise X/Y-state som sliderne under den kollapsede `Finjuster utsnitt`. Zoom går fra 100 til 300 prosent; 100 prosent er maksimalt cover-utsnitt uten tom flate. Zoom betyr derfor innzooming og retur til standard cover-nivå, ikke zoom ut til tomme flater. `Tilbakestill utsnitt` setter sentrum/sentrum/100 prosent. Alle tre live-previewene bruker samme kantklampede coverberegning som serverprocessing per variant og oppdateres uten nettverkskall per slidersteg. Etter `Prosesser valgt bilde` er serverens faktiske `square`-, `landscape`- og `share`-renditions fasit før godkjenning. Logo bruker contain, viser et helt-motiv-preview og skjuler/avviser fokus og zoom. Prosjekteier har visuelt bekreftet denne Foto-/Logo- og zoomkontrakten samt samsvaret mellom live previews og serverprocessing.

Alt-tekst for en asset-selection er valgfri. Tom streng bevares som tom streng og erstattes ikke skjult med aktørnavnet; whitespace-only avvises. Eksplisitt systemfallback-selection beholder sitt separate krav om ikke-tom tekst. Offentlig kreditering er valgfri. Bare `Godkjenn og lås bilde` eller `Godkjenn og erstatt bilde` oppretter en aktiv `OrganizationImageSelection` og tilhørende event.

Et aktivt valg vises som `Aktivt bilde`, med revisjon separat, eventuell `Ingen alt-tekst` og tre interne previews. Tom tilstand heter `Ingen aktivt valgt bilde ennå.`; tekniske domenebegreper vises ikke til redaktøren. Expected-revision-konflikter og nettverks-, provider-, fetch- og processingfeil vises kontrollert på norsk. Den eksisterende `Public Preview (legacy)` er fortsatt separat; kandidatpreviewene og de interne renditions er ikke public projection eller offentlig publisert.

### Leveransestatus og gjenstående gater

Fase 3D.2-koden og den automatiserte testdekningen er merget til `main` med PR #33 som mergecommit `48f23f183dacb8331a64b86f1d7574250cbfbe02`; alle fem jobber i main-CI-run `31535260891` er grønne. Første versjon har teknisk stagingevidens for direkte URL, multipart-upload, private previews, blank alttekst og uendret PUBLIC. Precision/zoom-oppfølgingen er teknisk stagingverifisert med faktisk API-processing av presis X/Y og 150 % zoom samt tre private serverpreviews. Prosjekteiers visuelle retest er gjennomført og aksepterer vanlig/teknisk bildespråk, Foto/Logo-skillet, Logo uten cropkontroller, finjustering, zoomkontrakten, live/server-samsvar og blank alttekst. Brave live-søk, privat originalpreview, secure fetch og processing er historisk verifisert uten PUBLIC- eller public-releaseendring. Credentialen er deretter deaktivert som operativ avtalegate. Featureflaggets kode-default er fortsatt avslått. Se [datert stagingevidens](../status/STAGING_IMAGE_SOURCES_2026-08-11.md).

Historikk-/restore-UI, takedown, permanent kandidatlagring, public release/materialisering, public projection og PUBLIC-bildebruk er ikke implementert av 3D.2.

## Implementert kontaktopplevelse

Editor CRM er intern og viser kontaktinformasjon også når `PersonContact.is_public=False`.

På personens redigeringsside kan redaktøren:

- se og endre hver e-post/telefon én gang i lokale grupper
- velge `Kan vises offentlig` uten umiddelbar write
- legge til ekstra rader lokalt og fjerne eksplisitt ved lagring
- lagre profil og kontakter med samme skjemahandling, uten atomisk løfte
- beholde tekniske primærflagg uten å presentere et nytt primærvalg

Organization-, Person- og PHONE-kontaktskjemaene har et synlig
land-/regionvalg. Tenantens nullable default forhåndsvelges når den finnes,
men kan overstyres per telefon. `+`-numre trenger ikke region og tømmer valget
i Editor. Nasjonale numre uten region og ugyldige numre blokkeres av backend
med norsk feltfeil. Original skrivemåte beholdes i Editor/PUBLIC. Klikkbare
telefoner bruker et servergenerert `tel:`-mål fra canonical identitet; mangler
denne, vises råverdien uten telefonlenke. Lagring av et annet felt normaliserer
ikke en uendret legacytelefon.

Import-/eksportsiden har et eget synlig regionvalg når importjobben opprettes.
Tenantdefaulten forhåndsvelges, «ingen region» kan velges eksplisitt, og den
frosne jobbregionen vises i reviewflaten. Valget er kontekst for
normalisering, ikke del av telefonidentiteten.

På aktørsiden skilles personpublisering fra kontaktpublisering:

- `Vis person offentlig` / `publish_person` styrer om personen vises offentlig for aktøren
- `PersonContact.is_public` styrer om e-post eller telefon vises i PUBLIC
- aktøroversikten holder hovedkortene kompakte og viser ikke Organization-
  telefon; telefonen finnes fortsatt i oversiktsmodal, redigering og søk
- Organization-telefonen vises i oversiktsmodal også når
  `publish_phone=False`; statusen merkes separat som `Offentlig` eller
  `Kun intern`
- utenlandske telefoner skrevet i nasjonalt format kan vise et dempet,
  backend-avledet landkodehint etter råverdien, for eksempel
  `070 123 45 67 (+46)`; eksplisitte `+`-verdier får ikke dobbelt hint, og
  dialmålet er fortsatt canonical E.164
- knappen fra en aktør–person-kobling til personredigeringen heter `Rediger`
- hver aktør–person-kobling viser effektiv PUBLIC-status for alle fire
  kombinasjoner av `publish_person` og offentlige/ikke-offentlige
  kontaktkanaler, uten å koble eller omskrive de to flaggene

Alle nye publiseringsvalg starter avslått:

- ny persons e-postadresse er intern
- nytt telefonnummer er internt
- ny person vises ikke offentlig som kontaktperson
- kobling av en eksisterende person publiserer ikke personen

Editor-tekstene skiller mellom å vise personen som kontaktperson på aktørsiden og å gjøre den konkrete e-postadressen eller telefonen offentlig. Personen kan være offentlig uten kontaktkanaler, og en offentligmarkert kontaktkanal forblir skjult på aktører der personen er skjult. Eksisterende lagrede publiseringsvalg endres ikke av disse standardene.

## Planlagt kontaktopplevelse

`ADR-005` er godkjent som langsiktig målarkitektur. Relasjonsspesifikk offentlig kontaktpublisering er ikke implementert.

Editor skal senere presentere kontaktinformasjon som én sammenhengende funksjon:

- videreført samlet kontaktopplevelse på ny 6B-kontrakt; manuelle grupper finnes allerede i denne avgrensede Editor-leveransen
- tydelig intern primærkontakt
- offentlig kontaktvalg per aktør–person-kobling
- relasjonsspesifikke kontaktvalg slått av som standard
- atomisk lagring av person, kontakter, kobling og publisering
- preview fra samme offentlige projeksjon som HTML og API

Detaljert komponent- og dataflyt dokumenteres i neste fase.

**Regionvalg uten nummerendring (25.10):** Dagens API lagrer ikke region-only.
På lagret persontelefon spores dette som dirty og avvises med feltmelding før
noen writes eller Lagre og fortsett. Lagret effektiv region er baseline; urørt
fallbackregion blokkerer ikke navn/tittel. Nummerendring bruker valgt region
som før. Dette er eksplisitt kontraktgrense, ingen ny normaliseringspolicy.

**Delvis fjerning (25.10):** Angre gjelder bare en ennå uskrevet Fjern-markering.
Bekreftet DELETE kan ikke angres lokalt. Ved ukjent DELETE beholdes kontakt-ID-en;
retry bruker samme DELETE (404 bekrefter fravær), aldri POST. Ved forkasting før
ukjent DELETE eller hovedfeltklarering er avklart, beholdes en liten session-ref
per tenant/person. Uavklarte rader og gammel hovedfeltfallback skjules; videre
skriving for profilen krever fersk ordinær innlasting. Dette hindrer at cache
bekrefter en slettet kontakt som Lagret, også etter internt bytte tilbake.
Fjern→Angre før writes gjenoppretter opprinnelig lokalt hovedfelt, uten å reparere
et eksisterende avvik mellom hovedfelt og kontakt. Ingen ny DB-/writepolicy.
