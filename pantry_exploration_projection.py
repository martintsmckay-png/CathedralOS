"""Pure read-only projection from PantryContractObservation to exploration notes."""

from __future__ import annotations

from typing import Tuple

from pantry_contract_observer import PantryContractObservation

STRUCTURAL_ONLY_NOTE = (
    "Contract observer evaluation is structural only; it does not establish "
    "provenance, runtime enforcement, or ongoing snapshot immutability."
)

MISSING_OBSERVATION_LIMITATION = (
    "No contract observer telemetry was supplied; independent contract "
    "observation was not performed in this inspection."
)


def project_pantry_observation(
    observation: PantryContractObservation | None,
) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """Project an optional observation into (claims, limitations).

    Pure translation only: no observer invocation, filesystem access,
    input mutation, repair, or runtime enforcement.
    """
    if observation is None:
        return (), (MISSING_OBSERVATION_LIMITATION,)

    if not isinstance(observation, PantryContractObservation):
        raise TypeError(
            "observation must be a PantryContractObservation or None."
        )

    claims: list[str] = [
        (
            f"Supplied contract observation ({observation.contract_id} "
            f"v{observation.contract_version}, source={observation.evidence_source!r}) "
            f"reports status={observation.status!r}, conforms={observation.conforms!r}, "
            f"contract_verified={observation.contract_verified!r}, "
            f"loader_state={observation.loader_state!r}, mutated={observation.mutated!r}."
        )
    ]

    for claim in observation.claims:
        claims.append(f"Observer claim: {claim}")

    limitations: list[str] = [STRUCTURAL_ONLY_NOTE]

    if (
        observation.status != "conforms"
        or observation.conforms is not True
        or observation.contract_verified is not True
    ):
        limitations.append(
            f"Contract observation does not establish conformance "
            f"(status={observation.status!r}, conforms={observation.conforms!r}, "
            f"contract_verified={observation.contract_verified!r})."
        )

    for error in observation.errors:
        limitations.append(f"Observer error: {error}")

    for finding in observation.loader_findings:
        limitations.append(f"Loader finding: {finding}")

    for limitation in observation.limitations:
        limitations.append(f"Observer limitation: {limitation}")

    return tuple(claims), tuple(limitations)
