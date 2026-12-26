# Arkivere eller slette en aktør

## Editor

Åpne aktøren, lagre eventuelle endringer og velg **Fjern aktør**.
Dialogen viser personkoblinger, vern, andre aktive kontorer, publisering
og konsekvensen for bilder. Avbryt med Lukk eller Escape.

**Arkiver for mitt musikkontor** er standardvalget. En redigerer får
aktøren tilbake fra **Arkiverte aktører** i oversikten. Personer,
titler, kontaktverdier og relasjoner beholdes, også ved siste aktør.
Den arkiverte koblingen forsvinner fra arbeidslisten. Ved gjenoppretting
brukes samme aktør og samme koblinger.

Hvis andre kontorer fortsatt har aktøren synlig, består offentlig visning
og tilgang der. Når det siste synlige kontoret arkiverer en publisert
aktør, avpubliseres den samtidig. Offentlig bildeserver krever publisert
aktør. Gjenoppretting publiserer aldri på nytt. Ingen arkivhandling flytter
bildeansvar, frigir blokkerte bilder eller endrer sikkerhetsloggen.
Et kontor som trenger ny bildeansvarlig bruker eksisterende autorisert
overføring til et synlig kontor som en separat handling.
Formell sperring av historisk bilde beholder sitt opprinnelige
administrative sikkerhetsløp selv om kontoret har arkivert aktøren.
Det gir ingen ny lesetilgang eller mulighet til å redigere bildet.

**Slett aktør** er et eget, permanent valg for gruppeadministrator eller
superadministrator på en ubeskyttet eldre profil. Skjemaet tilbyr det bare
der ingen historikk, tildeling, vernet bilde eller annet slettingsvern
hindrer handlingen. Koblingene fjernes, personene blir igjen.
Ved 409 fra et eldre slettekall må brukeren åpne aktøren på nytt
og vurdere arkivering.

## Integrasjon og datavern

Den tilgangsstyrte ruten `/api/tenants/{tenant}/actor-archive/`
viser kontorets eget arkiv. GET av aktørens ID under samme rute
gir virkningen uten å utlevere andre kontorers navn eller private data.
POST krever grunnlaget fra GET, eksplisitt valg, positiv bekreftelse
og operasjons-ID. Konto, rettighet, tilknytning, offentlig status,
koblinger, bildegrunnlag og historikk kontrolleres på nytt under lås.
I delt modus gjelder aktivt medlemskap, gjeldende aksept, egen tildeling
og separat publiseringsrett ved avpublisering. Nyere grunnlag gir 409.
Ved uavklart svar kontrolleres arkivet før ny handling.
Arkivering og gjenoppretting legger til hver sin uforanderlige hendelse.
Repetisjon av samme arkivoperasjon oppgir gjeldende status.

Arbeidslister, eldre koblingsliste, delt tilgang og matching filtrerer
arkiverte aktører. Nye opprettelser og import avvises ved treff i arkivet
på organisasjonsnummer eller normalisert navn uten motstridende numre.
Bruk gjenoppretting og kontroller identiteten. Tidligere importresultater
og historiske rapporter omskrives aldri. Den eldre eksportruten oppretter
jobmetadata. Den har ingen separat profilgenerator i dette kodegrunnlaget.

## Innføring

Følg ADR-011 og innfør 0065 etter 0064. Test sikkerhetskopi og separat
restore, og kontroller de eksisterende radene før første handling.
Tilbakeføring til 0064 er sperret ved registrert historikk. Etter første
arkivering brukes gjenoppretting eller retting fremover. Et eldre program
uten arkivfilter skal ikke tas i bruk med registrerte arkivhendelser.

Prøvd med fiktive data på PostgreSQL 16, inkludert siste og flere
kontortilknytninger, utdatert beslutning, fremmed kontor, mistet
medlemskap, duplikatvern og reell sletting av en ubeskyttet aktør.
Mobil og desktop er kontrollert i Chromium med simulerte API-svar.
Reelle handlinger i staging krever et separat kontrollert datavindu.
Eieren avgjør selv handling for den ordinære aktøren med vernet historikk.
Kun dokumentert testgrunnlag med kontrollert identitet og proveniens
kan behandles i den separate oppryddingen.
