"""Isolated acceptance tests for project_pantry_observation."""

from pathlib import Path
from unittest import mock

import pytest

import pantry_contract_observer
from pantry_contract_observer import PantryContractObservation
from pantry_exploration_projection import (
    MISSING_OBSERVATION_LIMITATION,
    STRUCTURAL_ONLY_NOTE,
    project_pantry_observation,
)


def _make_observation(**overrides) -> PantryContractObservation:
    defaults = {
        "contract_id": "pantry_contract_v1",
        "contract_version": "1.0",
        "status": "conforms",
        "conforms": True,
        "contract_verified": True,
        "mutated": False,
        "evidence_source": "<in-memory-snapshot>",
        "loader_state": "VALID_LIVE",
        "errors": (),
        "claims": ("Pantry structure conforms to v1.0.",),
        "limitations": (),
        "loader_findings": (),
    }
    defaults.update(overrides)
    return PantryContractObservation(**defaults)


def _observation_fingerprint(obs: PantryContractObservation) -> tuple:
    return (
        obs.contract_id,
        obs.contract_version,
        obs.status,
        obs.conforms,
        obs.contract_verified,
        obs.mutated,
        obs.evidence_source,
        obs.loader_state,
        obs.errors,
        obs.claims,
        obs.limitations,
        obs.loader_findings,
    )


def test_none_observation_yields_no_claims_and_explicit_limitation():
    claims, limitations = project_pantry_observation(None)

    assert claims == ()
    assert limitations == (MISSING_OBSERVATION_LIMITATION,)


def test_projection_returns_tuple_containers():
    claims, limitations = project_pantry_observation(_make_observation())

    assert isinstance(claims, tuple)
    assert isinstance(limitations, tuple)


def test_conforms_observation_preserves_status_and_structural_only_note():
    obs = _make_observation(
        claims=("All pantry entries valid.",),
    )

    claims, limitations = project_pantry_observation(obs)

    assert any("status='conforms'" in c and "conforms=True" in c for c in claims)
    assert "Observer claim: All pantry entries valid." in claims
    assert STRUCTURAL_ONLY_NOTE in limitations
    assert not any("does not establish conformance" in lim for lim in limitations)


def test_invalid_observation_surfaces_errors_without_promoting_conformance():
    obs = _make_observation(
        status="invalid",
        conforms=False,
        contract_verified=False,
        errors=("PANTRY_AMOUNT_NONNEGATIVE: garlic bread amount -999 < 0",),
        limitations=("Negative item amount rejected.",),
    )

    claims, limitations = project_pantry_observation(obs)

    assert any("status='invalid'" in c and "conforms=False" in c for c in claims)
    assert any("does not establish conformance" in lim for lim in limitations)
    assert "Observer error: PANTRY_AMOUNT_NONNEGATIVE: garlic bread amount -999 < 0" in limitations
    assert "Observer limitation: Negative item amount rejected." in limitations


def test_unverified_observation_explicitly_states_conformance_not_established():
    obs = _make_observation(
        status="unverified",
        conforms=False,
        contract_verified=False,
        loader_state="UNREADABLE",
        errors=("Cannot establish contract conformance from loader state 'UNREADABLE'.",),
        limitations=("Unread file cannot be verified.",),
    )

    claims, limitations = project_pantry_observation(obs)

    assert any("status='unverified'" in c for c in claims)
    assert any("does not establish conformance" in lim for lim in limitations)
    assert "Observer limitation: Unread file cannot be verified." in limitations
    assert any("UNREADABLE" in lim for lim in limitations)


def test_unsupported_version_stays_non_conforming():
    obs = _make_observation(
        contract_version="9.9",
        status="unsupported_version",
        conforms=False,
        contract_verified=False,
        errors=("Unsupported contract version '9.9'.",),
        limitations=("Contract registry only supports v1.0.",),
    )

    claims, limitations = project_pantry_observation(obs)

    assert any("status='unsupported_version'" in c and "conforms=False" in c for c in claims)
    assert any("does not establish conformance" in lim for lim in limitations)
    assert "Observer error: Unsupported contract version '9.9'." in limitations
    assert "Observer limitation: Contract registry only supports v1.0." in limitations


def test_non_observation_input_raises_type_error():
    with pytest.raises(TypeError):
        project_pantry_observation({"status": "conforms"})  # type: ignore[arg-type]


def test_projection_is_deterministic_non_mutating_and_performs_no_io_or_observer_calls():
    obs = _make_observation(
        status="invalid",
        conforms=False,
        contract_verified=False,
        claims=("Draft claim",),
        errors=("err-1",),
        limitations=("lim-1",),
    )
    before = _observation_fingerprint(obs)

    with (
        mock.patch.object(
            pantry_contract_observer,
            "observe_pantry_snapshot",
            side_effect=AssertionError("Observer must not be called during projection"),
        ),
        mock.patch.object(
            Path,
            "read_text",
            side_effect=AssertionError("Path.read_text must not be called"),
        ),
        mock.patch.object(
            Path,
            "read_bytes",
            side_effect=AssertionError("Path.read_bytes must not be called"),
        ),
    ):
        first = project_pantry_observation(obs)
        second = project_pantry_observation(obs)

    assert first == second
    assert _observation_fingerprint(obs) == before

def test_loader_findings_are_projected_as_distinct_limitations():
    obs = _make_observation(
        loader_findings=("permission denied",),
        status="unverified",
        conforms=False,
        contract_verified=False,
    )

    _, limitations = project_pantry_observation(obs)

    assert "Loader finding: permission denied" in limitations
    assert "Observer error: permission denied" not in limitations


def test_empty_loader_findings_add_no_loader_limitation():
    obs = _make_observation(loader_findings=())

    _, limitations = project_pantry_observation(obs)

    assert not any(
        limitation.startswith("Loader finding:")
        for limitation in limitations
    )
