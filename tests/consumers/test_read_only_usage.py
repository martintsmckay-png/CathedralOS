import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CONSUMER_DIR = ROOT / "consumers"

FORBIDDEN_IMPORTS = {
    "pantry_zork",
}

FORBIDDEN_CALLS = {
    "save_game",
    "load_game",
    "write_text",
    "write_bytes",
}


def test_consumer_modules_do_not_import_runtime_or_save_modules():
    for source_path in CONSUMER_DIR.glob("*.py"):
        tree = ast.parse(source_path.read_text(), filename=str(source_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = {alias.name.split(".")[0] for alias in node.names}
                assert not imported.intersection(FORBIDDEN_IMPORTS), source_path

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root_name = node.module.split(".")[0]
                    assert root_name not in FORBIDDEN_IMPORTS, source_path


def test_consumer_modules_do_not_call_known_save_or_write_apis():
    for source_path in CONSUMER_DIR.glob("*.py"):
        tree = ast.parse(source_path.read_text(), filename=str(source_path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    called_name = node.func.attr
                else:
                    continue

                assert called_name not in FORBIDDEN_CALLS, source_path
