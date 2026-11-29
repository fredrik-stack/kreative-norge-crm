# Fase 6C – stedskjerne, geografi og Editor/PUBLIC

## Mandat og grenser – 2026-11-29

Prosjekteier bestiller samlet A–D-implementering, syntetisk PG16-/Chromium-testing,
uavhengige reviews, PR-er, ordinær merge, grønn PR/main-CI og teknisk staging.
ADR-012 §28 tillater stedskjerne og STEDER-grunnlag før koordinater/kart.
Ingen Google, koordinatmodell, kartmarkør, personkart, Import2.0, eksport eller
produksjonssetting inngår. Ingen reell Place-/relasjonsbackfill eller ny rettighet
uten fersk godkjent mapping. De ni 6A/6B-gatene skal forbli av.

## A – global Place og kontrollerte kilder

0052 legger til tom Place, PlaceSourceIdentity, PlaceChange, GlobalPlaceGrant og
GlobalPlaceGrantRevocation. Ingen seed, eksterne kall eller endring av gamle
CRM-felt ved migrering. Place er global referansedata uten tenant/domain-eierskap,
CRM-notater eller koordinater. Navn alene er aldri unik identitet. Sjeldne globale registermutasjoner serialiseres på tvers av domener, slik at også similarity-kontrollen er beskyttet mot samtidighet. Manuell identitet
inkluderer land/type/region/kommune/locality; kildeidentitet inkluderer namespace,
ekstern ID og kontrollert versjon. Like navn i ulike områder kan eksistere.

Create/reuse er serverstyrt og krever eksplisitt aktivt medlemskap, gjeldende
avtaleaksept og CREATE_PLACE. Eksakte identiteter gjenbrukes; deaktivert/redirectet historikk inngår i konfliktkontrollen. lignende eller
konfliktende treff krever eksplisitt valg, aldri automatisk merge. Manuelt sted
krever brukerbekreftelse og relevant geografisk kontekst. Det blir canonical
USER uten systemvaliderte administrative koder, og kan ikke drive geografiske regler.
READ_PLACES, CREATE_PLACE, PROPOSE_PLACE_CORRECTION og MANAGE_GLOBAL_PLACE er egne
capabilities uten gruppe-/Django-superuser-fallback. Global forvaltning krever i
tillegg en eksplisitt, ikke tilbakekalt GlobalPlaceGrant; tenant-SUPERADMIN alene
holder ikke. Ingen reell fullmakt opprettes i leveransen.

Normal bruker kan foreslå rettelse. Globalt privilegert tjeneste tilbyr rename,
kontrollert source refresh, deaktivering/reaktivering og eksplisitt redirect/merge
med forventet revisjon og global bekreftelse. Originale relasjoner/kildeidentiteter
og historie beholdes. Referert Place slettes ikke. Immutable PlaceChange er både
audit og UUID-kvittering; scope og gjeldende avtale valideres ved commit. SQL
avviser manglende/mismatchet kvittering, direkte bypass, omskrevet historikk og
ugyldig redirect. Ukjent commit gir scoped read-back, aldri blind replay.

### Verifisert kildekontrakt

Kontrollert 2026-11-29 mot offisielle kilder:

