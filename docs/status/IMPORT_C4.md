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
