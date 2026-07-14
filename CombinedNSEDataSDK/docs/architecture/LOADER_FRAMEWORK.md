# Loader Framework

## Purpose

The Loader Framework converts validated NSE SDK Information Assets into
database-ready rows.

---

## Flow

Raw JSON

↓

Generated Pydantic Model

↓

Information Asset Loader

↓

Database-ready Rows

↓

PostgreSQL

---

## Components

### BaseLoader

Defines the common interface for every Information Asset loader.

### LoaderRegistry

Maps NSE endpoints to their corresponding loaders.

### Information Asset Loader

Each Information Asset implements its own loader.

Examples:

- MarketStatusLoader
- OptionChainLoader
- OISpurtsLoader

---

## Design Principles

- Validate using generated models.
- Never parse raw JSON directly if a generated model exists.
- One loader per Information Asset.
- All loaders inherit from BaseLoader.
- LoaderRegistry resolves the correct loader automatically.

