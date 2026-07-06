from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


FORBIDDEN_ENGINE_PREFIXES = (
    "axion.ui",
    "axion.controllers",
)


def iter_python_files(base: Path):
    for path in base.rglob("*.py"):
        if "__pycache__" not in path.parts:
            yield path


def validate_engine_boundaries() -> list[str]:
    errors: list[str] = []
    engines_root = SRC / "axion" / "engines"
    for path in iter_python_files(engines_root):
        module = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            imported = None
            if isinstance(node, ast.ImportFrom):
                imported = node.module
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(FORBIDDEN_ENGINE_PREFIXES):
                        errors.append(f"{module}: forbidden import {alias.name}")
            if imported and imported.startswith(FORBIDDEN_ENGINE_PREFIXES):
                errors.append(f"{module}: forbidden import {imported}")
    return errors


def main() -> int:
    compile_result = subprocess.run(
        [sys.executable, "-m", "compileall", "src", "run.py"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if compile_result.returncode != 0:
        print(compile_result.stdout)
        print(compile_result.stderr)
        return compile_result.returncode

    boundary_errors = validate_engine_boundaries()
    if boundary_errors:
        print("\n".join(boundary_errors))
        return 2

    pytest_result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        text=True,
    )
    return pytest_result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