- [Kartverkets vilkår](https://www.kartverket.no/api-og-data/vilkar-for-bruk),
  oppdatert 23.11.26: CC BY 4.0; SSR-bruk krediteres med © Kartverket og lenke.
- [Kartverkets veiledning](https://www.kartverket.no/api-og-data/stedsnavndata/brukarrettleiing-stadnamn-api)
  peker på `https://ws.geonorge.no/stedsnavn/v1/openapi.json`. ADR-012s eldre
  api.kartverket-adresse er ikke adapterens runtime-endepunkt.
- [SSB Klass API](https://data.ssb.no/api/klass/v1/api-guide.html): read-only og
  CC BY 4.0. Klass104 er fylker, Klass131 kommuner, Klass100 internasjonale
  alfa-2-land-/territoriekoder tilpasset SSB. Spesielle ikke-bokstavkoder utelates.

`crm/data/place_sources_20261129.json` er et datert, minimert offentlig snapshot:
3388 poster /15 kildeversjoner, gjeldende og historiske norske versjoner fra2017,
252 alfa-2-land-/territorieposter og separat verifisert SSR-sted586988 for Svalbard.
Versjon, gyldighet, navn/alternative skrivemåter, namespace og proveniens beholdes.
SSB-kommune0301 bevarer ledende null. Historiske treff er reviewgrunnlag, ikke
automatisk gjeldende geografisk sannhet. Ingen kilderegisterrad eller Place
opprettes automatisk i stagingdatabasen ved å levere dette kodegrunnlaget.

Svalbard er SSR-territorium2100, ikke et oppfunnet fylke i Klass104. Alfa-2 SJ
betyr Svalbard og Jan Mayen samlet og gir derfor ikke alene Nord-forslag.
SSR-stedsnummer, stedsnavnnummer og skrivemåte-ID holdes adskilt; adapteren bruker
namespace KARTVERKET_SSR_STED med stednummer.

Eksplisitt SSR-oppslag sender bare stedsstreng og eventuelt validert kommunenummer.
Ingen person-/aktør-ID, navn, kontakter eller CRM-relasjoner sendes. Faste HTTPS-
endepunkter, ingen redirect, timeout, svargrense og whitelist av navn/administrativ
kontekst; koordinater og ukjente felt lagres aldri. Bare stedstatus aktiv, med godkjent prioritert skrivemåte, kan bekreftes; relikt, planlagt og manglende status avvises. SSRs ukjente gyldighetsstart lagres som NULL, ikke en oppfunnet startdato. Server signerer bekreftelsesgrunnlag
med15minutters gyldighet. Ingen nettverkskall skjer i write-/importtransaksjonen.
SSB-kildevalg kan fungere uten nettverk; utenlandske byer/steder kan opprettes
brukerbekreftet med land og kontekst uten en ny geografisk provider.

### Gater og API

PLACE_READ_ENABLED, PLACE_WRITE_ENABLED, PLACE_PROVIDER_LOOKUP_ENABLED,
PLACE_SHADOW_ENABLED, GEOGRAPHIC_SUGGESTIONS_ENABLED og
STRUCTURED_PLACE_PUBLIC_ENABLED er separate defaultOFF-gater. Ingen frontend
åpner dem. Eksisterende ni gater forblir av; ny shared funksjonalitet har ingen
legacy-/superuser-bypass.

Private/no-store ruter under `/api/tenants/<tenant_id>/places/`: katalog/søk og
create/reuse, `context/`, `read-back/`, `source-lookup/`, `<id>/correction/` og
`<id>/govern/`. Klienten velger sted og eksplisitt geografisk kontekst; autentisert
bruker og tenant/domain bindes server-side og autoriseres i transaksjonen.

## Leveransestatus

A har13 grønne opprinnelige målrettede PG16-tester, inklusive faktisk mistet commit-ack/read-back, concurrency/reuse, negative scopes, globalgrant, kildewhitelist, rollback og direkte SQL-vern. Full regresjonsmatrise og separat review pågår. B-relasjoner, C-parser/shadow/regler
og D-Editor/API/PUBLIC følger i samme mandat. Ingen staging- eller aktiveringspåstand
følger av denne foreløpige kode-/dokumentasjonsstatusen. Full målarkitektur med
koordinater/kart i ADR-012 er ikke lukket av6C.

A-review fant fire konkrete hull: global similarity-concurrency, SSR-stedstatus, inaktiv historikk og reverseisolasjon. De er rettet med global registerlås, aktiv-status-whitelist, historikkonflikt og READ COMMITTED-guard, med egne negative tester. Ingen reell data-/schemaendring i staging.

Avtaleaksept følger vedtatt ADR-011 §8 og eksisterende6A-policy per bruker/domain-avtale. Aktivt medlemskap/capability må fortsatt gjelde eksakt handlingstenant, og objektwrites krever eksakt assignment. Akseptens opprinnelige tenant er proveniens, ikke et krav om dobbelt aksept. En multi-tenant-test kontrollerer både positivt samme-domain-utfall og negative manglende medlemskap/fremmed domain.

## B – canonical typed stedsrelasjoner og atomisk lagring

0053 legger til tom OrganizationPlace, PersonPlace, PlaceRelationCommit og
PlaceDomainAuthority. Relasjoner har bare canonical objekt/domain, ikke tenantkopi.
Flere steder og BASE/ACTIVITY_LOCATION/OTHER, maks én aktiv primær, unik aktiv
objekt/Place/rolle og private standardvalg. PersonPlace har ingen koordinat-/kartfelt.
Originaltekst og serverstyrt proveniens bevares; REMOVE deaktiverer uten å slette
historikk. Place-/objekt-/domain-identitet kan ikke reassosieres.

`place-profiles/<organization|person>/<id>/` leser og lagrer et eksplisitt samlet
utkast under autorisert assignment. Domene/user/tenant låses som i6A; database-
receipt gjenbruker eksisterende `crm_profile_write_authorized` uendret. UUID/read-back,
stale-token, global Place-revisjon, personpubliseringskanter, expected revision,
KEEP/SET/REMOVE og primærbytte er atomiske. Token binder også handlingstenant og
assignment. Private svar er no-store. Gamle tekstfelt skrives aldri av ny tjeneste.

Alle berørte publiserte aktører krever egen assignment og separat PUBLISH;
personstedspublisering kontrollerer hver aktiv publisert aktørkobling. Eksplisitt
publiseringsbekreftelse og SQL-dekning av hele aggregatet/aktørsettet kreves.
SQL beskytter også direkte ORM/SQL, scope, immutable kvitteringer og gammel
publisering ved fjerning. Globale referanser/redirectmål låses i stabil rekkefølge.

Enveis PlaceDomainAuthority har ingen apply-/aktiveringsrute. Den krever separat
fersk godkjent mapping, canonical6A-authority og dekning av alle ikke-tomme gamle
stedsfelt med aktive gyldige stedskoblinger. Deretter er gamle tekstfelt read-only;
kode-rollback beholder additivt schema og senere targetrollback må feile lukket.
Ingen marker, rettighet, kobling eller publication opprettes i migrering/staging.

B-review rettet atomisk rollebytte ved å frigjøre aktive uniqueslots før sluttverdier, og styrket enveis cutoverinnsetting med READ COMMITTED, domain/user/medlemskaps-/referanselås og gyldig eksplisitt operatør med gjeldende avtale. Ingen apply-rute er lagt til.


## C – geografiske regler og skrivebeskyttede kandidater

0054 legger til tre tomme tabeller: GeographicTenantRuleSet, GeographicTenantRule
og GeographicRuleChange. Ingen regler eller tenantassignments seedes i staging.
Eksplisitt MANAGE_GEOGRAPHIC_RULES krever aktivt gruppeadmin-/superadmin-medlemskap
og gjeldende bruker/domain-avtale; Django-superuser gir ingen rett. Hver endring
oppetter en ny domainbundet versjon med immutable regler/audit, expected revision,
UUID/read-back og atomisk pensjonering av forrige versjon. SQL beskytter scope,
hel kvittering, gyldighet og historikk. Read-back av en pensjonert versjon er ikke
current. Bare tjenestekontrollerte gjeldende offentlige koder kan velges.

Standardsettet har ADR-012s 16 regler: Nord=18/55/56 + SSR-territorium2100,
Tempo=50/15, Brak=46, STAR=11, SØRF=42, ØKS=40/33/39, MØST=03/32/34/31.
Regler kan overlappe, og flere steder kan gi flere forklarte forslag. Match krever
SOURCE-bekreftet Place med systemvaliderte gjeldende administrative koder og
regelens kildeversjon; manuelt navn, historisk kode, SJ-landkode eller koordinater
gir aldri geografisk match. Utenlandsk/uavklart utfall er eksplisitt ikke-geografisk
råd om gjeldende handlingstenant. Redaktørens overstyring er bare lokal bekreftelse,
ingen assignment, medlemskap eller tilgangsendring.

API under `places/geography/`: `rules/` GET/PUT, `read-back/` POST og
`suggestions/` POST. Sistnevnte mottar bare Place-ID-er og valgfri gjeldende tenant,
aldri personidentitet eller kontaktdata. Alt er private/no-store og gatebeskyttet.

Parseren er deterministisk, uten nettverk/DB-writes. Den beholder råtekst, deler
flere verdier, bruker eksplisitt land/fylkeskontekst, skiller entydige kandidater,
like navn, historikk, utenlandsk og uavklart. Daterte SSB-endringstabeller gir
forklarbar historisk kandidatlinje; bare entydig etterfølger følges. Uendrede
koder/navn kan følges mellom naboversjoner. Splittede koder velges aldri automatisk.
Historisk navn uten kvalifiserende kontekst kan fortsatt være tvetydig selv om ett
av navnene finnes i dag. Ingen kandidat er en godkjent mapping.

`shadow_structured_places --private-output <absolutt privat fil>` krever egen
PLACE_SHADOW_ENABLED. Den kjører REPEATABLE READ READ ONLY med tids-/antallsgrense,
grupperer bare geografitekst/antall og skriver private kandidater med 0600.
Ingen profil-ID-er, navn, kontakter eller tenanttilknytning eksporteres i grunnlaget.
Stdout inneholder bare samlede statusantall, structured-link-/cutoverantall,
writes=0 og mapping_approved=false. Ingen apply-/backfill-rute finnes.

Fersk, avgrenset stagingkartlegging 29.11.26: 128 aktører /157 personer,
125/143 med stedsverdi, 57/46 ulike tekstverdier inklusive tom. Privat gruppert
kildegrunnlag er bevart for review, uten profilidentifikatorer. Endelig parser- og
staging-shadowutfall rapporteres etter teknisk deploy. Reell mapping krever ferskt
per-entity-grunnlag og godkjenning; dette er ikke gjennomført her.

C har 11 grønne målrettede PG16-/parser-tester: alle16 territorieutfall,
utenlandsk/uavklart, overlapp/flere steder, versjonering, stale/concurrency,
faktisk mistet commit-ack/read-back, rollback, negative rettigheter, direkte SQL,
PII-avvisning og private kandidatgrenser. Full regresjon og uavhengig review følger.

C-review bevarer nå et eksplisitt reviewkrav ved uløst historisk kommunesplitt, selv om samme navn finnes i gjeldende versjon (Haram/Ålesund). Ugyldig fylkeskvalifikasjon kan ikke skjule et andre sted i en kommaseparert liste (Bergen, Oslo). Egne regresjoner dekker begge.


## D – Editor og felles tekstlig PUBLIC

Egen stedsside fra eksisterende aktør-/personprofil, med selvstendig serverkontrollert
Place-context (uavhengig av tagg-UI). Katalog/søk, tydelig offentlig kode/versjon,
valgt kildebekreftelse, eksplisitt Kartverket-oppslag når separat gate tillater det,
brukerbekreftet manuelt sted med land/type/kontekst, gjenbruk og similarity-feedback.
Flere koblinger, rolle, maks én primær, opprinnelig tekst, eksplisitt offentlig valg,
fjerning som historikk, lagre/gjenåpne og eksisterende navigasjonsvern.

Stale og ukjent utfallet beholder utkastet. UUID/read-back avklarer faktisk commit
uten automatisk replay, både ved global opprettelse/gjenbruk og relasjonslagring.
Geografiforslag viser kodematch og regel-/kildeversjon. Redaktøren kan bekrefte at
aktivt Musikkontor beholdes uavhengig av rådet; dette er en lokal vurdering,
ikke lagring av assignment, medlemskap eller persondata hos provider.

Privat profil-API har additive `structured_places` når Place-read er aktiv.
Den egne `place-profiles`-ruten leser/lagrer komplett typed aggregat. Ingen ny
superuser-/legacytilgang er laget. Read-only UI reflekterer også write-gatene.

`place_public` er felles tekstresolver for actor-API, lister og HTML, samt personens
aktørspesifikke API-/HTML-visning. Bare active+is_public og eksakt canonical domain
projiseres; redirect løses til aktiv identitet. PUBLIC får et minimert feltsett med
navn/land/type/kontekst/rolle/primær/tekstlabel, aldri råtekst, proveniens, kontakter,
koordinater eller provider-cache. Personsted krever også publisert aktør og aktiv
publish_person-kobling i samme domain. Ingen personkart-/kartmarkørrute finnes.

STRUCTURED_PLACE_PUBLIC_ENABLED krever canonical PUBLIC-snapshotgrensen. Før
PlaceDomainAuthority bevares reelle legacy-stedsfelt og visning, også når target
forespørres med tomme strukturerte relasjoner. De nye `structured_places`-listene
inneholder likevel bare eksplisitt offentlige relasjoner. Etter separat godkjent
cutover kommer stedsteksten bare fra offentlige relasjoner; tom tekst er da en
reell privatstatus. Flag-rollback etter marker feiler lukket. Stedssøk etter
cutover bruker samme offentlige stedsvalg og kan ikke finne privat gammel tekst.
Ingen marker opprettes i denne leveransen.

Verifisert lokalt: 6 nye PUBLIC-/API-tester +8 eksisterende kontakt-PUBLIC-tester
på PG16, 93 frontendtester og production build. Tre faktiske Chromium/API/PG16-
reiser på1280/390px dekker kilde/manual/reuse, similarity-avvisning, primær/rolle,
public/private, georåd/overstyringsbekreftelse, lagre/gjenåpne, navigasjonsvern,
person uten kart, reell commit med mistet HTTP-svar og stale-utkast. Alle grønne.
Full backend-/Chromium-regresjon og separate kode-/UI-reviews følger før merge.


D-review rettet seks konkrete funn: rådgivningssvar bindes til et låst stedsutvalg,
semantisk tilbakeføring gjør skjemaet rent, og angre fjerning gjenoppretter hele
primær-/offentlig-/rolletilstanden. Kontaktpreview bruker samme stedskontrakt også
ved draft-endret personpublisering. Aktør/personstedsdata og kildeidentiteter
batchhentes, med requestbundet cache og bounded redirect-kjede; positiv test gir
høyst én authorityspørring under samlet projeksjon, uten vekst per aktør/person.
PUBLIC metadata og HTML viser relevant fast SSB-/© Kartverket-kreditering og
CC BY4.0-lenke. Ingen rå providerpayload er lagt til. Additiv privat profilvisning
låser de samme globale referansene som den egne stedsruten.

Etter retting: 9 nye PUBLIC/API-regresjoner +8 kontakt-PUBLIC grønne på PG16.
Første fullmatrise999 grønn (1 etablert skip); siste-head-fullmatrise følger etter
rettingene. 74 øvrige Chromium-reiser besto; de fire PUBLIC-bildereisene ble
kjørt separat med etablert dedikert bildefixture og besto4/4. Den første
samkjøringen manglet denne fixturen og regnes ikke som grønn for de fire.

Siste D re-reviewsekvenser er også dekket: forkast/statusinnlasting låses under
georåd, og undo av gammel primær demoterer eventuelt nytt primærvalg atomisk i
utkastet. Preview med Place-marker og avslått steds-PUBLIC gir kontrollert503,
aldri gammel stedstekst. Målrettet PG16-matrise er nå18 (10 nye+8 kontakt);
alle3 faktiske browserreiser er grønne med de nye sekvensene.
