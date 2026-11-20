import copy

import pytest

import cathedral_exploration as exploration
import pantry_contract_observer
import pantry_zork
from pantry_contract_observer import PantryContractObservation
from pantry_exploration_projection import (
    MISSING_OBSERVATION_LIMITATION,
    STRUCTURAL_ONLY_NOTE,
)


def make_observation(**overrides):
    values = {
        "contract_id": "pantry",
        "contract_version": "1.0",
        "status": "conforms",
        "conforms": True,
        "contract_verified": True,
        "mutated": False,
        "evidence_source": "test-snapshot",
        "loader_state": "VALID_LIVE",
        "errors": (),
        "claims": (),
        "limitations": (),
        "loader_findings": (),
    }
    values.update(overrides)
    return PantryContractObservation(**values)


def make_snapshot():
    return pantry_zork.PantrySnapshot(
        state=pantry_zork.PantryLoadState.VALID_LIVE,
        data={"Flour": {"amount": 2, "unit": "cups"}},
        contract_verified=True,
    )


def inspect_pantry(**kwargs):
    return exploration.inspect_chamber(
        exploration.ExplorationState(chamber_id="pantry"),
        root=".",
        **kwargs,
    )


def test_default_pantry_inspection_reports_missing_observation():
    report = inspect_pantry()

    assert MISSING_OBSERVATION_LIMITATION in report.limitations
    assert report.chamber_id == "pantry"
    assert report.mutated is False


def test_conforming_observation_is_appended_without_authority_escalation():
    observation = make_observation(claims=("source claim",))
    report = inspect_pantry(pantry_observation=observation)

    assert any("status='conforms'" in claim for claim in report.claims)
    assert "Observer claim: source claim" in report.claims
    assert STRUCTURAL_ONLY_NOTE in report.limitations
    assert not any(
        "does not establish conformance" in note
        for note in report.limitations
    )
    assert report.mutated is False


def test_invalid_observation_preserves_errors_and_limitations():
    observation = make_observation(
        status="invalid",
        conforms=False,
        contract_verified=False,
        errors=("missing required field",),
        limitations=("additional check unavailable",),
    )
    report = inspect_pantry(pantry_observation=observation)

    assert any("status='invalid'" in claim for claim in report.claims)
    assert "Observer error: missing required field" in report.limitations
    assert (
        "Observer limitation: additional check unavailable"
        in report.limitations
    )
    assert any(
        "does not establish conformance" in note
        for note in report.limitations
    )


def test_unreadable_observation_is_not_promoted_to_verified():
    observation = make_observation(
        status="unverified",
        conforms=False,
        contract_verified=False,
        loader_state="UNREADABLE",
        errors=("permission denied",),
    )
    report = inspect_pantry(pantry_observation=observation)

    assert any("loader_state='UNREADABLE'" in claim for claim in report.claims)
    assert "Observer error: permission denied" in report.limitations
    assert any(
        "does not establish conformance" in note
        for note in report.limitations
    )


def test_unsupported_version_remains_nonconforming():
    observation = make_observation(
        contract_version="9.9",
        status="unsupported_version",
        conforms=False,
        contract_verified=False,
        errors=("unsupported contract version",),
    )
    report = inspect_pantry(pantry_observation=observation)

    assert any("v9.9" in claim for claim in report.claims)
    assert "Observer error: unsupported contract version" in report.limitations
    assert any(
        "does not establish conformance" in note
        for note in report.limitations
    )


def test_wrong_observation_type_fails_before_files_or_reader(monkeypatch):
    calls = []

    def forbidden_reader():
        calls.append("reader")
        raise AssertionError("reader must not run")

    def forbidden_files(*args, **kwargs):
        calls.append("files")
        raise AssertionError("file inspection must not run")

    monkeypatch.setattr(
        exploration, "inspect_allowlisted_files", forbidden_files
    )

    with pytest.raises(TypeError):
        inspect_pantry(
            pantry_observation={"status": "conforms"},
            pantry_reader=forbidden_reader,
        )

    assert calls == []


def test_reader_failure_and_supplied_observation_both_remain_visible():
    observation = make_observation()

    def failing_reader():
        raise RuntimeError("reader unavailable")

    report = inspect_pantry(
        pantry_reader=failing_reader,
        pantry_observation=observation,
    )

    assert any(
        item.path == "pantry_reader"
        and item.status == "callback_unverified"
        for item in report.items
    )
    assert any("status='conforms'" in claim for claim in report.claims)
    assert any(
        "Injected pantry reader failed: RuntimeError."
        in note
        for note in report.limitations
    )
    assert STRUCTURAL_ONLY_NOTE in report.limitations


def test_reader_and_observation_disagreement_is_preserved():
    observation = make_observation(
        status="unverified",
        conforms=False,
        contract_verified=False,
        loader_state="UNREADABLE",
        errors=("observer could not read source",),
    )

    report = inspect_pantry(
        pantry_reader=lambda: make_snapshot(),
        pantry_observation=observation,
    )

    assert any(
        "Injected pantry snapshot returned" in claim
        and "contract_verified=True" in claim
        for claim in report.claims
    )
    assert any("loader_state='UNREADABLE'" in claim for claim in report.claims)
    assert "Observer error: observer could not read source" in report.limitations


