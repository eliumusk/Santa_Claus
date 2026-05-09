"""Environment preparation for Santa v2."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .protocol import EnvironmentSpec


def venv_bin_dir(env_dir: Path) -> Path:
    return env_dir / ("Scripts" if os.name == "nt" else "bin")


def venv_python(env_dir: Path) -> Path:
    return venv_bin_dir(env_dir) / ("python.exe" if os.name == "nt" else "python")


def prepare_environment(spec: EnvironmentSpec, repo_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    if spec.manager == "none":
        return env
    if spec.manager != "uv":
        raise ValueError(f"Unsupported environment manager: {spec.manager}")
    if shutil.which("uv") is None:
        raise RuntimeError("uv is required but was not found on PATH")

    env_dir = Path(spec.path) if spec.path else repo_root / ".santa" / "envs" / "default"
    if not env_dir.is_absolute():
        env_dir = repo_root / env_dir
    env_dir.parent.mkdir(parents=True, exist_ok=True)
    py = venv_python(env_dir)
    if not py.exists():
        subprocess.run(
            ["uv", "venv", str(env_dir), "--python", f"{sys.version_info.major}.{sys.version_info.minor}"],
            cwd=str(repo_root),
            check=True,
        )
    if spec.packages:
        subprocess.run(
            ["uv", "pip", "install", "--python", str(py), *spec.packages],
            cwd=str(repo_root),
            check=True,
        )

    env["VIRTUAL_ENV"] = str(env_dir)
    env["PATH"] = f"{venv_bin_dir(env_dir)}{os.pathsep}{env.get('PATH', '')}"
    env["SANTA_PYTHON_ENV"] = str(env_dir)
    return env
