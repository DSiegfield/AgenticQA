"""
arena/workspace.py
------------------

Creates and manages an isolated workspace for adversarial code testing.

Features:

* Clean codebase extraction
* Smart filtering
* LLM-friendly code inspection
* Safe patch application
"""

from __future__ import annotations

import difflib
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from langchain_core.tools import tool

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
}

EXCLUDED_FILES = {
    ".env",
    "Dockerfile",
    "docker-compose.yml",
    "podman-compose.yml",
    "test_arena.py"
}

ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".md",
}

MAX_FILE_SIZE = 12_000   # prevent context explosion
PREVIEW_LINES = 80       # LLM-friendly preview

# ─────────────────────────────────────────────
# Workspace Creation
# ─────────────────────────────────────────────

def create_workspace(source_path: Path, workspaces_root: Path, prefix: str = "ws") -> Path:
    """
    Create a sanitized, isolated copy of a codebase inside a shared workspaces folder.

    A uniquely named subfolder (e.g. ws_3f2a1b4c) is created automatically inside
    workspaces_root — you never need to worry about naming collisions.

    Idempotent by design: if workspaces_root already contains a subfolder whose
    name starts with the given prefix AND that folder is non-empty, it is assumed
    to be a previously created workspace for this run and is returned as-is.
    This prevents LangGraph re-running the validator on every node from spawning
    multiple workspace copies.

    Args:
        source_path:     Path to the source codebase.
        workspaces_root: Parent folder that holds all workspaces.
                         Created automatically if it does not exist yet.
        prefix:          Short label prepended to the workspace folder name.
                         Defaults to "ws". Use something like the project name
                         to make the folder easier to identify at a glance.

    Returns:
        The Path of the newly created (or already existing) workspace subfolder.

    Raises:
        FileNotFoundError: If source_path does not exist.
    """
    import uuid

    source_path = Path(source_path).resolve()
    workspaces_root = Path(workspaces_root).resolve()

    if not source_path.exists():
        raise FileNotFoundError(f"Source path not found: {source_path}")

    workspaces_root.mkdir(parents=True, exist_ok=True)

    # ── Reuse guard ───────────────────────────────────────────────────────
    # If a workspace with this prefix already exists and is non-empty, return
    # it instead of creating a new one.  Covers the case where LangGraph
    # re-instantiates QAState on every node transition.
    existing = sorted(
        p for p in workspaces_root.iterdir()
        if p.is_dir() and p.name.startswith(f"{prefix}_")
    )
    if existing:
        latest = existing[-1]  # most recent by lexicographic sort (uuid suffix)
        if any(latest.iterdir()):
            return latest
    # ─────────────────────────────────────────────────────────────────────

    workspace_name = f"{prefix}_{uuid.uuid4().hex[:8]}"
    workspace_path = workspaces_root / workspace_name
    workspace_path.mkdir()

    _copy_filtered(source_path, workspace_path)

    return workspace_path


def _copy_filtered(src: Path, dst: Path):
    for item in src.iterdir():
        if _should_skip(item):
            continue

        target = dst / item.name

        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            _copy_filtered(item, target)
        else:
            shutil.copy2(item, target)


def _should_skip(path: Path) -> bool:
    if path.is_dir():
        return path.name in EXCLUDED_DIRS

    if path.is_file():
        if path.name in EXCLUDED_FILES:
            return True
        if path.suffix not in ALLOWED_EXTENSIONS:
            return True

    return False


# ─────────────────────────────────────────────
# Codebase Inspection (LLM-Optimized)
# ─────────────────────────────────────────────

def build_tree(workspace_path: Path) -> str:
    """
    Returns a directory tree (VERY important for Analyst agent)
    """
    lines = []

    for path in sorted(workspace_path.rglob("*")):
        rel = path.relative_to(workspace_path)
        indent = "  " * (len(rel.parts) - 1)

        if path.is_dir():
            lines.append(f"{indent}📁 {path.name}/")
        else:
            lines.append(f"{indent}📄 {path.name}")

    return "\n".join(lines)


def read_codebase(
    workspace_path: str | Path,
    focus_files: Optional[List[str]] = None,
    preview_only: bool = True,
) -> tuple[str, str]:
    """
    Smart codebase reader for LLMs.

    Modes:
    - Full scan (first iteration)
    - Focused scan (later iterations)
    """
    _root = Path(workspace_path)

    if not _root.exists():
        return "Error: workspace not found.", ""

    output = []

    for file in _root.rglob("*"):
        if not file.is_file():
            continue

        rel_path = file.relative_to(_root).as_posix()

        if focus_files and rel_path not in focus_files:
            continue

        if _should_skip(file):
            continue

        try:
            content = file.read_text(encoding="utf-8")

            if len(content) > MAX_FILE_SIZE:
                content = content[:MAX_FILE_SIZE] + "\n# [TRUNCATED]"

            if preview_only:
                content = "\n".join(content.splitlines()[:PREVIEW_LINES])

            output.append(f"## FILE: {rel_path}")
            output.append(content)
            output.append("\n")

        except Exception as e:
            output.append(f"## FILE: {rel_path} (ERROR: {e})")

    tree = build_tree(_root) if not preview_only else ""
    code = "\n".join(output) if output else "Empty workspace."
    return code, tree


