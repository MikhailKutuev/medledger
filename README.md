# MedLedger

![CI](https://github.com/MikhailKutuev/medledger/actions/workflows/ci.yml/badge.svg)

A self-hosted service for keeping a patient's medical history in one place:
encounters, complaints, diagnoses, documents and treatment outcomes, modelled
after HL7 FHIR resources.

> **This project uses synthetic data only. Do not upload real patient data.**

## Goals

- Store and search a patient's medical timeline
- Role-based access with explicit patient consent
- Encrypted file storage and an audit log of every access

## Quick start
cp .env.example .env
docker compose up --build

The API is then available at http://localhost:8000 (docs at `/docs`).

## Development
uv sync
uv run pytest
uv run ruff check .

See [docs/architecture.md](docs/architecture.md) for design decisions.

## Status

Early development.
