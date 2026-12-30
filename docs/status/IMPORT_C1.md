# Del C1 etter andre gjennomgang av jobb 76

30. desember 2026. Denne rapporten erstatter anbefalingen om å fortsette
fra gruppe to i [den første etterkontrollen](IMPORT_ETTER_76.md).
Versjonen i GitHub ved start var d218efe. Staging kjørte 3f98559, med
samme applikasjonskode og skjema 0077. Kode, utrulling, teknisk kontroll,
reell kildeprøve og eieraksept har hver sin status i leveranse-PR-en.

## Skrivebeskyttet kontroll og avgrensning

Fem grupper er nå godkjent i utkastet, med 67 revisjoner og fire
godkjente bilder. Larvik er utelatt, og Bølgens e-post er satt til å
beholde eksisterende verdi. Alle lagrede valg skal stå. Ingen ny analyse,
endring, gjenoppliving eller fullføring av 69, 73, 75 eller 76.
Kontroller revisjonsavtrykk, bilder, skjema og offentlig visning før og
etter utrulling. Ingen produksjon eller fordeling mellom kontorer.

## Funn, rettelser og kontrollgrunnlag

* Larvik og Voss fantes i kommunekatalogen, men manglet blant 29 aktive
  stedsoppføringer. Oppslaget brukte bare aktive steder. I sperret prøve
  kan et kildebelagt sted nå bindes til utkastet med nøkkel, versjon og
  kildeavtrykk. Kildetype og land må stemme for gruppeforslag. Oslo kan
  bety både kommune og fylke. Utypet tekst må avklares. Valget oppretter
  ingen stedspost. Testene i `test_import_catalog_places` bruker tomt
  register, gjenåpning, endret katalog, to samtidige skrivere og avvist
  fullføring. Den ene samtidige skrivingen skal avvises som foreldet.
* Bølgen hadde en ekstra åpen adresseliste. Kontorets særvalg ligger nå i
  Kontaktopplysninger. Primær e-post, primær telefon, per-kobling-valg og
  offentlige kanaler har fortsatt uavhengig virkning. Se
  `test_import_link_review`, `test_import_contact_edit` og Workspace-testene.
* FFUK hadde valgt synlig person uten publisert aktør. Beregningen i
  review_links og completion_contacts var konsistent i alle 32 kombinasjoner
  av aktør, kobling, person, e-post og telefon. Visningen skiller nå aktør
  fra kontaktperson og forklarer sperren med lenke til aktørens bryter.
  Aktiv tilknytning og synlighet må fortsatt velges uavhengig. Kontroller
  forhåndsvisning ved kvittering og gjenåpning. Ingen endring i PUBLIC.
* På Oslo-kortet var gjenopptakelse av resterende søk plassert foran
  feltene selv om obligatoriske avklaringer var løst. Én kontroll står
  i jobblinjen ved gjenstående arbeid. Søk som allerede er godkjent for
  gjennomgang, kan gå for aktivt og høyst neste kvalifiserte kort.
  Gjenåpning og fanebytte gir ingen ny bestilling. Forbruksinformasjon
  hører hjemme i driftskontrollen. Se ImportSearchWindow og ImportBraveTrial.
* Et godkjent bilde vises først, uavhengig av utløpte alternativer.
  Nettindikasjoner kan vises i to minutter, uvalgte bilder har inntil
  30 minutter fra serverens opprinnelige frist. Midlertidig KI-grunnlag
  har høyst 24 timer. Dette er ingen frist for et kvittert valg.
  ImportPrivateImagePanel tester 5, 35, 90 og 1 440 minutter med simulert
  tid, utløp, gjenåpning, rettigheter og manuell erstatning.
* AdLib krever kontroll av eksisterende CRM-identitet før noe foreslås.
  Bruk skrivevarianter til kandidatsøk, aldri automatisk sammenslåing.
  En manglende tittel opphever ingen radkobling. Test egne filer, fire
  ark og en kontrollert Sheets-kopi med test_import_row_links og
  test_import_c1. En ren personliste skal ha null eksterne aktørsøk.
  En Sheets-kopi i testdekningen er ingen ny Google-innlogging.