# ─────────────────────────────────────────────
# Patch Application (Refactor Agent Tool)
# ─────────────────────────────────────────────

@tool
def apply_patch(workspace_path: str, modified_files: Dict[str, str]) -> str:
    """
    Applies file-level patches to the workspace.

    The agent must send FULL file contents (not diffs).
    """
    root = Path(workspace_path)

    if not root.exists():
        return "Workspace not found."

    results = []

    for rel_path, content in modified_files.items():
        try:
            file_path = root / rel_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            results.append(f"UPDATED: {rel_path}")
        except Exception as e:
            results.append(f"ERROR: {rel_path} → {str(e)}")

    return "\n".join(results)


# ─────────────────────────────────────────────
# Focus Helper (VERY IMPORTANT)
# ─────────────────────────────────────────────

def extract_relevant_files_from_errors(errors: str) -> List[str]:
    """
    Extract filenames from traceback/logs.
    Used to focus next iteration.
    """
    import re

    matches = re.findall(r'File "(.+?)"', errors or "")

    cleaned = []
    for m in matches:
        if "/" in m:
            cleaned.append(m.split("/")[-1])

    return list(set(cleaned))


@tool
def read_file(workspace_path: str, file_path: str) -> str:
    """
    Reads a single file from the workspace.

    Use this when you need to inspect a specific file in detail.
    Prefer this over reading the entire codebase to save context.
    """
    root = Path(workspace_path)
    target = root / file_path

    if not target.exists():
        return f"Error: File '{file_path}' not found."

    if not target.is_file():
        return f"Error: '{file_path}' is not a file."

    try:
        content = target.read_text(encoding="utf-8")

        if len(content) > 12000:
            content = content[:12000] + "\n# [TRUNCATED]"

        return f"## FILE: {file_path}\n{content}"

    except Exception as e:
        return f"Error reading file '{file_path}': {str(e)}"


@tool
def search_code(workspace_path: str, query: str) -> str:
    """
    Searches codebase for matches in the query.
    """
    root = Path(workspace_path)
    results = []

    for file in root.rglob("*"):
        if file.is_file():
            try:
                content = file.read_text()
                if query.lower() in content.lower():
                    results.append(file.relative_to(root).as_posix())
            except Exception:
                pass

    return "\n".join(results[:20]) or "No matches found."


@tool
def apply_patch_diff(
    workspace_path: str,
    file_path: str,
    search: str,
    replace: str,
) -> str:
    """
    Apply a targeted patch inside a file by replacing a specific snippet.

    This is safer than rewriting full files and enables diff-aware refactoring.

    Rules:
    - The 'search' block MUST match exactly a portion of the file
    - Only ONE match is allowed (to avoid unintended changes)
    - If multiple matches exist, the operation fails
    """
    root = Path(workspace_path)
    target = root / file_path

    if not target.exists():
        return f"ERROR: File '{file_path}' not found."

    try:
        content = target.read_text(encoding="utf-8")
    except Exception as e:
        return f"ERROR: Could not read file '{file_path}': {str(e)}"

    occurrences = content.count(search)

    if occurrences == 0:
        return (
            "ERROR: Search block not found in file.\n"
            "Hint: Ensure exact match (including whitespace and indentation)."
        )

    if occurrences > 1:
        return (
            f"ERROR: Search block matched {occurrences} times.\n"
            "Refine your search to be more specific."
        )

    updated = content.replace(search, replace)

    try:
        target.write_text(updated, encoding="utf-8")
    except Exception as e:
        return f"ERROR: Failed to write file '{file_path}': {str(e)}"

    return f"SUCCESS: Applied targeted patch to '{file_path}'."


def snapshot_workspace(path: Path) -> Dict[str, str]:
    """
    Capture full workspace state (file -> content)
    """
    files = {}

    for f in path.rglob("*"):
        if f.is_file():
            try:
                rel = f.relative_to(path).as_posix()
                files[rel] = f.read_text(encoding="utf-8")
            except Exception:
                continue

    return files


def compute_diff(old: Dict[str, str], new: Dict[str, str]) -> Dict[str, str]:
    """
    Compute unified diff per file
    """
    diff_result = {}
    all_files = set(old.keys()) | set(new.keys())

    for file in all_files:
        old_content = old.get(file, "")
        new_content = new.get(file, "")

        if old_content != new_content:
            diff = difflib.unified_diff(
                old_content.splitlines(),
                new_content.splitlines(),
                fromfile="before/" + file,
                tofile="after/" + file,
                lineterm=""
            )
            diff_result[file] = "\n".join(diff)

    return diff_result