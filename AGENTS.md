# Fredrik Development System

Disse reglene gjelder for alt utviklingsarbeid i Kreative Norge CRM:

1. Ingen større implementering uten godkjent ADR.
2. Ingen funksjon er ferdig før dokumentasjonen er oppdatert eller kontrollert.
3. Stabil prosjektkunnskap skal ligge i `docs/`, ikke gjentas i prompts.
4. Diagnose → beslutning → implementering.
5. Ny teknisk gate eller mekanisme må løse en konkret blocker for neste brukerreise eller en nødvendig drifts-/sikkerhetsgaranti; ellers utsettes den.

Start med `docs/README.md` og `docs/status/PROJECT_STATUS_CURRENT.md`. Følg `docs/development/WORKFLOW.md`, og bruk prosjektets skills under `.agents/skills/` når oppgaven passer.

Bruk `$start-arbeidsokt` ved utviklingsøkter som viderefører prosjektarbeid, og `$avslutt-arbeidsokt` før arbeidet overleveres eller sessionen avsluttes. GitHub og dokumentasjonen er varig hukommelse; samtaler og session-oppsummeringer skal verifiseres mot repoet.

Ved kontinuitet fra en ny ChatGPT-samtale brukes `$fortsett-prosjekt` som strategisk arbeidsrutine. I Codex er `$fortsett-prosjekt` bare en skrivebeskyttet bro som kontrollerer håndoffen og leder videre til `$start-arbeidsokt`.

Ikke omtal planlagt funksjonalitet som implementert. Ved motstrid mellom dokumentasjon og verifisert kode skal avviket synliggjøres før arbeidet fortsetter.

## Bindende eierinstruks for design og brukerflyt

Godkjent design og brukerflyt i Editor CRM og PUBLIC er låst. Bare Fredrik Forssmans uttrykkelige godkjenning av en konkret endring gir mandat til å endre den. Dette omfatter også skjermstørrelser, alternative visninger, komponentbytte, typografi, farger, mål, tekst, felt, rekkefølge, navigasjon, interaksjon og tilstander ved feil, tomt innhold eller manglende tilgang. Teknisk migrasjon, nye tilgangsregler, funksjonsflagg og refaktorering gir ingen designfullmakt. Ved usikkerhet skal godkjent visning bevares og avviket forelegges Fredrik med konkret sammenligning. Arbeid videre med uavhengige deler. Grønn CI, godkjent kodegjennomgang, deploy og manglende tilbakemelding gir ingen visuell eiergodkjenning. Oppdater aldri en visuell testfasit kun for å få grønn test.
