# Import 2.0 – fase 7C, gjennomgang

Eiermandatet omfatter varig review, kø og arbeidsflate, redaksjonelle
avklaringer og gjenåpning etter [UX v6 revisjon 4](../features/IMPORT_2_0_UX_SPEC_V6.md#8-felles-review).
[ADR-013 §3](../decisions/ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md#3-versjonerte-jobber-kandidater-og-api-kontrakt)
styrer versjonering, autorisasjon og delt problemkontrakt. Godkjent
layoutreferanse er originalen med SHA-256
`938a40ea725772d96a70fb660a228652070047e3d1d6b3eeebe24aa324499628`.
Gjeldende EditorShell, UI-6 og typografi gjelder i den faktiske appen.

## 7C-A – varige kandidatbeslutninger

`ImportReviewRevision` er en append-only historikk med separat revisjon per
analysekandidat. Hver rad peker til én ferdig `REVIEW_PREP`-rad, og derfra til
analysekjøring, fryst utkast og privat kildemanifest. Databasen kontrollerer
jobb, reviewer og avtale. Revisjonen lagrer valgene, operasjons-ID, ansvarlig
reviewer og tidspunkt. Kildevalgene peker inn i den fryste kandidaten og
bruker dens rad-/celleproveniens. Råkilder beholdes i eksisterende lagring.

Under `/api/tenants/{tenant}/import-v2/jobs/{job}/review/{ordinal}/` leser
`GET ?revision=N` kandidatens grunnlag, problemer, matchforslag og gjeldende
valgrevisjon. `PUT` krever analyserevisjon, forventet valgrevisjon, UUID og
eksplisitt kommando. Tapt lagringssvar avstemmes med `POST read-back/`. En
identisk operasjon returnerer kvitteringen, mens annen kommando på samme
UUID eller et utdatert revisjonsnummer gir 409. Alle svar bruker privat
`no-store`. Gjeldende reviewer, eksakt tenant, SharingDomain, membership,
avtale, tilgang og privat kilde kontrolleres på nytt.

Kandidatens gjennomgangsstatus holdes separat fra Klare, Trenger valg,
Blokkert og Hoppet over. Uavklart lagrer en egen status. Utelatelse krever
et uttrykkelig valg med begrunnelse. Godkjenning avviser nødvendige
uavklarte valg og returnerer den strukturerte problemlisten. Gyldige
frosne kilder, eksplisitt false og tidligere beslutninger beholdes.
Utdaterte matchstempler kan gjøre godkjenningen stale. En kobling eller
stedstilknytning med uavklart profilidentitet får en avhengighet til
kandidaten. Usikre eller utilgjengelige providerforslag er rådgivende.

Migrasjon 0062 oppretter én tom tabell. Den tilbakefører ingen data og
stopper schema-reversering etter at varige reviewvalg finnes. Stopp nye
valg ved å stenge `IMPORT_V2_REVIEW_ENABLED`, som er av som standard.
De etablerte analyse- og adgangsportene gjelder fortsatt. Review lagrer
en plan for senere fullføring. Aktør-/personprofiler, eksisterende
relasjoner, assignments og PUBLIC endres først gjennom 7D-kontrakten.
Felles Place har en egen eksplisitt autorisert create/reuse-kontrakt i
ADR-012 som integreres i stedsgjennomgangen.

## Aktivering og drift

Reell import er HOLD. Reviewdata, valgrevisjoner og kilde-/bildereferanser
inngår i senere [retensjon](IMPORT_V2_RETENTION.md). Worker og providers
følger eksisterende aktiveringsporter. Samlet teknisk stagingdeploy
forutsetter grønn review og CI, fersk backuphelse og bekreftet skrivevindu.
