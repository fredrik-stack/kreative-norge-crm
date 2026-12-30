# Import 2.0 etter avbrutt eiertest 76

30. desember 2026. Bare staging hos Nord. Ingen eiergodkjenning.
[Utgangspunktet cd22a34](https://github.com/fredrik-stack/kreative-norge-crm/tree/cd22a34ae1262084de8fb3337cab530342aa290b)
med skjema 0077 samsvarte med aktiv staging.
[Førmålingen](https://github.com/fredrik-stack/kreative-norge-crm/pull/234#issuecomment-8223597612)
gjelder før redaksjonelt arbeid. Den separate
[lagringsrettingen](https://github.com/fredrik-stack/kreative-norge-crm/pull/235)
er grunnlag for øvrige kortendringer. Faktisk utrulling og etterkontroll
dokumenteres i leveranse-PR-en.

## Hva stoppet arbeidet

I isolert nettleser før retting beholdt input fokus og var redigerbart.
Etter tømming forsøkte klienten å lagre tom tekst som VALUE. Serveren
avviste med INVALID_REVIEW_COMMAND. Feltet ble liggende i lokal kø.
Utelatelse og navigasjon ventet på lagring. Brukeren fikk en adressefeil
også når annen lagringsfeil kunne være årsaken. I staging viste to siste
forsøk HTTP 400 etter en kvittert verdi. Feilkjeden er gjenskapt.
Innholdet i de avviste forespørslene og eventuelle andre lokale endringer
er ukjent. Det er ikke påvist en låst database eller et deaktivert tekstfelt.

Tømming beholder eventuell CRM-verdi. Utløp og sen kvittering skal ikke
overskrive en nyere redigering. Ugyldig tekst kan rettes eller angres.
Eksplisitt forkasting før videre navigasjon lar gruppen stå uavklart.
Ved usikkert utfall skal samme operasjon gjenleses før ny skriving.
Se [brukerveiledningen](../features/IMPORT.md) og [ADR-013](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md).

## Før videre arbeid

- Første gruppe var godkjent med begge personer, koblinger og godkjent
  bilde. Sted på en kontakt er ingen stedstilknytning for aktøren.
  Ingen egen aktørstedrad eller lagrede sosiale valg. To profilforslag
  manglet lokal bekreftelse. [Festivalens formål](https://vossajazz.no/kort-om-vossa-jazz)
  dokumenterer festivalsted Voss. Navn og festivalsted alene fastsetter
  verken forretningsadresse eller hvilket registerobjekt som skal velges.
- Andre gruppe var åpen. Siste kvitterte e-post var utfylt. Tomt felt
  i gammel fane kan derfor avvike fra ny fane. Ubekreftet bilde og
  stedsvalg må kontrolleres. Facebook lå i den uavhengig kontrollerte
  Astra-pakken før manuelle søk. Ingen lagret sosial feltbeslutning.
  Instagram manglet entydig samsvar. Ingen slutning fra utløpte treff.
- Larvik og Voss finnes i kommunekatalogen. Ingen aktive stedstreff
  på navn eller alias i stagingregisteret ved kontroll. Det forklarer
  manglende direkte bekreftelse for Larvik. Søk eller utelat. Ingen
  oppretting i prøven. Ingen automatisk stedskobling fra aktørnavn.
- Siste tre er uprøvd av eier. Avklar CRM-treff på tredje. Det fjerde
  krever eksakt bekreftet språksti for pakkeforslag. Siste fikk bare
  nettsted og organisasjonsnummer. For begge mislykkede lokale lesinger
  mangler bevart teknisk årsak. Syntetisk omdirigering til nytt språkspor
  ga konflikt, godkjent språksti fungerte, for stor side og tidsavbrudd
  ble særskilt avvist. Ingen ny innhenting for å rekonstruere funn.

## Automatikk, kilder og pause

Editor håndterer analyse, gruppering, mulige CRM-treff, tillatte
oppslag, forslag, mellomlagring og kvittert gruppegodkjenning. Godkjent
lesing av bekreftet rot kan nå gi generell rollepost og uttrykkelig
sentralbord fra de samme sidene. Ingen ekstra transport. En operatør
klargjorde testpakken, kjørte separat Astra-prøve, kontrollerte kilder
og knyttet den tidsstyrte pakken til jobben. Ingen ny research ved
gjenåpning. Redaktøren tar stilling til identitet, konflikter, synlighet,
bilderettigheter og hva som tas med. Ingen fullføring eller publisering.

To minutter er vedtatt visningstid for midlertidige nettsøktreff.
Manuelt fra svar, gruppe fra før forespørsel inkludert forhåndshenting.
Revisjon og kortbytte kan avslutte visningen tidligere. Skjult fane gir
ingen ny frist. [Braves vilkår punkt 3.2](https://api-dashboard.search.brave.com/terms-of-service)
gir ingen konkret 30-minuttersfrist. Behold dagens ramme til utvidet
visning er avklart og vedtatt. Ingen treff lagres, kopieres til modell
eller brukes som fasit. Etter utløp kan redaktøren bruke uavhengig kilde.

Bildekandidater har egen frist. KI-pakken utløper 31. desember 2026
kl. 14.00 norsk tid. Godkjente felt og kilder følger utkastet. Ingen
forlengelse, ny betalt prøve eller endring av fryst analyse. Etter frist
brukes syntetiske forslag isolert ved behov.

## Testgrunnlag og avgrensning

Lokal Chrome med PostgreSQL 16, syntetisk firearkspakke, CSV, XLSX og
kontrollert Sheets-kopi med simulert Google-transport. Ingen ekstern
skriving. Mellomlagring, tømming, Ta senere, ny åpning, godkjenning av
aktør med person og kobling og ny åpning besto. Første lokale måling over
30 bytter ga median 350 ms og p95 384 ms til redigerbart kort, 203 og
216 ms til gruppekvittering. Dette er maskinventing på lokal instans.

Én bildeprøve per visning. Fra rettighetsbekreftelse til bildekvittering
76 ms på laptop og 74 ms på mobil. Gruppekvittering etter 189 og 184 ms,
neste redigerbare kort etter 336 og 316 ms. Forberedelse av utsnitt før
bekreftelse tok 212 og 144 ms. Prøven bruker eget testbilde.
Aktiv redaktørtid og manuell forberedelsestid er ikke målt pålitelig.
Avbruddet gir ikke grunnlag for påstand om 30 prosent tidsgevinst.
