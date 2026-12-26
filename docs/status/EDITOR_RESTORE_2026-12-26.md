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

## Drift og eierkontroll

Følg [datamodell og reverseringsgrense](../architecture/DATA_MODEL.md)
og prosjektets driftsprosedyre. Verifiser ny førmåling, full sikkerhetskopi
og isolert gjenoppretting, migrasjon, tre tjenester, kø, klokker, mediefiler,
alle redaksjonelle rader og uendret PUBLIC. Kontroller innlogget i Nord
uten lagring. Produksjon, prøveimport og opprydding av data er utenfor
rettingen. Visuell godkjenning ligger hos eier.
