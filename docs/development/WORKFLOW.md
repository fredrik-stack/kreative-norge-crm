# Development Workflow

**Status:** Gjeldende grunnarbeidsflyt

**Sist oppdatert:** 2026-12-28

## Fredrik Development System

Denne arbeidsflyten inngår i `FREDRIK_DEVELOPMENT_SYSTEM.md`. Repoets fem grunnregler lastes fra `AGENTS.md`, og de gjenbrukbare Codex-arbeidsflytene ligger i `.agents/skills/`.

1. Ingen større implementering uten godkjent ADR.
2. Ingen funksjon er ferdig før dokumentasjonen er oppdatert eller kontrollert.
3. Stabil prosjektkunnskap skal ligge i `docs/`, ikke gjentas i prompts.
4. Diagnose → beslutning → implementering.
5. Ny teknisk gate eller mekanisme må løse en konkret blocker for neste brukerreise eller en nødvendig drifts-/sikkerhetsgaranti; ellers utsettes den.

Se `FREDRIK_SKILL_PACK.md` for valg og verifisering av skills, `EXAMPLES.md` for praktiske CRM-eksempler og `../decisions/ADR-006-SESSION_WORKFLOW.md` for session-kontrakten.

## Design og brukerflyt i Editor CRM og PUBLIC

