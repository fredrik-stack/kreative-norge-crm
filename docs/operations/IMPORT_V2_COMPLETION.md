# Fullføring av Import 2.0

Serverdelen av [ADR-013 §5](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md)
er prøvd lokalt på PostgreSQL 16 med syntetiske data. Dokumentet bekrefter
ingen stagingaktivering. Visuell kontroll, virkelige tilganger, retensjon,
overgang fra eldre import og samlet driftsprøve følges separat.

## Fra kontroll til kvittering

Under `/api/tenants/{tenant}/import-v2/jobs/{job}/` henter ansvarlig
redaktør `final/?revision=N` med GET. Én plan omfatter hele den
gjeldende køen. En uløst kandidat gir tom versjon. Hver rad har ordinal,
status og handlinger. Synlige personkoblinger er egne rader under
`public_changes` selv når aktøren mangler i filen. Gjennomgangen viser
bare kanalene som PUBLIC tar med. Den leser aldri private notater som
offentlig profiltekst.

Før og etter viser kontaktkanalene i samme rekkefølge som på aktørsiden.
E-post vises før telefon. Innenfor hver type står en synlig primærkontakt
først, deretter følger de øvrige i opprettelsesrekkefølge. Nye kanaler
følger den planlagte skriverekkefølgen. En endring som bare flytter en
synlig adresse, krever også offentlig bekreftelse. Hvis samme person har
én synlig adresse hos en annen aktør, forblir den visningen uendret.
Kontakt-ID og primærstatus brukes internt og utelates fra sammenligningen.
Det offentlige API-et beholder sin egen sortering etter type og verdi.

POST til `final/` krever `revision`, `operation_id`, `version` og
`public_confirmation`. Siste felt må være versjonen ved offentlig
endring og ellers null. Behold operasjons-IDen til utfallet er kjent.
Ved avbrudd eller ukjent svar leses `result/` på nytt. Kontroller
`committed` og operasjon før et eventuelt nytt forsøk med samme innhold.
En lagret jobb kan ikke redigeres gjennom review, utkast eller analyse.

Serveren låser kilden og de samme tabellene som profilskriveren, deretter
domenet, brukere, medlemskap og jobb. Den kontrollerer revisjoner, nye
treff, vedtak, avtale, bilder og berørte profiler på nytt. Den bruker
låste deler av tjenestene for delte profiler, tilknytning, bilder,
kontakt og sted i samme databasetransaksjon. Tomme felt gir ingen
overskriving. Nye profiler får jobbens kontor. Kategorien må finnes
i den etablerte taksonomien. SQL-vernet tillater bare de konkrete
innsettingene og fjerningene som den nye kvitteringen angir for riktig
profil, tilknytning, bruker og avtale i samme transaksjon.

## Etter lagring

Resultatet og planen lagres privat sammen med operasjon og versjon.
Rapporten har ordinal -1. Andre ventende oppgaver peker til et konkret
bildevalg. POST `result/` med `ordinal` utfører én oppgave på nytt
etter tilgangskontroll. Ved byttet bilde må gjeldende valg undersøkes.
En ny import vil ikke reparere en bildeleveranse. GET `report/` gir
den ferdige JSON-rapporten. Lesing av resultatet krever ingen ny
kildeinnhenting. Rapport, profilnavn og offentlig før/etter inngår i
[retensjonsarbeidet](IMPORT_V2_RETENTION.md). De skal aldri legges i Git.

## Verifikasjon og tilbakeføring

`crm.test_import_completion` dekker dobbeltforsøk, svar som tapes etter
commit, avbrudd før kvittering, tapt adgang, ny CRM-match, kategorivern,
tre aktører og én offentlig personrad, to titler, endring hos to aktører
utenfor kilden og ny levering fra et allerede behandlet bilde med lokal
sikkerhetslogg. Testene sammenligner også tolv nye adresser med faktisk
lagring og avviser et ubekreftet bytte av kontaktrekkefølge.
`ImportCompletion.test.tsx` kontrollerer begge visningene og knappen for
bekreftelse. Kjør også eksisterende review-, bilde-, kontakt-, steds-
og profiltester før integrasjon.

Migrasjon 0063 har ingen datakonvertering. Prøv først på isolert kopi
med samme PostgreSQL-versjon. Sammenlign skjema og alle gamle rader.
Bakovermigrering stopper når det finnes kvitteringer. Ved problemer etter
skriving må berørte skriveruter stanses og ny kode rettes fremover.
Bevar kvitteringer, revisjoner, bildesperrer og historiske referanser.
Aldri bruk en eldre databasekopi over en levende database.
