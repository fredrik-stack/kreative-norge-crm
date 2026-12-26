# Tilbake til godkjent Editor for Aktører og Personer

## Grunnlag og diagnose

Førmåling 26. desember 2026 med innlogget eier og Nord bekreftet
`b0fd57b3`, nettleserbygg `index-bdVjblBi.js`, skjema 0067 og delt modus.
Utgangspunktet i Git var `d1a83f6b`. Referansen er ordinær Editor på
`265959f7` med samme sentrale visningsfiler som `865f3e9a`.
Se også [UI-6](../features/UI_6_FELLES_SPEC.md), #92, #94, #167 og #177.

Etter aktivering av delt modus valgte ruteren en annen komponent og
utelot den ordinære verktøylinjen. Den delte visningen brukte et felles
rutenett for begge typer og sendte klikk på navn til redigering. Den
hadde også en smalere skrivekontrakt. De tidligere målingene i
`editor-december.spec.ts` kjørte ordinær modus. Testen for delt modus
forventet artikler for personer og «Vis kort». Ingen av dem sammenlignet
den aktive løsningen med 7C.

## Avgrensning og lokal kontroll

- De nye testene feilet først på manglende startvisning, flere aktive
  elementer på aktørkort, avviste profilfelt og manglende oppretting
  uten aktør. `managed-cards.spec.ts` kontrollerer nå geometri, tags,
  teller, farger, lesemodal, søk og personrader med delt modus aktiv.
- Kortene er 148 px høye med 90 px miniatyr. Ved 1920 px har de fem
  kolonner. Tekststørrelse og antall linjer følger 7C. Interne tags
  har egen plass. [Kontrastavvik og bruk](../operations/EDITOR_CARD_AND_REGISTRY.md).
- Det korte stedsnavnet bruker opprinnelig skrivemåte ved et uendret
  entydig treff på samme navn eller alias. Nytt valg bruker valgt navn.
  Søkegrunnlag og detaljsteder returneres separat ved lesetilgang.
  Ingen stedsverdier eller offentlige valg omskrives.
- Isolert Django og PostgreSQL 16 med fiktive kontoer og bygd Editor
  dekket oppretting, telefonland, feil telefon, forkasting, kategorier,
  underkategori, e-post, beskrivelse, nettside, fem sosiale felt,
  privat notat, intern tag, publiseringsvalg og ny innlasting.
  Samtidig endring ble avvist med utkastet i behold. En person ble
  opprettet uten aktør. To kontorer og leser ble kontrollert.
- Versjonene sammenlignes privat med samme oppdiktede grunnlag.
  Bilder av virkelige kontaktopplysninger skal ikke i repo eller PR.
  Historiske bevis beholdes uendret.

## Uavhengig kontroll og CI

[PR #202](https://github.com/fredrik-stack/kreative-norge-crm/pull/202)
hadde base `d1a83f6b`. Første gjennomgang på `569e1a52` fant fire
avvik. Stedsnavn kunne endres ved nytt synlighetsvalg, valideringsfeil
kunne markere feil felt, telefonland kunne gi en falsk konflikt og
forhåndsvisningen manglet offentlig valgte opplysninger. Alle fire ble
rettet. En uavhengig Codex-agent godkjente kode og visuell sammenligning
på `e59cbc960d2e616c4861806ff790851d11eba993`.

- 168 private skjermbilder med samme syntetiske data dekker åtte flater
  i tre versjoner ved 1920, 1366, 390, 1440, 1024 og 320 px samt
  1920 × 1080 ved 200 prosent zoom. Skjemaene er tatt i full høyde.
  Alle 84 målte kort i rettingen hadde samme størrelse og bildeplassering
  som 7C. Navnet brukte Avenir Next Demi Bold. Ingen vannrett siderulling.
- Lokal full Django-kjøring før de siste rettingene kjørte 1 213 tester,
  hvorav én ble hoppet over. På siste revisjon besto 33 målrettede
  PostgreSQL-tester, 138 frontend-enhetstester og 111 nettlesertester.
  40 miljøavhengige nettlesertester ble hoppet over. Oppretting og
  lagring med ekte API ble kontrollert separat på isolert grunnlag.
- [PR-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/51994164751)
  og [main-CI](https://github.com/fredrik-stack/kreative-norge-crm/actions/runs/51997130339)
  fullførte med seks grønne jobber hver. Ordinær merge ga
  `38cf8ed6a8aeeb96d7eaa5a20dc075721533fd49`. Det rene webbygget fra
  denne versjonen var byteidentisk med det visuelt kontrollerte bygget.

## Staging 26. desember 2026

Skrivepausen varte fra 20.50.22 til 20.56.29 norsk tid, 367 sekunder.
Førmålingen ble kontrollert på nytt etter stans av web, importarbeider
og API. Én full Borg-kopi før og én etter migrasjonen ble verifisert
og gjenopprettet i hvert sitt nettverksisolerte miljø. Begge kontrollerte
rader, skjema, sekvenser, mediefiler og private importfiler.

| Kontroll | Resultat |
| --- | --- |
| Git og skjema | `38cf8ed6` med [0068](../architecture/DATA_MODEL.md). Frem, tilbake og frem ble prøvd i en isolert database. Kun frem i staging. |
| Tjenester | API og importarbeider `13f859d239e2`, web `c4cd4d0e6ae5`. Nettleseren hentet `index-yXFQpKBi.js`. |
| Database | 103 tabeller, 10 342 rader før og 10 343 etter. En ny migrasjonsrad. Eksisterende data og øvrige sekvenser bevart. |
| CRM | 129 aktører, 178 personer, 201 personkoblinger, 53 historiske importjobber og sju medlemskap. Arkiv, avtaler, private opplysninger, publiseringsvalg og bilder bevart. |
| PUBLIC | Identisk gjengivelse og rekkefølge på 123 sider, 181 personkort og 213 kanalvisninger. Offentlig API, aliaser og seks bildevarianter kontrollert over HTTPS. |
| Drift | Uendret driftskonfigurasjon og bildesikkerhetslogg. Arbeider frisk, importkø ledig, alle fire timere aktive. Google og Brave fortsatt konfigurert. |

## Innlogget kontroll og avgrensning

Superadmin med Nord som aktivt kontor brukte delte profiler i Chrome.
Kontrollen dekket søk, hovedkategori og avhengig underkategori, korte
stedsnavn for Bodø og Harstad, klikk på tittel, bilde og ledig kortflate,
lesekort, Rediger og retur til aktuelle filtre. Begge lagreknappene var
inaktive i uendret skjema. I Personer ble tom visning, fem kolonner,
kontaktlenker og retur fra aktørkort kontrollert. Fokus, søk og 17 treff
ble bevart. Personkort, redigering, retur og åpning av «Ny importjobb»
ble også kontrollert. Etter nettleserprøven var alle radkontrollsummer
og sekvenser identiske med målingen etter migrasjonen.

Ingen reell profil ble lagret. Ingen prøveaktør, prøveimport, oppslag hos
eksterne leverandører eller produksjonsendring inngikk. Eiers visuelle
sluttgodkjenning og den separate importprøven med reelt bildesøk og
lagring gjenstår. Se [felt, arbeidsflyt og målt kontrast](../operations/EDITOR_CARD_AND_REGISTRY.md).
