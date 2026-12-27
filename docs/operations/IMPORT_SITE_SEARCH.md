# Finne mulige nettsteder i Import

Eierbeslutning 28. desember 2026 i ADR-013 og bestillingens punkt 3C.
Utgangspunktet er gjennomgangen i v6 revisjon 4, med Editor-typografi fra
staging. Det nye valget ligger i eksisterende Nettside. Ingen ny side eller
nytt trinn. Endringen er kandidat til eierkontroll.

Kun eieren som både startet analysen og gjennomgår den, kan bekrefte et
offentlig virksomhetsnavn og trykke «Finn mulig nettside». Kontroller at
navnet er offentlig og gjelder virksomheten. Avstå ved personnavn eller
interne opplysninger. Serveren henter navnet fra aktøren i kilden og
krever identisk bekreftelse. Jobbnavn, stedsopplysninger og andre felt
brukes ikke i spørringen. Valget er utilgjengelig ved ingen berikelse,
personer, kildekonflikt eller kjent bekreftet nettsted.

[Brave Web Search](https://api-dashboard.search.brave.com/api-reference/web/search/get)
gir inntil fem treff. Editor viser kun domener og om navnet står i
sidetittelen. De forsvinner ved lukking eller etter to minutter. Nettstedet
må kontrolleres separat og fylles inn manuelt. Ingen automatisk
nettlesing, kildegodkjenning, profilskriving eller publisering.

## Drift

Standard er av. Aktivering krever IMPORT_V2_SITE_SEARCH_ENABLED i API,
staging som PUBLIC_SITE_ORIGIN, gjeldende berikelsesflagg, aktive
tilgangskontroller og samme eier og nøkkel som bildesøk. Slå av med
flagget og behold skjema og kvote. Kontroller gjeldende bruk i
crm_importsitesearch før drift og ved gjenoppretting. Ved usikker
kvotestatus må flagget forbli av. Prøven gir høyst 20 plasser totalt.

0069 oppretter én tom tabell. Ingen tilbakefylling. En kort transaksjon
reserverer før utsending og deler kapasitet med arbeider og manuelle
bildekall. Avbrudd tar en plass. Behold tidspunkt, status, plassnummer
og kontrollsummer for å hindre gjenbruk innen analysen. Ingen treff,
klartekst eller fremmednøkkel til importjobb. Ved tilbakeføring av
applikasjonen beholdes tabellen. Reversering av migrering er bare
utprøvd med tom tabell i isolert testmiljø.

Samme navn og samme organisasjonsnummer deler kvote per analyse.
Ved CRM-treff må det være nøyaktig ett uendret, offentlig treff med samme
navn og uten nettside. Andre navn på samme profil gir ingen ekstra oppslag.
Endringer i identitet eller nettsted, utelatelse og ferdig godkjenning
stopper søket. Bekreftelsen gjelder vist revisjon av kandidaten.
Påviselig sammenfall med personnavn, kontaktfelt, interne verdier og
jobbnavn kontrolleres før reservasjon. Det er fortsatt eieren som må
bekrefte at virksomhetsnavnet er offentlig.

## Berikelse og offisielle sider

Bestillingens 3B og 3C gjelder analyse og eksisterende kildekolonne i
gjennomgangen. I tråd med v6 revisjon 4 ligger forslag ved siden av
kandidaten og må velges. Nettsted, beskrivelse, entydige profillenker og
tydelig bransjestøtte er forslag. Lenker til Spotify og SoundCloud vises
til kontroll fordi det ikke finnes eget musikkfelt. Delingsknapper og
konkurrerende adresser for samme plattform skal ikke velges automatisk.
Ingen ny plattform eller publiseringsregel er innført. En valgt endring av
offentlig aktør vises i eksisterende sluttkontroll. Sosiale lenker er
fortsatt ikke nye kolonner i KN_IMPORT/1.

Målrettet kontroll avsluttes ikke lenger på grunnlag av kategori,
beskrivelse og en oppgitt URL alene. Ved sikkert nettsted, organisasjonsnummer
og utfylt kjerneinformasjon avsluttes den uten nytt oppslag. Manglende
identitetsgrunnlag gir fremdeles ingen automatisk henting. Registrerte
telefoner og personlige e-poster samles ikke inn fra fritekst.
Inntil to registersøk og to eller fire offisielle sider gjelder fortsatt.
Offisiell HTML leses med den samme øvre grensen på 1 000 000 byte som
ved bildesøk og en frist på fem sekunder. Det er tillatt med én HTTPS-
omdirigering på samme sted mellom vertsnavn med og uten www, eventuelt
med avsluttende skråstrek. Adressekontrollen kjøres på nytt.

Bildesteget avventer registertrinnene. Ved identisk normalisert navn,
organisasjonsnummer og ingen kildekonflikt kan det bruke nettstedet fra
registersvaret i samme analyse. Referansen kontrolleres ved behandling
av bildet. Uten profilberikelse kan bildeflyten fremdeles gå direkte
til sitt eget søk. Det gjør aldri en innlimt adresse til en bekreftet kilde.