## Kildebevis

Den tidligere kjeden krevde nettsted og samsvar med modellens liste.
Katalog og register kan nå gi separate bevis. Førstehåndskilder må
tilhøre en bekreftet virksomhet og gren. Et entydig virksomhetsikon,
lenke eller samsvarende Organization.sameAs kan gi direkte forslag.
En eksplisitt registerprofil krever verifisert kobling og enheten som
kilde. Et avgrenset katalogtreff krever «Bruk profil» og separat bekreftet
feltnavn i den signerte kortkonteksten. Duplikater av samme adresse øker
ikke bevisstyrken. Flere kandidater, person, partner, feil gren eller
usikker virksomhet skal gi avståelse. Modellens egen lenke er aldri bevis
alene. Kildene bindes på nytt på serveren før utkastet kvitteres.

Kontrollsidene er kjente eksempler, utelukket fra blindprøven.

* [Vossa Jazz](https://vossajazz.no/) og [Bølgen](https://www.bolgenkulturhus.no/info/om-bolgen/)
  har Facebook og Instagram. Test ikon, bunntekst, duplikater, sponsorer
  og at et fravalg ikke fjerner en annen kanal. Festivalsted sier ikke
  hvilken enhet som er juridisk ansvarlig.
* [Oslo-Filharmonien](https://ofo.no/no) gir grunnlag for norsk språksti
  fra rot. Krev navnebevis og samme bekreftede vert. Ingen generell
  godkjenning av omdirigering mellom grener.
* [Kontakt](https://www.ffuk.no/kontakt.391118.no.html) og
  [om virksomheten](https://www.ffuk.no/om-ffuk.390864.no.html) viser
  hvorfor eksakt kort stinavn og fast liste for postkasser ikke dekker
  alle. Lokal kontroll krever dokumentert fellesfunksjon for en forkortelse.
  Ingen konstruert adresse. Besøk i Oslo gir ikke automatisk primærsted.
  Beskrivelser kan ha to setninger innen 400 tegn. Redaktøren kontrollerer
  at kilden faktisk støtter hver påstand.
* [Klubboversikten](https://nordnorsk.jazzinorge.no/klubber-i-nordland/),
  [registereksemplet](https://virksomhet.brreg.no/nb/oppslag/enheter/987530375)
  og [artistsiden](https://www.oyafestivalen.no/artister/hammok) illustrerer
  henholdsvis avgrenset oppføring, sosial hjemmeside og fare for å hente
  arrangørens profil. En manglende lenke beviser ikke at et nettsted mangler.
  Bransje-, festival-, management-, label- og offentlige kataloger må
  klareres enkeltvis før bruk. Syntetiske kontroller i test_import_c1_sources
  dokumenterer parseren. De dokumenterer ingen faktisk treffprosent.

## Drift og gjenværende manuelle ledd

Standard er av. Operatøren må kontrollere identitet, rettigheter og
kilder, velge én ny Nord-jobb etter mapping og før analyse, og binde en
kortvarig, skrivebeskyttet tillatelse til aktuell revisjon, grunnlag,
ansvarlig og avtale. Ingen forhåndsskrevet svarfil. Operatøren oppgir
fortsatt godkjente nettsidegrener, eventuelle registerkoblinger og
katalogadresser. Fri oppdagelse av ukjent nettsted er ikke aktivert.
Separate verdier for IMPORT_C1_JOB_ID, IMPORT_C1_SHA256 og IMPORT_C1_MODE
styrer API og egen arbeider run_import_research_worker med eksplisitt
databaseidentitet. Fixture bruker syntetisk HTML og simulert modell uten
leverandørtilgang. Live krever eget mandat, separat prosess med
IMPORT_C1_PAID, nøkkel bare i arbeideren og eksisterende kostnadsbok.
Godkjenning av utvalget setter C1_READY. Bare en aktiv forespørsel fra
søkevinduet kan sette C1_WAIT. Arbeideren henter aldri en ubrukt plass.
Pause stanser nye bestillinger. Allerede bestilt arbeid kan avsluttes.
Arbeideren kontrollerer identitet på nytt og behandler et svar bare én
gang. En avvist gren sperrer modellforslag derfra. I den automatiske
prøven må alle siterte sider også være hentet lokalt. Dette kontrollerer
adressen, mens redaktøren fortsatt må vurdere innholdet. Ved ordinær
innhenting uten bekreftet aktørnavn kreves samsvar med virksomhetens
vertsnavn. Det kan redusere dekningen for avvikende profilnavn.
En timer må fjerne det private arbeidsområdet på tmpfs innen fristen.
Arbeideren skriver bare midlertidige kontrollerte felt der. API leser
med sjekksum. Avslåtte felt og rå leverandørsvar skal ikke inn i backup.
Ved bortfall av tilgang, feil identitet eller uavklart debet stoppes
berørt behandling. Ingen automatiske nye forsøk. Lagring av synlige valg
skjer ved CARD med fersk revisjon og idempotent kvittering. Slå av
arbeider og tilgang separat ved feil. Behold sperren i ImportModelOffer
og alle kvitteringer. Ved utrullingsfeil gjenopprettes tidligere verifisert
kode og tjenestekonfigurasjon etter driftsrutinen, uten å rulle tilbake
redaksjonelle data. Ingen migrasjon av redaksjonelle opplysninger.
[Brave-skjemaet](../operations/BRAVE_BUDGET.md) krever 0078. Behold
skjemaet ved senere tilbakeføring av kode. En reversering under selve
utrullingen krever fortsatt stengt skrivetilgang og bevis for at ingen
reservasjoner eller andre data er endret. Ved tvil skal drift stanse
og avstemme før videre handling.

## Måleprotokoll før reell prøve

[Stående beslutning](../decisions/ADR-014-IMPORT_MODEL_TRIAL.md) og
[driftsrutine](../operations/IMPORT_C1_BUDGET.md) erstatter gamle
25-dollargrenser. To separate kumulative rammer på 250 USD med eget
varsel ved 187,50 USD. Ved lesekontroll før C1-oppslag var 10,944606 USD
disponert for OpenAI inklusive historisk reserve. Brave hadde 276 felles
og fire eldre separate debeter, 1,40 USD i alt. Tilgjengelig henholdsvis
239,055394 og 248,60 USD. Sett av 8 USD til fem eiergrupper for OpenAI.
Ett Astra-kall per klarert virksomhet, åtte verktøyhandlinger, 8 192
utdata og inntil 1,521792 USD per reservasjon. Alle 60 og fem andre er
økonomisk godkjent. Full reservasjon for 65 gir 98,916480 USD. Ingen
økonomisk grunn til å redusere utvalget. Avtal tidspunkt før de fem.
Ingen overføring av Brave-treff, domener, fravær eller avledninger til
modell, fasit eller evaluering.

Mål reelle søk, åpninger og oppfølging, brukte verktøy og utdata,
avbrudd, ubrukelige sitater og øvrig bortfall i lokal kontroll. Skill
mellom manglende oppfølging og dokumentert teknisk avbrudd. Ekstra kall
inngår ikke i denne prøveplanen. Rapporter for aktører uten nettsted
hvor mange unike kanaler som kom helt frem til et redigerbart felt, med
separat antall for aktivt «Bruk profil». Isolert visning med simulerte
verdier og ekte innlogget staging er ulike bevis.

Lås ti saker hver med gode nettsteder, teknisk vanskelige sider, Facebook
eller Instagram som hovedkanal, band uten eget nettsted og risiko for
forveksling. Én fra hver gruppe per bolk. Skill ukjent, dokumentert
fravær og simulert fravær. Foreløpig privat liste er ikke låst eller
verifisert mot slettede utvalg. Før per aktør og plattform én gang fra
kjent felt via funn, lokal kontroll, synlig felt, aktivt valg, retting,
fravalg og gjenåpning. Skill feil, mangler, uavklart, korrekt avståelse,
teknisk avslag og rettighetsgrense. Ikke bruk kontekstfunn som feltnevner.
Presisjon er bekreftet riktige av alle forhåndsutfylte (mål 98 prosent).
Dekning er riktige tilgjengelige forslag av kjente gyldige profiler
(90 prosent med, 75 uten, 85 samlet). Rapporter aktive valg separat.
Stopp ved privat profil eller offentlig virkning. Mål synlig bilde,
redigerbart neste kort (median under ett sekund, p95 under to), venting,
operatørtid og aktiv redaktørtid mot tilsvarende manuell jobb. Tell
beskrivelser uten retting. Ingen påstand om 30 prosent besparelse,
kildekvalitet eller eiergodkjenning før reell måling.

## Lokal prøve fra fil til gjenåpning

Isolert Chromium ved 1440 × 960, Django-testserver og PostgreSQL 16.
Ordinær firearksfil med fem syntetiske aktører, fem personer, ti
kontaktverdier, seks koblinger og fire stedstilknytninger. Simulert HTML,
katalog og modellsvar, ingen eksterne kall. Innlogging, opplasting,
pakkekontroll, jobbregler, analyse og gjennomgang gikk gjennom Editor.
Prøvehjelperen bandt tillatelsen til den nye jobben før analyse og kjørte
arbeiderne lokalt. Ingen ferdig feltfil.

Første kjøring avdekket at et stedsvalg oppfrisket køen og frigjorde
tredje kort før redaktøren forlot det første. Etter retting beholder et
ferdig forhåndshentet kort plassen som neste nabo. Ny prøve ga to
bestillinger før første godkjenning og fem totalt etter gjenåpning.
Personens utypede Alta ble utelatt. Larvik og Voss fulgte med kortet.
Redaktøren valgte kommune for Oslo og «Bruk profil» for en aktør uten
nettsted. Fem gruppegodkjenninger, 24 lagrede revisjoner og null nye
CRM-aktører, personer eller steder. Dette måler ikke leverandørkvalitet,
bilder, reell arbeidstid eller nettverksforhold på staging.

## Etterkontroll av artistoppføringer

Grunnversjon 260d125 er verifisert på staging etter [PR 238](https://github.com/fredrik-stack/kreative-norge-crm/pull/238).
De første seks låste sakene avdekket to tekniske bortfall på
festivaloppføringer. Den ene siden hadde tittel og lenker i to tilstøtende
blokker. Den andre hadde tittel i artikkelens toppfelt, i tillegg til
skjult innhold. En side som angir at hele applikasjonen er usynlig i
mottatt HTML, må fremdeles gi avståelse. Vi kjører ingen skript hos kilden.

Den avgrensede rettingen gjelder klarerte detaljsider i artistprogram.
Kontroller sidens sti, én synlig hovedoverskrift, nærmeste avgrensede
oppføring og profilens eget kanalnavn samlet. Ukjent oppsett på slike
detaljsider skal ikke prøve en bredere katalogtolkning etter avslag.
Utelat også eksplisitte personmarkører i strukturerte HTML-attributter.
Behold «Bruk profil» og separat valg, uten forhåndsutfylling.
Se test_program_detail_requires_exact_visible_title_path_and_profile_in_one_wrapper.
Ingen endring av visning, data, budsjett, modell eller forhåndsklarering.

Den låste målingen gjelder fortsatt 260d125. En ny lokal lesing av
klarerte sider etter retting er en separat diagnose på kjente eksempler.
Ikke legg den til førstegangsresultatet eller bestill et nytt modellkall.
