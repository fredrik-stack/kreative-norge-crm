# Personer og foretrukket e-post i Editor

Bestilling 27.12 punkt 7–9 og godkjent presisering 28.12 i ADR-011.
Referansen for lesing er aktørmodalen i #202. Bare teksten «Vises på
aktørsiden» under kontaktpersonen fjernes. «Kun intern», ikonene og
offentlig status per kanal beholdes. Foretrukket e-post sorteres først
for det aktive kontoret. Uten valg kommer primæradressen først.
E-post kommer alltid før telefon.

## Skriving og tilgang

I den autoriserte kontakttjenesten betyr PERSON at bare tittel og
foretrukne e-poster kan endres på en eksisterende kobling. En
tittelendring følger gjeldende kontroll av virkning på publiserte aktører.
Et rent e-postvalg endrer ingen kontaktkanaler, primærvalg, roller,
koblingsstatus eller publiseringsvalg. Begge profiler må være tilordnet
aktivt kontor. E-postvalget er avgrenset til egne e-postkanaler og
kontrolleres også mot databasen. Offentlig styring er fortsatt separat.
Endringer av telefon- og e-postverdier har egne konsekvenskontroller.

0070 utvider eksisterende uforanderlige kontaktkvitteringer med en
valgfri liste av kontakt-ID-er per koblings-ID. Siste eksplisitte valg i
kontoret gjelder. En tom liste nullstiller. Fjernede koblinger og
slettede kontakter kan ikke gi treff. Rene kontorvalg påvirker bare
kontaktrevisjonen i det aktuelle kontoret. Kvitteringen kan ikke godkjenne
en felles endring. Ingen adresser kopieres til loggen.
Ingen profil, kobling eller historisk kvittering tilbakefylles. Tidligere
personlenker leses i redigeringsskjemaet og personens kategoriendring
krever en revisjonsbundet før- og etterkontroll som for aktører.
Ingen nye felt projiseres i PUBLIC.

Migreringen er prøvd begge veier før skriving på isolert PostgreSQL.
Etter bruk beholdes skjema og historikk ved tilbakeføring av kode.
Rett eventuelle datafeil fremover gjennom tjenesten. Skjemaflyten og
visuell eiergodkjenning dokumenteres separat.

### Samlet personlagring, eierbestilling 27.–28. desember 2026 §§8–9

Kontaktkommandoen kan også ta et avgrenset `profile_patch` med egen revisjon, seks personlenker, kategorivalg, notat og tags. Kun ved oppretting kan en kontrollert stedshenvisning følge med, uten publisering. Navn har én kilde. Innsetting validerer lenkene før første rad. Ved endring låses samme delingsdomene og begge revisjoner kontrolleres. Begge kvitteringer og utsatte databasekrav ligger i samme transaksjon. Feil på sted eller profil ruller også tilbake kontakt og koblinger. En ren profilendring følger fortsatt profilskriveren. Ingen ny databaseversjon eller endring av PUBLIC.

`expected_public` binder bekreftelsen til berørte publiserte aktørers ID og navn i stigende ID-rekkefølge. Serveren beregner utvalget på nytt med gjeldende rettigheter. Feil grunnlag krever ny innlesing. Operasjons-ID brukes til å lese kvittering etter tapt svar. Prøvd isolert i `crm.test_contact_writes` med PostgreSQL, inkludert avvist gjentakelse, samme person hos to aktører og oppretting uten kobling.

Ved offentlig effekt krever den nye kombinerte kommandoen listen over ventede publiserte aktører. Uendret profildel får ingen egen kvittering etter revisjonskontrollen. Kontaktkvitteringen beviser hele transaksjonen. En helt uendret forespørsel avvises fortsatt.

### Samlet lagring i Rediger aktør, §§7 og 9

Den eksisterende profilkommandoen tar en valgfri liste `actor_contacts`
med eksplisitt SET eller DELETE for akkurat den aktive aktøren. Den
kontrollerer både aktørens profilrevisjon og hver berørt persons
kontaktrevisjon, også ved endring av bare koblinger. Ingen personfelt
eller interne e-postvalg kan sendes inn fra dette skjemaet. Den
autoriserte kontaktskriveren kontrollerer synlighet og alle kanalvalg.
Samme databasetransaksjon inneholder profil og koblinger. Ved feil
rulles alt tilbake. Første kontaktkvittering har skjemaets operasjons-ID
og kan brukes ved tapt svar. Andre koblinger har egne revisjonsspor.
Ingen ny tabell, ingen endring av offentlig projeksjon.

I aktiv kontaktmodus krever skifte av publiseringsstatus fra Editor
også `publication_revision`. Dette er revisjonen av de valgte offentlige
kontaktpersonene i HTML-rekkefølge. Bare publiseringsansvarlig med
tilgang til hele utvalget kan se grunnlaget. Endret eller ufullstendig
grunnlag stanser lagring. En gyldig uendret profildel gir ingen separat
profilkvittering når en kobling faktisk endres. Aktiv/inaktiv for en
offentlig valgt person krever egen publiseringsrett.
