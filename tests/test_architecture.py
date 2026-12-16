"""Guard the application boundary as adapters and commands are added."""

import ast
from pathlib import Path


def test_core_has_no_framework_or_infrastructure_imports() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "slactive"
    forbidden = (
        "typer",
        "rich",
        "tkinter",
        "yaml",
        "ctypes",
        "subprocess",
        "urllib",
        "platformdirs",
        "fcntl",
        "slactive.infrastructure",
        "slactive.desktop",
        "slactive.commands",
        "slactive.runtime",
    )
    for path in [root / "config.py", *(root / "core").glob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imports = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imports = [node.module or ""]
            else:
                continue
            assert not any(
                name == prefix or name.startswith(prefix + ".")
                for name in imports
                for prefix in forbidden
            ), f"Forbidden import in {path}: {imports}"


def test_infrastructure_never_imports_cli_commands() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "slactive" / "infrastructure"
    for path in root.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("slactive.commands"), path
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("slactive.commands"), path


def test_settings_controller_has_no_tk_or_concrete_adapter_imports() -> None:
    path = Path(__file__).resolve().parents[1] / "src" / "slactive" / "desktop" / "controller.py"
    forbidden = ("tkinter", "slactive.infrastructure", "slactive.runtime")
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imports = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            imports = [node.module or ""]
        else:
            continue
        assert not any(
            name == prefix or name.startswith(prefix + ".")
            for name in imports
            for prefix in forbidden
        ), f"Forbidden import in {path}: {imports}"