def test_non_pantry_chamber_ignores_pantry_observation():
    observation = make_observation()
    report = exploration.inspect_chamber(
        exploration.ExplorationState(chamber_id="clock_tower"),
        root=".",
        pantry_observation=observation,
    )

    assert report.chamber_id == "clock_tower"
    assert report.claims == ()
    assert MISSING_OBSERVATION_LIMITATION not in report.limitations
    assert STRUCTURAL_ONLY_NOTE not in report.limitations


def test_inspection_never_invokes_observer(monkeypatch):
    def forbidden_observer(*args, **kwargs):
        raise AssertionError("observer must not be invoked")

    monkeypatch.setattr(
        pantry_contract_observer,
        "observe_pantry_snapshot",
        forbidden_observer,
    )

    report = inspect_pantry(pantry_observation=make_observation())

    assert any("status='conforms'" in claim for claim in report.claims)


def test_observation_and_snapshot_payload_are_not_mutated():
    observation = make_observation(claims=("preserve this",))
    snapshot = make_snapshot()

    observation_before = copy.deepcopy(observation)
    snapshot_data_before = copy.deepcopy(snapshot.data)

    report = inspect_pantry(
        pantry_reader=lambda: snapshot,
        pantry_observation=observation,
    )

    assert observation == observation_before
    assert snapshot.data == snapshot_data_before
    assert report.mutated is False


def test_existing_keyword_call_shape_remains_compatible():
    snapshot = make_snapshot()

    report = exploration.inspect_chamber(
        exploration.ExplorationState(chamber_id="pantry"),
        root=".",
        pantry_reader=lambda: snapshot,
        audio_reader=lambda: "unused for pantry",
    )

    assert any(
        item.path == "pantry.json" and item.status == "snapshot"
        for item in report.items
    )
    assert MISSING_OBSERVATION_LIMITATION in report.limitations
    assert report.mutated is False

def test_loader_findings_reach_report_without_promoting_conformance():
    observation = make_observation(
        status="unverified",
        conforms=False,
        contract_verified=False,
        loader_state="UNREADABLE",
        loader_findings=("permission denied",),
    )

    report = inspect_pantry(pantry_observation=observation)

    assert "Loader finding: permission denied" in report.limitations
    assert "Observer error: permission denied" not in report.limitations
    assert any(
        "does not establish conformance" in note
        for note in report.limitations
    )
    assert any(
        "status='unverified'" in claim and "conforms=False" in claim
        for claim in report.claims
    )


def test_matching_state_and_verified_keep_reader_and_observer_evidence_separate():
    observation = make_observation(
        status="conforms",
        conforms=True,
        contract_verified=True,
        loader_state="VALID_LIVE",
        claims=("structural pantry check passed",),
    )
    snapshot = pantry_zork.PantrySnapshot(
        state=pantry_zork.PantryLoadState.VALID_LIVE,
        data={"Flour": {"amount": 2, "unit": "cups"}},
        contract_verified=True,
    )

    report = inspect_pantry(
        pantry_reader=lambda: snapshot,
        pantry_observation=observation,
    )

    assert any(
        "Injected pantry snapshot returned state='valid_json_valid_contract', contract_verified=True."
        in claim
        for claim in report.claims
    )
    assert any(
        "Supplied contract observation (pantry v1.0, source='test-snapshot') reports status='conforms'"
        in claim
        for claim in report.claims
    )
    assert "Observer claim: structural pantry check passed" in report.claims
    assert STRUCTURAL_ONLY_NOTE in report.limitations


def test_conflicting_contract_verified_on_matching_state_stays_explicit():
    observation = make_observation(
        status="invalid",
        conforms=False,
        contract_verified=False,
        loader_state="VALID_LIVE",
        errors=("amount out of bounds",),
    )
    snapshot = pantry_zork.PantrySnapshot(
        state=pantry_zork.PantryLoadState.VALID_LIVE,
        data={"Flour": {"amount": 2, "unit": "cups"}},
        contract_verified=True,
    )

    report = inspect_pantry(
        pantry_reader=lambda: snapshot,
        pantry_observation=observation,
    )

    assert any(
        "Injected pantry snapshot returned" in claim
        and "contract_verified=True" in claim
        for claim in report.claims
    )
    assert any(
        "contract_verified=False" in claim and "status='invalid'" in claim
        for claim in report.claims
    )
    assert "Observer error: amount out of bounds" in report.limitations
    assert any(
        "does not establish conformance" in note
        for note in report.limitations
    )


def test_reader_reason_and_supplied_observation_do_not_cross_contaminate():
    observation = make_observation(
        status="unverified",
        conforms=False,
        contract_verified=False,
        loader_state="UNREADABLE",
        loader_findings=("permission denied",),
    )
    snapshot = pantry_zork.PantrySnapshot(
        state=pantry_zork.PantryLoadState.INVALID_CONTRACT,
        data={},
        contract_verified=False,
        reason="snapshot reason only",
    )

    report = inspect_pantry(
        pantry_reader=lambda: snapshot,
        pantry_observation=observation,
    )

    assert "Loader finding: permission denied" in report.limitations
    assert "Loader finding: snapshot reason only" not in report.limitations
    assert not any(
        claim.startswith("Observer claim:") and "snapshot reason only" in claim
        for claim in report.claims
    )
    assert any(
        item.path == "pantry.json" and item.status == "snapshot"
        for item in report.items
    )
