# Bildevalg i importutkast

Forhåndsvisning, bearbeidet utsnitt og godkjent bilde har ulik status.
Et bearbeidet utsnitt venter på rettigheter og godkjenning. Kortbytte
og gruppegodkjenning må vente til redaktøren har fullført eller forkastet
sin lokale endring. Nettleseren kan varsle ved forsøk på å forlate siden.
«Bilde lagret» gjelder det private utkastet etter kvittering fra serveren.
Gruppegodkjenningen bindes til bilderevisjonen. Ingen publisering skjer.

To feil kunne gjenskapes med syntetiske svar i gjennomgangen.
Navigasjon ble aktiv før godkjenning etter vellykket bearbeiding.
Et eldre svar for kortoverskriften kunne dessuten skjule et kvittert
bilde fra det åpne panelet. Dette er mulige feilkilder. Historisk årsak
kan ikke utledes fra serverkvitteringen alene.

Overskriften og panelet leser nå bildestatus etter tur. Overskriften
beholder bare kvittering og visningsreferanse for riktig kontekst.
Utløp av alternativene påvirker ikke det godkjente utsnittet. Ved
lesefeil kan redaktøren hente status på nytt uten nytt bildesøk.
Ved manglende kvittering må operasjon og utsnitt kontrolleres. Dersom
en annen fane har lagret i mellomtiden, må redaktøren vurdere
utsnitt og rettigheter på nytt.

## Kontrollgrunnlag

- `ImportImageReceipt.test.tsx` bruker den faktiske gjennomgangskomponenten
  med simulerte API-svar. Dekker forsinket bearbeiding og godkjenning,
  avslag, manglende svar, to samtidige arbeidsflater, kortbytte før og
  etter gruppegodkjenning og gjenåpning med tom treffliste.
- `ImportPrivateImagePanel.test.tsx` og `ImportImagePause.test.tsx`
  kontrollerer simulert tid og at oppfrisking ikke starter et nytt søk.
- `test_confirmed_crop_survives_competing_tab_and_physical_suggestion_cleanup`
  bruker isolert PostgreSQL, en generert JPEG og simulert leverandørsvar.
  Testen lagrer et forskjøvet utsnitt med zoom, avviser gammel revisjon
  og kjører vanlig sletting i en midlertidig mappe ved simulert tid
  etter 5, 35, 90 og 1 440 minutter. Den sammenligner sjekksummen
  for selve kvadratet fra forhåndsvisningen med lagret variant hver gang.

Disse kontrollene må suppleres med innlogget nettleserprøve for å måle
reell bildebehandling og ventetid. Reelle saker holdes utenfor repoet.