[Eierinstruksen i AGENTS.md](../../AGENTS.md#bindende-eierinstruks-for-design-og-brukerflyt)
gjelder ved alle endringer, også tekniske migrasjoner. Bevar godkjent
visning og atferd ved tvil. Vis Fredrik Forssman en konkret sammenligning
og arbeid videre med uavhengige deler. Hvert synlig avvik krever hans
uttrykkelige godkjenning av akkurat den endringen.

Bruk [PR-sjekklisten](../../.github/pull_request_template.md). Dokumenter
referanse, beslutning og faktisk brukeropplevelse per flate. Kontroller
relevante bredder, tilstander og tilgang i aktiv modus. La en uavhengig
gjennomgang omfatte de faktiske sammenligningene. Del bare syntetiske
eksempler og hold reelle data og bilder privat. Nye bilder er kandidater
frem til visuell eiergodkjenning. CI, review, deploy eller stillhet gir
ingen slik godkjenning. Endre aldri fasit bare for å få grønn test.

## Roller

### Prosjekteier

- beskriver behov, prioriterer og godkjenner retning
- tester løsningen som bruker i staging
- avgjør når en feature er god nok til å gå videre

### ChatGPT

- leser oppdatert GitHub-repo når prosjekteier ber om det
- hjelper med systemdesign, produktvalg, spesifikasjoner og kvalitetssikring
- skiller mellom implementert, planlagt og uavklart
- oppdaterer eller foreslår strategisk dokumentasjon og ADR-er
- bruker `$fortsett-prosjekt` som strategisk kontinuitetsrutine i nye samtaler

ChatGPT følger ikke lokale VS Code-endringer automatisk. Endringer må være pushet til GitHub før repoet kan brukes som fersk sannhetskilde her.

### Codex i VS Code

- leser kodebasen og dokumentasjonen
- implementerer, tester, committer og pusher etter instruks
- oppdaterer relevante dokumenter når funksjonalitet endres
- rapporterer hva som er endret, hvilke tester som er kjørt og hva som gjenstår
- bruker repo-skillen `$fortsett-prosjekt` bare som bro fra ChatGPT-handoff til `$start-arbeidsokt`

### GitHub

- er felles sannhetskilde og historikk
- kobler lokal utvikling, Codex, ChatGPT og senere automatisert deploy

### Lokal Docker og staging

- lokal Docker brukes for risikofylte endringer, databaseendringer, større refaktorering og arbeid som bør verifiseres før push
- staging brukes for helhetlig bruker- og integrasjonstest i servermiljø

### Levende redaksjonelle stagingdata – eierregel 2026-11-08

Prosjekteier skal kunne vedlikeholde eksisterende aktør- og personprofiler i
staging parallelt med videre v1-utvikling. Stagingdatabasen er levende
redaksjonelle arbeidsdata. Nye migreringsplaner, inventarer og shadowkontroller
skal bygge på fersk datatilstand; historiske snapshots er daterte bevis og er
ikke autoritative for senere data-apply.

Ingen reset, restore til live database, datarydding, automatisk overskriving
eller annen destruktiv handling uten uttrykkelig mandat. Isolerte restoretester
skal fortsatt brukes ved gjeldende driftsporter. Ved overgang til nye modeller
i 6A–6C bevares registrerte verdier med eksplisitt mapping og kontroll der det
trengs. En godkjent schema-/kodedelivering gir ikke i seg selv data-applyfullmakt.

Deploy eller dataoperasjoner som krever skrivefrys varsles med tydelig start og
slutt. Baseline tas etter den avtalte pausen, og normal redigering frigis så
snart nødvendige kontroller er fullført. Hold pausen avgrenset; utvikling og
datavedlikehold skal foregå parallelt uten unødvendige stopp.

## Oppstart av en planleggingsøkt med ChatGPT

Ved ny ChatGPT-samtale kan prosjekteier lime inn `$fortsett-prosjekt` og siste `CHATGPT SESSION SUMMARY`. ChatGPT skal:

1. lese `docs/README.md` og `docs/status/PROJECT_STATUS_CURRENT.md` når repo-tilgang finnes
2. lese roadmap, relevante ADR-er og relevant arkitektur-/featuredokumentasjon
3. kontrollere nyere kode eller commits ved behov
4. skille besluttet, implementert og foreslått
5. vurdere om forrige prioritering fortsatt er riktig
6. levere fast output og en konkret første Codex-prompt

Rutinen og outputkontrakten finnes i `CHATGPT_SESSION_CONTINUITY.md`.

## Avslutning av en ChatGPT-økt

ChatGPT skal fylle ut `CHATGPT_SESSION_SUMMARY_TEMPLATE.md` med øktspesifikk strategisk kontekst og status for varig lagring. Stabil teknisk informasjon skal refereres til i repoet, ikke kopieres inn i malen.

Sammendraget er en håndoff, ikke teknisk fasit. Godkjente beslutninger og faktisk status skal fortsatt lagres i ADR, roadmap, prosjektstatus eller GitHub gjennom riktig arbeidsflyt.

## Oppstart av en Codex-økt

Start Codex fra repo-roten eller en undermappe i repoet. Da oppdager Codex `AGENTS.md` og prosjektets `.agents/skills/`.

Når en `CHATGPT SESSION SUMMARY` følger med, kan `$fortsett-prosjekt` brukes som første Codex-inngang. Broskillen kontrollerer sammendraget mot repoet, merker konflikter og delegerer deretter den komplette tekniske baseline til `$start-arbeidsokt`. Uten sammendrag brukes `$start-arbeidsokt` direkte.

Bruk `$start-arbeidsokt` ved økter som viderefører utvikling, planlegging eller kvalitetssikring. Skillen skal minst lese eller kontrollere:

1. `docs/README.md`
2. `docs/status/PROJECT_STATUS_CURRENT.md`
3. `docs/status/ROADMAP.md`
4. relevante ADR-er
5. relevant fil i `docs/architecture/` og `docs/features/`
6. Git-status, branch, upstream og siste commit

Oppstartsrapporten bruker fast rekkefølge:

1. `DAGENS FOKUS`
2. `VERIFISERT UTGANGSPUNKT`
3. `GIT-SNAPSHOT` med `Dirty/Clean`, `Branch`, `Ahead/Behind`, `Open PR` og `Last commit`
4. `NÅSITUASJON`
5. `ÅPNE BESLUTNINGER OG RISIKO`
6. `PROJECT HEALTH`
7. `ANBEFALT NESTE OPPGAVE`
8. `ANBEFALT SKILL`
9. `ARBEIDSPLAN`

Oppstarten er skrivebeskyttet. Hvis samme prompt uttrykkelig bestiller videre arbeid med en navngitt skill, kan den skillen overta etter at oppstartsrapporten er levert.

For små, isolerte forklaringer uten prosjektendring er full session-flyt valgfri. Bruk ellers `$skill-navn` når arbeidsfasen skal være entydig. Eksplisitt valg er tryggest ved diagnose-, beslutnings- og release-gater.

## Brukerreise-gate for nye tekniske tiltak

Før en ny teknisk gate, mekanisme eller hardeningoppgave prioriteres, skal teamet kunne svare konkret på minst ett av disse spørsmålene:

1. Hvilken konkret neste brukerreise blokkeres?
2. Hvilken konkret nødvendig drifts-, sikkerhets-, personvern- eller dataintegritetsgaranti mangler?

Hvis ingen av delene kan beskrives konkret, parkeres oppgaven. At et tiltak teoretisk «kan være nyttig senere» er ikke nok; et reproduserbart problem eller en identifisert nødvendig garanti er nok. Sikkerhets-, personvern-, integritets- og driftsarbeid trenger derfor ikke en synlig frontendbrukerreise når risikoen eller garantien er konkret.

Eksisterende dokumenterte senere gater kan utsettes til de faktisk blokkerer neste steg. Prioriteringsregelen endrer ikke kravene om ADR, relevante tester, oppdatert dokumentasjon eller nødvendige sikkerhetskontroller.

## Normal leveransesyklus

**Datert presisering 2026-10-23:** Ett uttrykkelig mandat kan omfatte hele
leveransen. Mandatet angir scope, akseptansekriterier, tillatte handlinger og
sluttpunkt, inklusive om merge og staging er bestilt. Skills gir ingen fullmakt
i seg selv. Innen et slikt mandat fortsetter gjennomføreren uten nye
bekreftelser ved skilloverganger eller trygge rettinger innen scope.

1. Avklar mandatet; diagnostiser ukjente feil før retting. Større retning krever godkjent ADR.
2. Verifiser utgangspunktet med skrivebeskyttet oppstart. Lagre større oppgavers mandat i relevant dokument under `docs/`.
3. Implementer minste robuste løsning, kjør nødvendige tester og oppdater eller kontroller dokumentasjonen.
4. Commit, push og opprett draft PR. PR-en samler eller lenker mandat, endringer, validering, review, CI, faktisk leveransestatus og beslutningsbehov.
5. Bruk en faktisk separat reviewer med `$gjennomga-siste-endring`. Egenkontroll er ikke uavhengig review. Revieweren leser dokumentert base og head og endrer ikke kode, branch, database eller PR.
6. Gjennomføreren lagrer reviewresultatet med base-/headreferanser i PR-en eller et lenket dokument, retter funn innen mandatet, retester og innhenter relevant nytt review. Endringer etter review krever relevant ny validering; dokumenter hva siste review dekker.
7. Når review er uten blokkerende funn og nødvendige PR-kontroller er grønne på gjeldende head, gjør PR-en klar og utfør kontrollert ordinær merge dersom bestilt. GitHubs påkrevde godkjenninger og branchregler består; ingen adminomgåelse.
8. Kontroller nødvendig main-CI på faktisk mergecommit før bestilt stagingarbeid.
9. Deploy og verifiser staging bare når mandatet bestiller det og relevante driftsporter er oppfylt. Dokumentasjonsendringer alene utløser ikke deploy.
10. Publiser nødvendig sanitert evidens og status med samme PR-/review-/merge-/CI-krav. Dokumentasjonsmerge krever ingen ny deploy eller ny dokumentasjonsrunde bare for å registrere sin egen merge; GitHub er fasit.
11. Lever ett samlet SESSION WRAP-UP ved avtalt sluttpunkt eller reell blokkering. Ikke start neste produktleveranse automatisk.

Stopp ved nytt produkt-/arkitektur-/scopevalg, handling utenfor mandatet,
manglende nødvendig tilgang eller menneskelig handling, en kvalitets-/driftsport
som ikke kan oppfylles trygt, eller en viktig faglig uenighet som ikke løses.
Oppgi ferdig arbeid, konkrete bevis, nøyaktig hindring, anbefalt løsning og den
ene beslutningen eller handlingen som trengs. Test-/reviewfunn med trygg løsning
innen scope håndteres videre uten ny eiergodkjenning. Påkrevde kontroller svekkes ikke.

Oppstart, kontinuitetsbro og avslutning beholder skrivebeskyttede roller.
`$fullfor-til-staging` utfører autoriserte leveransehandlinger også for en
dokumentasjonsleveranse; fagskills brukes etter behov innen samme mandat.
ChatGPT kan hente publisert grunnlag fra GitHub. Automatisk kommunikasjon eller
varsling mellom separate ChatGPT-/Codex-sesjoner er ikke etablert.

## Når lokal testing bør prioriteres

- modell- og migrasjonsendringer
- permissions, tenant-isolasjon eller autentisering
- import/eksport og masseendring av data
- endringer i serializer- eller API-kontrakter
- større frontend-refaktorering
- bildebehandling eller filhåndtering
- feil som er vanskelige å reversere etter deploy

Små tekst-, stil- og avgrensede UI-endringer kan ofte gå raskere til staging dersom eksisterende tester er grønne og rollback er enkel.

## Avslutning av en Codex-økt

Bruk `$avslutt-arbeidsokt` før arbeidet overleveres eller sessionen avsluttes. Avslutningen skal kontrollere Git-diff, commits, upstream og tilgjengelig GitHub-status og skille mellom:

- **implementert:** finnes i diff eller commit
- **besluttet:** er uttrykkelig godkjent, med status for varig lagring
- **foreslått:** er ikke godkjent eller implementert

Tester, Docker, branch, commit, push, PR, CI, staging og merge rapporteres som `verifisert`, `ikke kjørt`, `ikke relevant` eller `ukjent`. Før-eksisterende lokale endringer skal ikke tilskrives økten.

### PROJECT HEALTH

Project health bygger på tester, CI, dokumentasjon og Git-status. Verste relevante status bestemmer samlet farge:

- 🟢 alle relevante kontroller er verifisert grønne eller ikke relevante, dokumentasjonen er korrekt, og Git-tilstanden passer avtalt stoppunkt
- 🟡 relevante kontroller er ukjente, ikke kjørt eller pågår, dokumentasjon må oppdateres, eller arbeid finnes bare lokalt/upushet
- 🔴 påkrevde tester eller CI feiler, dokumentasjonen motsier verifisert løsning, eller Git har konflikt/tilstand som gjør leveransen utrygg

Manglende bevis skal aldri vurderes som grønt. Oppsummeringen skal være kort og oppgi årsaken.

### Fast SESSION WRAP-UP

Avslutningen skal alltid bruke nøyaktig disse feltene i denne rekkefølgen:

```text
SESSION WRAP-UP
Dato:
Dagens fokus:
Faktisk utført:
Implementert:
Besluttet:
Foreslått, ikke besluttet:
Git:
  Branch:
  Last commit:
  Dirty/Clean:
  Ahead/Behind:
  Push:
  Open PR:
Verifisering:
  Tester:
  Docker:
  CI:
  Staging:
  Merge:
Dokumentasjon:
Åpne feil, risiko og spørsmål:
Neste oppgave:
Neste skill:
Varig lagret:
```

Avslutningen skal i tillegg foreslå neste ChatGPT-prompt og neste Codex-prompt. Siste seksjon skal være `Kopier inn i neste Codex-session` med en ferdig prompt som starter `$start-arbeidsokt`, angir dagens neste fokus og navngir anbefalt videre skill.

Avslutningsskillen endrer ikke filer og committer, pusher, merger eller deployer ikke. Slike handlinger utføres av leveranseskillen innen gjeldende mandat før avslutningskontrollen, eller bestilles senere hvis de faller utenfor mandatet. Skilloverganger utløser ikke egne avslutninger eller nye godkjenningspunkter.

## Dokumentasjonsplikt

En funksjonell endring er ikke ferdig før relevant dokumentasjon er oppdatert eller uttrykkelig kontrollert og funnet fortsatt korrekt.

## Automatisk staging-deploy

Målet er automatisk deploy til staging ved push etter at definerte tester har bestått. Dette er ønsket arbeidsflyt, men ikke implementert eller verifisert ennå. Valg av branch, GitHub Actions, secrets, servertilgang, rollback og testgates skal spesifiseres før oppsettet endres.
