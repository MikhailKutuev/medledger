# MedLedger: architecture and decisions

## Goal

Medical records are often scattered across clinics, which means repeated
examinations, lost history and long queues. MedLedger is a self-hosted service
that keeps a patient's medical history in one place (encounters, complaints,
diagnoses, documents, treatment and outcomes) so that a doctor can see the
relevant history and a patient can look up their own records.

## Scope

**In scope:**

- Storing and searching a patient's medical timeline
- Data modelled after HL7 FHIR resources
- File and image attachments, stored encrypted
- Role-based access with explicit patient consent
- An audit log of who accessed which record
- A generator of synthetic patients for development and tests

**Deliberately out of scope:**

- Real patient data. The project uses synthetic data only.
- A single national or cross-hospital system. That would require integrations,
  contracts and certification that one developer cannot provide, so the project
  targets one patient or family, or one small practice, per deployment.
- Compliance certification. MedLedger is not a medical device and is not
  intended for clinical use.
- Training or fine-tuning machine learning models on patient data. See
  "Future work" below.

## Stack and why

- **Python + FastAPI**: concise, typed API code with automatic OpenAPI docs.
- **PostgreSQL**: relational integrity for clinical data, good support for JSON
  columns (useful for FHIR-like payloads) and full-text search.
- **SQLAlchemy + Alembic**: explicit models and versioned schema migrations,
  so every schema change is reviewable and reversible.
- **Docker Compose**: the whole stack (API + database) starts with one command,
  which keeps development and CI environments identical.
- **uv, ruff, pytest, GitHub Actions**: reproducible dependencies (lock file),
  linting and tests on every push.

## Configuration

Settings come from environment variables (`.env` locally, see `.env.example`).
Secrets are never committed. Generated Alembic migrations are excluded from
linting.

## Data model (planned)

Loosely based on FHIR, simplified to what the service needs:

- **Patient**: the person whose history is stored
- **Encounter**: a visit or contact with a clinician
- **Condition**: a diagnosis or complaint
- **Observation**: a measurement or lab result
- **DiagnosticReport**: a clinician's conclusion, linked to attached files
- **Consent**: which user may see which patient's records, and until when

Only a subset of FHIR is implemented. Full conformance is a non-goal.

## Security and privacy decisions

- Synthetic data only; the README states this explicitly.
- Roles: a patient sees their own records, a clinician sees only the patients
  who have granted consent.
- Files are encrypted at rest. The database stores only metadata and file
  references.
- Every read of a patient's record is written to an audit log.
- Secrets live in environment variables, not in the repository.

## Roadmap

1. Skeleton: repository, Docker, database, migrations, CI (done)
2. Data model and CRUD for the core resources
3. Authentication, roles and consent
4. File uploads, encryption and the audit log
5. Search and patient timeline
6. Synthetic data generator, test coverage, documentation of trade-offs

## Future work

- A consultation mode where a patient asks a question and the service surfaces
  relevant entries from their own history. Any AI-assisted feature would run on
  a single patient's data inside their own deployment, never on pooled data.
  Learning from past treatments across patients would need anonymisation and
  legal review (medical confidentiality, GDPR), so it is not planned.

## Known trade-offs

- Partial FHIR support in exchange for a smaller, understandable schema.
- A single deployment per practice instead of a multi-tenant service, which is
  simpler and safer but harder to scale.
- Synchronous API and no message queue; sufficient for the intended scale.
