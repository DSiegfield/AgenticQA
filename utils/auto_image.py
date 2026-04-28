"""
utils/project_builder.py

Auto-detects project type and builds a container image dynamically.
Supports Python and Node projects.

Features:
- Stack detection
- Dockerfile generation
- Image build (Docker/Podman)
- Hash-based caching (basic)
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal, Optional
import json
import re


# ─────────────────────────────────────────────
# Detection
# ─────────────────────────────────────────────

def detect_project_type(path: Path) -> Optional[str]:
    """
    Detects project type based on known files.

    Returns:
        "python" | "node" | None
    """

    if (path / "requirements.txt").exists():
        return "python"

    if (path / "pyproject.toml").exists():
        return "python"

    if (path / "package.json").exists():
        return "node"

    return None


# ─────────────────────────────────────────────
# Hashing (cache key)
# ─────────────────────────────────────────────

def compute_project_hash(path: Path, project_type: str) -> str:
    hasher = hashlib.sha256()

    # versão runtime
    if project_type == "python":
        hasher.update(_detect_python_version(path).encode())

    elif project_type == "node":
        hasher.update(_detect_node_version(path).encode())

    # ficheiros de deps (se existirem)
    files = [
        "requirements.txt",
        "pyproject.toml",
        "package.json",
        "package-lock.json",
    ]

    for name in files:
        file = path / name
        if file.exists():
            hasher.update(file.read_bytes())

    return hasher.hexdigest()[:12]


# ─────────────────────────────────────────────
# Dockerfile generators
# ─────────────────────────────────────────────

def generate_python_dockerfile(path: Path) -> str:
    version = _detect_python_version(path)
    requirements_path = _get_or_create_requirements(path)

    return f"""FROM python:{version}-slim
    WORKDIR /app
    ENV PYTHONUNBUFFERED=1

    COPY {requirements_path} requirements.txt
    RUN pip install --no-cache-dir -r requirements.txt

    RUN pip install --no-cache-dir \\
        pytest \\
        pytest-asyncio \\
        pytest-mock \\
        pytest-cov \\
        httpx \\
        requests \\
        freezegun \\
        hypothesis

    CMD ["pytest", "-q"]
    """

def generate_node_dockerfile(path: Path) -> str:
    version = _detect_node_version(path)

    return f"""
FROM node:{version}-alpine

WORKDIR /app

CMD ["sh", "-c", "if [ -f package.json ]; then npm install; fi && npm test"]
"""

# ─────────────────────────────────────────────
# Image Build
# ─────────────────────────────────────────────

def build_project_image_stream(
    path: Path,
    engine: str,
):
    """
    Generator that yields build logs in real-time.
    """

    project_type = detect_project_type(path)
    if not project_type:
        yield "❌ Unsupported project\n"
        return

    project_hash = compute_project_hash(path, project_type)
    image_tag = f"arena-auto:{project_hash}"

    if _image_exists(engine, image_tag):
        yield f"✅ Using cached image: {image_tag}\n"
        yield ("DONE", image_tag)
        return

    with tempfile.TemporaryDirectory(prefix="arena_build_") as tmpdir:
        build_dir = Path(tmpdir)

        # ─────────────────────────────
        # 📦 COPY DEPENDENCY FILES
        # ─────────────────────────────

        if project_type == "python":
            for name in ["requirements.txt", "pyproject.toml"]:
                src = path / name
                if src.exists():
                    shutil.copy2(src, build_dir / name)

            dockerfile = generate_python_dockerfile(path)

        elif project_type == "node":
            for name in ["package.json", "package-lock.json"]:
                src = path / name
                if src.exists():
                    shutil.copy2(src, build_dir / name)

            dockerfile = generate_node_dockerfile(path)

        # ─────────────────────────────
        # 🧱 WRITE DOCKERFILE
        # ─────────────────────────────

        (build_dir / "Dockerfile").write_text(dockerfile, encoding="utf-8")  # ✅ fix

        yield f"📦 Building image: {image_tag}\n"

        # ─────────────────────────────
        # 🐳 BUILD COMMAND
        # ─────────────────────────────

        cmd = [
            engine,
            "build",
            "-t",
            image_tag,
            str(build_dir),
        ]

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",   # ✅ fix — força UTF-8 em vez de cp1252
            errors="replace",   # ✅ fix — caracteres inválidos viram '?' em vez de crashar
            bufsize=1,
        )

        # 🔥 STREAM OUTPUT
        for line in process.stdout:
            yield line

        process.wait()

        if process.returncode != 0:
            yield "❌ Build failed\n"
            return

    yield f"✅ Build complete: {image_tag}\n"
    yield ("DONE", image_tag)

def cleanup_old_images(engine: str, prefix="arena-auto", keep_last=5):
    cmd = [engine, "images", "--format", "{{.Repository}}:{{.Tag}} {{.CreatedAt}}"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")  # ✅ fix

    images = [
        line for line in result.stdout.splitlines()
        if line.startswith(prefix)
    ]

    # ordenar por data (simplificado)
    images = images[::-1]

    for img in images[keep_last:]:
        tag = img.split()[0]
        subprocess.run([engine, "rmi", "-f", tag])

# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _image_exists(engine: str, tag: str) -> bool:
    try:
        cmd = [engine, "images", "-q", tag]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")  # ✅ fix
        return bool(result.stdout.strip())
    except Exception:
        return False

def _detect_python_version(path: Path) -> str:
    """
    Detect Python version from project files.
    Returns something like: "3.10", "3.11"
    """

    # pyproject.toml
    pyproject = path / "pyproject.toml"
    if pyproject.exists():
        content = pyproject.read_text(encoding="utf-8")  # ✅ fix
        match = re.search(r'requires-python\s*=\s*"[>=~^]*([\d\.]+)', content)
        if match:
            return match.group(1)[:4]

    # .python-version
    pyenv = path / ".python-version"
    if pyenv.exists():
        return pyenv.read_text(encoding="utf-8").strip()  # ✅ fix

    # runtime.txt
    runtime = path / "runtime.txt"
    if runtime.exists():
        return runtime.read_text(encoding="utf-8").strip().replace("python-", "")  # ✅ fix

    return "3.11"


def _detect_node_version(path: Path) -> str:
    """
    Detect Node version from project.
    """

    pkg = path / "package.json"

    if pkg.exists():
        data = json.loads(pkg.read_text(encoding="utf-8"))  # ✅ fix
        engines = data.get("engines", {})
        node_version = engines.get("node")

        if node_version:
            match = re.search(r"(\d+)", node_version)
            if match:
                return match.group(1)

    # .nvmrc
    nvmrc = path / ".nvmrc"
    if nvmrc.exists():
        return nvmrc.read_text(encoding="utf-8").strip().replace("v", "")  # ✅ fix

    return "20"


def _get_or_create_requirements(path: Path) -> str:
    """
    Returns the requirements file path relative to the image build context.
    If no requirements file exists, generates one from pip freeze and writes
    it into the project folder.
    """
    candidates = ["requirements.txt", "requirements/base.txt", "requirements/prod.txt"]

    for candidate in candidates:
        if (path / candidate).exists():
            return candidate

    # None found — generate from the current environment
    result = subprocess.run(
        ["pip", "freeze"],
        capture_output=True,
        text=True,
        encoding="utf-8",  # ✅ fix
    )
    requirements = result.stdout.strip()

    req_file = path / "requirements.txt"
    req_file.write_text(requirements, encoding="utf-8")  # ✅ fix

    return "requirements.txt"