# Architecture Decision Records

ADR-er dokumenterer viktige valg som påvirker arkitektur, data eller arbeidsflyt.

## Beslutningsoversikt

| ADR | Beslutning | Kort status |
| --- | --- | --- |
| [ADR-001](ADR-001-TENANT_ARCHITECTURE.md) | Tenant-arkitektur | Godkjent og implementert |
| [ADR-002](ADR-002-PERSON_CONTACT_MODEL.md) | `PersonContact` som egen modell | Godkjent og implementert |
| [ADR-003](ADR-003-PUBLICATION_MODEL.md) | Separat intern og offentlig publiseringsmodell | Godkjent og implementert som grunnmodell |
| [ADR-004](ADR-004-IMPORT_ARCHITECTURE.md) | Import med preview og review før commit | Godkjent og implementert |
| [ADR-005](ADR-005-CONTACT_ARCHITECTURE.md) | Helhetlig kontaktarkitektur | Godkjent målarkitektur, delvis implementert |
| [ADR-006](ADR-006-SESSION_WORKFLOW.md) | Sesjonsflyt og varig prosjektminne | Godkjent og implementert |
| [ADR-007](ADR-007-IMAGE_ASSET_ARCHITECTURE.md) | Tenant-eid bildeassetarkitektur | Godkjent og fase 3B–3F-verifisert; senere cleanup/Import 2.0 er egne leveranser |
| [ADR-008](ADR-008-HETZNER_ONE_SERVER_STORAGE_AND_BACKUP_BASELINE.md) | Hetzner one-server storage og backup | Godkjent; operativ backupgrunnmur og image media/delivery restore ACTIVE |
| [ADR-009](ADR-009-PUBLIC_IMAGE_RUNTIME_RELEASE_DELIVERY_AND_RESTORE_SAFE_DENY_STATE.md) | Public image runtime, release delivery og restore-safe deny state | Godkjent; 3E.1A–3E.4 CLOSED/ACTIVE eller verifisert i staging |
| [ADR-010](ADR-010-INTERNATIONAL_PHONE_IDENTITY_AND_NORMALIZATION.md) | Internasjonal telefonidentitet og normalisering | Godkjent og implementert gjennom 4A–4H; `CLOSED / VERIFIED` etter owner-godkjenning 2026-08-29 |
| [ADR-011](ADR-011-SHARING_DOMAIN_CANONICAL_IDENTITY_AND_TENANT_ASSIGNMENTS.md) | SharingDomain, canonical Organization/Person og tenantassignments | Godkjent målarkitektur – ikke implementert |
| [ADR-012](ADR-012-PLACE_IDENTITY_GEOGRAPHIC_CLASSIFICATION_AND_ACTOR_ONLY_MAPS.md) | Place identity, geografisk klassifikasjon og actor-only kart | Godkjent målarkitektur – ikke implementert |
| [ADR-013](ADR-013-IMPORT_2_0_EXECUTION_AND_COMMIT_CONTRACT.md) | Import 2.0 | Godkjent arbeidsflyt og fullføring |
| [ADR-014](ADR-014-IMPORT_MODEL_TRIAL.md) | Modellprøve i Import | Global vedtatt for hele stagingperioden. Isolert sammenligning godkjent, femaktørjobb betinget. |

Detaljstatusen i hvert ADR er autoritativ dersom kortstatusen her ikke har alle nyanser.

## Minstekrav

Hver ADR skal inneholde:

- status
- bakgrunn
- beslutning
- begrunnelse
- konsekvenser

Små UI- og kodevalg skal ikke få egne ADR-er.
