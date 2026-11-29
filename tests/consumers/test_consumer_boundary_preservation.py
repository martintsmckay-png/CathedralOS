import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASELINE = "pz-004.11-checkpoint"


def test_protected_runtime_and_service_layers_match_baseline():
    result = subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            BASELINE,
            "--",
            "pantry_zork.py",
            "exploration",
            "integration",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_legacy_runtime_file_exists():
    assert (ROOT / "pantry_zork.py").is_file()
