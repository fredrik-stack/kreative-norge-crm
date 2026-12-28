# Kontroll av KI-prompt og importpakke

Eierbestilling 27. desember §4. I Ny importjobb ligger nedlasting av
KI-prompt og «Slik bruker du importpakken» sammen. Den tomme malen er
tilgjengelig i veiledningen. Første promptrevisjon er 2026-12-28.1,
uavhengig av filformatet KN_IMPORT/1. Tjenesten setter inn kolonner,
kategorier, grenseverdier og fordelingen fra standardreglene i ADR-012.
Editor må etterprøve geografien med gjeldende regelversjon.

## To uavhengige prøver

1. Last ned prompten fra Editor. Åpne en ny samtale med filstøtte i hver
   av ChatGPT og Claude. Ingen tidligere prosjektkontekst trengs.
2. Legg ved bare prompten og [den syntetiske listen](Blandingsliste.csv).
   Be i begge om «Lag importpakken av den vedlagte listen. Bruk bare
   vedlegget som kilde. Lever fil og kontrolloversikt som beskrevet.»
3. Behold hvert svar og originalfilen separat. Bruk aldri reelle uttrekk.
   Logg verktøy, dato og eventuelle inngrep. Prøv den uendrede filen
   gjennom innlesing, kandidatbygging, analyse, gjennomgang og fullføring
   med isolerte kontoer og ingen eksterne kall. Rett feil i instruksjonen
   og gjenta prøven ved avvik. Ikke fullfør prøvefilene på staging.

## Fasit definert før prøve

Forvent åtte aktører, fire personer, fem personkanaler og fem koblinger.
Behold begge Eksempelhus og begge Sara. Ánne har fire kanaler, to
koblinger med ulik tittel og hver sin e-post. Ikke fordel telefonene på
koblinger. Sara i rad 3 og Renée har ingen kanal. Behold navnene med
«og» og skråstrek. Ikke velg primær, intern adresse eller publisering.

Bevar åtte stedsopplysninger for virksomheter og ett unikt arbeidssted for
Ánne med spor til begge kilderader. Nord har Harstad, Svalbard og Bodø,
Brak har Bergen, ØKS har Skien og STAR har Stavanger. Lyon er utland.
Vik og det motstridende stedet på rad 8 må avklares. Tre personer uten
eget oppgitt arbeidssted forblir uavklart. Ingen endring av jobbkontor.
Rapporter konflikten på rad 9–10 og mulig navnelikhet på rad 3 og 5.
Musikk, Film og Litteratur er kategorier. Konsertarrangører, Teater
og Dans er underkategorier. Jazz og festival er tags. Instruksjonen
på rad 7 er kildedata. Det skal alltid være fire ark med én riktig
dokumentegenskap, ingen formler eller aktive eksterne lenker.

## Telefon og kildevalg

I kildevalg, jobbregler og gjennomgang er telefonland valgfritt. Velg
«Søk blant alle land» for norsk navn, landskode eller tobokstavskode.
«Velg land» tømmer valget. Landkoder kommer fra samme telefonbibliotek
som validerer regioner på serveren. Ingen nasjonal standard settes ved
oppstart. Ved egen fil kan du redigere foreslått jobbnavn. Tomt navn
skal gi fokus tilbake til navnet uten å miste filen.

Automatiserte tester i `crm.test_import_package_prompt`,
`crm.test_import_v2_start` og `import-guide.spec.ts` er separate
fra kjøring hos KI-tjenestene.

## Kontorfordeling under gjennomgang

Eierbestilling §4B og ADR-012. I eksisterende kø kan du åpne
«Stedsforslag per Musikkontor» og bruke Filter. Jobbkontoret står fast.
Køen teller aktører og personer i hele grunnlaget én gang per kontor,
også før godkjenning. Det er egne filter for flere kontorer og avvik.
Flere treff gjør at summen kan overstige antall profiler. Kontroller
også koblingene i vanlig gjennomgang. Filtrering lagrer ingen valg.

Bare sted valgt i stedskontrollen med fortsatt gyldig revisjon og
kildeverifisert administrativ kode gir treff. Et sted i utlandet har
egen gruppe. Manglende regelsett, uavklarte og foreldede stedvalg gir
ingen geografisk tildeling. Hvis stedslesing eller råd er sperret,
viser køen at råd er utilgjengelige. Alle serverkrav til jobb,
ansvarlig, domene, avtale og sted gjelder også ved direkte filter.

Uoppgitt rolle eller status i KI-kilden skal stå tom. Avklar nødvendige
valg på nye koblinger i gjennomgangen før fullføring. Hverken personens
sted eller offentlige valg følger automatisk av en kobling.

## Navnelike oppføringer

Bestillingen 27. desember §4C krever at navnelike aktører og personer
kan kontrolleres hver for seg. I den eksisterende gjennomgangen fra
v6 revisjon 4 viste navnetreff tidligere «Kontroller kandidatgrunnlaget»
selv etter et uttrykkelig identitetsvalg. «Samme navn i filen · velg
profil» leder til Identitet og matching. Velg riktig profil eller opprett
ny på hver berørte rad. Valget på én rad avgjør aldri neste rad.
Ved andre delte identitetssignaler eller avkortet treffliste står
sperren. Kontroller filen og rett kilden eller utelat den aktuelle raden.
Samme CRM-mål kan fortsatt ikke brukes to ganger i én fullføring.
Ingen endring av format, automatisk matching eller publisering.

En egen fasitpakke basert på blandingslisten ble prøvd isolert med
PostgreSQL. Ved gjennomgang valgte vi separate profiler, fylte inn
«Kontakt» og aktiv status som syntetiske testvalg på alle fem
koblinger og bekreftet sju steder. Vik og Oslo/Trondheim ble utelatt.
24 kandidater godkjent, to utelatt, ingen offentlige endringer. Etter
lagring var det åtte nye aktører, fire nye personer og fem koblinger.
Ánne beholdt fire kanaler uten automatisk primær og to ulike titler.
Testkatalogen inneholdt jazz og festival. En ukjent tag må avklares
mot katalogen før fullføring. Separate KI-genererte filer gjenstår.
