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
