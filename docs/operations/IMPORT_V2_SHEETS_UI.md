# Google Sheets i Editor

## Slik bruker du en kopi

1. Velg musikkontor og ansvarlig reviewer i «Ny importjobb». Velg Google Sheets og «Koble til Google Sheets». Tillat at nettleseren åpner Googles kontovalg.
2. Kontroller e-postadressen, lim inn lenken fra Google Sheets og velg «Hent faner». Jobbnavnet foreslås fra tittelen hvis du ikke har skrevet et navn selv.
3. Kryss av for fanene som skal med. Skjulte faner merkes særskilt. Ingen er forhåndsvalgt. Velg «Hent kopi av valgte faner» og kontroller antall datarader per fane. Første rad må ha unike kolonnenavn. Tomme rader teller ikke som datarader.
4. Velg «Lagre og kontroller pakken» for fire faner med standardmalens titler og overskrifter. Andre utvalg gir «Lagre og gå til mapping». Kilde og jobb opprettes i samme forespørsel. Åpne jobben på nytt for å arbeide videre med den lagrede versjonen.

Kopien synkroniseres aldri i bakgrunnen. «Hent ny kopi» erstatter forhåndsvisningen ved vellykket lesing. Hvis tilgangen utløper under ny lesing, kan du fortsette med den siste kopien eller koble til igjen. Endring av konto, regneark eller faneutvalg fjerner den ulagrede forhåndsvisningen. «Koble fra» fjerner tilkoblingen lokalt. Du kan også tilbakekalle samtykket hos Google.

## Tilgang og feilsøking

Editor krever en konfigurert offentlig klient-ID, godkjent nettadresse og aktivert Sheets API for Google-prosjektet. Uten klient-ID vises et råd om XLSX. Ved blokkert innloggingsvindu tillater du sprettoppvinduer for Editor. Hvis regnearket ikke åpnes, kontroller kontoen, lenken og delingen. Ved usikker lagring bruker du «Kontroller lagret status» før neste forsøk.

[Googles innloggingsvindu](https://developers.google.com/identity/oauth2/web/guides/use-token-model) bruker [klientinnstillingene](https://developers.google.com/identity/oauth2/web/reference/js-reference) med `openid`, `email` og `spreadsheets.readonly`. Google gir lesetilgang til regneark kontoen har tilgang til. Editor slår bare opp det innlimte regnearket. Ingen Drive-liste eller oppdateringstoken brukes. Nettleseren leser [kontoens e-postadresse](https://developers.google.com/identity/openid-connect/openid-connect), [regnearkets tittel og fanedata](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/get) og [formaterte verdier](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/batchGet) fra valgte faner. Tilgangstokenet holdes i minnet.

CRM mottar vanlige jobbinnstillinger og en versjonert fil med fanenavn og viste celleverdier. Google-konto, innloggingsopplysninger, lenke og regneark-ID sendes ikke som metadata. Opplysningene du velger i cellene og jobbnavnet lagres som del av jobben. Kontroller derfor utvalget før du lagrer.

## Lokal kontroll

To Chromium-prøver i `import-sheets-live.spec.ts` brukte simulerte svar fra Google, reell Django-kode for 7E og separat PostgreSQL 16 med syntetiske data. Kontrollene omfatter begge importveier, utløpt tilgang ved ny lesing, manglende automatisk innhenting, utelatte faner, redigert navn og gjenåpning. Klienttestene kontrollerer også feil lenke, delvis samtykke, skjulte faner og størrelsesgrenser. Levende Google-samtykke og staging må kontrolleres separat.

Sammenligning med prototypen og forrige lokale utgave ved [1366](../status/evidence/import-ux-2026/sheets-1366.webp), [1440](../status/evidence/import-ux-2026/sheets-1440.webp) og [1920](../status/evidence/import-ux-2026/sheets-1920.webp) piksler. Editor bruker innlimt lenke i stedet for å be om Drive-tilgang. Antall rader vises når de valgte fanene er lest.
