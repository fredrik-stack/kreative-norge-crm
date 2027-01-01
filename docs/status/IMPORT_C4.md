# Import 2.0 · C4 v3 · 1. januar 2027

Første leveranse er C4A. Se ADR-013 og ADR-014. Mål fra syntetisk HTML
gjennom kildekontroll og server til redigerbart kort og kvittert valg.
Skille mellom direkte forslag, alternativer, avslag, redigering og lagring.
Bekreft retur etter utløp. Behold [C3](IMPORT_C3.md) for person, ENK,
identitet, utkast, sletting, kilder og kostnad. Ingen nye eksterne oppslag.

På 5313d74 mistet telefonen kontaktkontekst etter en fellespost.
En dokumentert helårsaktivitet ble avvist når kilden brukte en annen
ordstilling. Flere legitime kandidater forsvant før feltvalget.
Disse reproduksjonene beviser ikke årsak i tidligere utløpte prøver.

C4B gjelder deretter katalogkilder og målrettet oppfølging. Hold reelle
prøver, nye kildeavtaler og endret brukerflyt utenfor. Se PR for bevis.

## Syntetisk etterprøving av C4A

Bygg frontend, bruk isolert lokal testdatabase og kjør
`C4_BROWSER=synthetic python manage.py test crm.test_c4_journey`.
Testen lager en XLSX med navn, leser syntetiske sider og modellforslag
gjennom produksjonens kildekontroll og bruker den validerte pakken som
inngang til det sperrede utkastet. API, lagring og kort er reelle.
Ingen modelltransport. Uten flagget prøves samme grunnlag på serveren.

I kortet med to fellesadresser, navngitt katalogprofil og to mulige
underkategorier er ingen av disse fem verdiene forhåndsvalgt. Én
Facebook-profil, ett hovednummer, hovedkategori og en kildebelagt
helårsbeskrivelse vises direkte. Nettsted kommer i tillegg. Samme grunnlag
i eget utkast med tre aktive valg, én redigering og ett fravalg.
To andre utkast dekker faglig tvil og manglende frekvensbelegg.

Ikke tell valg som sikre felt. Bare godkjent verifisert aktivitet på egen
side kan gi kategorier. En navngitt medlemsoppføring kan gi en profil
uten eget nettsted. Ingen åpning for annen bruk. Behold begrenset
språktolkning, maksimalt åtte dokumenterte alternativer per felt og
ingen automatisk løsning ved motstrid. Ingen måling av ekte dekning nå.

Etter første gjennomgang stanses også kontaktkontekst ved ansattmarkør
inne i en linje. Motstrid om drift eller sesong og lenker merket som
gjestens eller forbundets er egne negative prøver. Alle fire nettleserløp
venter på slettingen av prøvegrunnlaget og bekreftet lukket tilbud ved
fremskutt testtid før ny fane kontrollerer alle åtte verdiene.

## C4B · medlemskilder og oppfølging

Syntetiske nabokort på samme tillatte liste viste at en felles
hovedseksjon mistet den riktige oppføringen. Likt profilnavn kunne også
trekke inn lenker fra feil eier. Avgrens medlemskort med egen overskrift
og hold gjentatte oppføringer, fot, forbund og uvedkommende lenker ute.
Flere individuelt dokumenterte profiler i samme entydige oppføring kan
velges med «Bruk profil». En kildehenvisning ved en sosial kanal kan peke på samme
allerede tillatte «om oss»-side på bekreftet nettsted når ingen slik sti
er funnet. Vi henter aldri selve profilen. Verken domener eller tillatte
adressemønstre er utvidet. En lenke gir ikke dekning for kategorier eller beskrivelse.

Før ny runde kreves et åpent felt, en ubrukt søkevei og kapasitet for
lokal kontroll. En endring bare i avvist modellinnhold er ikke ny kunnskap.
Uten virksomhetsspor eller aktuell katalogvei avsluttes et tomt søk.
Uavklart identitet og utilgjengelige kilder stopper som før. Maksimalt
tre runder og fire sider. Prøv både ekstra runde etter bekreftet domene
og stopp etter isolert lokal avvisning i testene for adaptiv research.

Arbeideren frigir først det ferdig undersøkte kortet når rundene for
aktøren er avsluttet. I en simulert seriell kø med to kort bruker hver
førsterunde åtte sekunder og neste fem. Første nyttige felt finnes ved
åtte sekunder, første ferdige kort ved 13 og neste ved 26. Totalen er 26.
Dette er kontrollert testtid uten nettverk, køventing eller rendering.
Ingen påstand om spart redaktørtid. Delvis levering krever egen beslutning
om sene endringer, kildekonflikter og kvittering. Se PR for etterkontroll.

Etter gjennomgang av C4B er en profil som også vises hos en nabo
eller i forbundets bunntekst sperret uavhengig av rekkefølge. Ubestridte
lenker på samme plattform er fortsatt mulige valg. Kategorihenvisning
kan lede til en ubrukt, tillatt «om oss»-side. Etter lesing gir verken
nye kategorinavn eller ny kanaletikett alene grunn til nytt søk på samme
side. En dokumentert aktivitet som fortsatt mangler en beskrivelse kan
derimot få et forslag i siste runde. Uten en kontrollerbar oppgave gir
heller ikke et nytt alias grunn til en ny runde.
