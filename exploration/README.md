# PZ-004.10 — Exploration Layer

## Purpose

Provide read-only inspection and presentation interfaces for PantryZork
game state without modifying or integrating with the legacy runtime.

## Contract

- Source state is inspected through the ReadOnlyGameState protocol.
- Captured snapshots use detached immutable values.
- Room and inventory capture copy their input collections.
- Diagnostics derive presentation data from an existing snapshot.
- Exploration modules must not import the legacy pantry_zork runtime.
- Exploration functions do not mutate game state or input collections when
  source accessors are observational.

## Boundaries

- No save or load implementation.
- No persistence or checkpoint format changes.
- No runtime integration.
- No edits to pantry_zork.py.
- No claim of atomic or transactional snapshot capture.
- The Protocol documents the expected interface; it does not enforce
  runtime immutability or prevent side effects in source accessors.
- Diagnostics are presentation output, not authoritative game state.

## Reliability limits

This layer makes no new offline guarantee, crash-consistency claim,
or physical power-loss durability claim.

## Verification

Run the independent exploration suite:

.venv-ra001/bin/python -m pytest -q tests/exploration
