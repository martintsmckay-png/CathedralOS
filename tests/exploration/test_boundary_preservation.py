import ast
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPLORATION_DIR = PROJECT_ROOT / "exploration"


def test_exploration_modules_do_not_import_legacy_runtime():
    for source_path in sorted(EXPLORATION_DIR.glob("*.py")):
        tree = ast.parse(
            source_path.read_text(encoding="utf-8"),
            filename=str(source_path),
        )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [node.module or ""]
            else:
                continue

            assert not any(
                name == "pantry_zork"
                or name.startswith("pantry_zork.")
                for name in imported
            ), f"{source_path.name} imports the legacy runtime"
