# Google Sheets i Import 2.0

Serverdelen av 7E tar imot en versjonert kopi av valgte faner.
Den er testet med syntetisk innhold. [Staging fikk en konfigurert
nettklient 26. desember](../status/IMPORT_EDITOR_STAGING_2026-12-26.md).
API-et gjør offentlig klient-ID tilgjengelig i autorisert
importkontekst. Feltene nedenfor beskriver oppsettet. Bruk den
etablerte klienten ved verifikasjon. Det er ingen grunn til å opprette
en ny klient for hvert Musikkontor.

En gyldig klient-ID i API-et bekrefter ikke i seg selv at kontoen er
lagt til som testbruker eller at Google godtar opprinnelsen. Prøv
[innlogging og lesing](IMPORT_V2_SHEETS_UI.md) med en konto som har
tilgang til arket. Kontroller valgte faner, antall og gjenåpning.

## Oppsett for staging

1. [Opprett prosjektet](https://console.cloud.google.com/projectcreate)
   `Kreative Norge CRM - Staging`. Bruk vanlig bindestrek i samsvar med
   [navnereglene](https://cloud.google.com/resource-manager/docs/creating-managing-projects).
   Kontroller valgt prosjekt øverst i konsollen.
2. Aktiver [Google Sheets API](https://console.cloud.google.com/apis/library/sheets.googleapis.com).
3. Velg [Branding](https://console.cloud.google.com/auth/branding) og
   **Get started**. Oppgi appnavn og e-post for kontakt og støtte.
   Velg **External** for brukere fra ulike kontorer. Under
   [Audience](https://console.cloud.google.com/auth/audience) beholdes
   **Testing**. Legg bare til godkjente testkontoer under **Test users**.
4. Velg [Data Access](https://console.cloud.google.com/auth/scopes) og
   **Add or remove scopes**. Velg `openid`,
   `https://www.googleapis.com/auth/userinfo.email` og
   `https://www.googleapis.com/auth/spreadsheets.readonly`. Lagre.
   [Lesetilgangen](https://developers.google.com/workspace/sheets/api/scopes)
   gjelder regneark kontoen kan se. Appen begrenser lesingen til
   regnearket brukeren oppgir og innhold fra valgte faner.
   Ingen skrivetilgang, Drive-tilgang eller kontinuerlig synkronisering.
5. Opprett **Web application** under [Clients](https://console.cloud.google.com/auth/clients).
   Kall klienten `Editor staging`. Eneste **Authorized JavaScript origins**
   er `https://staging.northernsound.no`, uten skråstrek til slutt.
   La **Authorized redirect URIs** være helt tomt.
   [Googles modell for popup](https://developers.google.com/identity/oauth2/web/guides/use-token-model)
   gir tidsbegrenset tilgang direkte i nettleseren.
6. Legg kun klientens offentlige ID i den private driftskonfigurasjonen som
   `IMPORT_GOOGLE_CLIENT_ID` i API-prosessen. Ingen klienthemmelighet,
   API-nøkkel, legitimasjonsfil eller brukerens token skal inn i appens
   konfigurasjon, chat eller Git. Sjekk at kun klient-ID returneres i
   autorisert importkontekst. Feilformatert eller manglende ID skal gi
   utilgjengelig tilkobling uten å sperre lesing av en eksisterende kopi.

## Datakontrakt

Nettleseren bruker [metadata](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/get)
og [values.batchGet](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/batchGet)
med formaterte celleverdier. Velg faner eksplisitt. Bevar blanke rader
mellom oppføringer slik at fysiske radnumre kan spores. Vis antall og
advarsler før lagring. Ny innhenting skal kreve en ny brukerhandling.
Hold Google-tilgangstoken i arbeidsminnet. Ikke send token til CRM.

Samme autoriserte flerparts-POST som ved filimport bruker
`format=GOOGLE_SHEET`, en JSON-fil med `version=1` og `sheets`.
Hver fane har bare `title` og `values`, med overskrifter i første rad
og alle verdier som strenger. Ingen formler evalueres. Ingen ekstra
kontodata eller regnearklenke lagres som metadata. Grensen er 20 MiB,
20 faner, 5 000 datarader samlet, 80 kolonner og 8 000 tegn per celle.

Fire faner med nøyaktig overskriftssett fra KN_IMPORT/1 gir PACKAGE.
Andre oppsett gir CUSTOM. Feil gren avvises. Originalen lagres med
egen sjekksum og manifest i privat fillager under den samme
[retensjonen](IMPORT_V2_RETENTION.md) som øvrige kilder.

`crm.test_import_sheets` dekker blant annet gjentatt innsending,
kildeendring, manglende tilgang, tapt Google-konfigurasjon, ledende
nuller, fysiske rader og avvisning av uventede felter. Kontroller i
tillegg konto- og kontorbytte og avvist samtykke ved den virkelige prøven.
