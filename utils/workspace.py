from __future__ import annotations

import difflib
import shutil
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from langchain_core.tools import tool
from models.codebase_context import CodebaseContext, FileContext, LANGUAGE_MAP

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────

EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "__pycache__",
    "node_modules", ".mypy_cache", ".pytest_cache", "dist", "build",
}
EXCLUDED_FILES = {
    ".env", "Dockerfile", "docker-compose.yml",
    "podman-compose.yml", "test_arena.py",
}
ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".json", ".yaml", ".yml", ".toml", ".md",
}

MAX_FILE_SIZE = 12_000
PREVIEW_LINES = 80


# ─────────────────────────────────────────────
# Workspace Creation
# ─────────────────────────────────────────────

def create_workspace(
    source_path: Path,
    workspaces_root: Path,
    prefix: str = "ws",
    overwrite: bool = True,
) -> Path:
    source_path = Path(source_path).resolve()
    workspaces_root = Path(workspaces_root).resolve()

    if not source_path.exists():
        raise FileNotFoundError(f"Source path not found: {source_path}")

    workspaces_root.mkdir(parents=True, exist_ok=True)

    existing = sorted(
        p for p in workspaces_root.iterdir()
        if p.is_dir() and p.name.startswith(f"{prefix}_")
    )

    if existing:
        latest = existing[-1]

        if overwrite:
            shutil.rmtree(latest)
            latest.mkdir()
            _copy_filtered(source_path, latest)
            return latest

        if any(latest.iterdir()):
            return latest

    # 🆕 cria novo workspace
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
# Codebase Inspection
# ─────────────────────────────────────────────

def _build_tree(workspace_path: Path) -> str:
    lines = []
    for path in sorted(workspace_path.rglob("*")):
        rel    = path.relative_to(workspace_path)
        indent = "  " * (len(rel.parts) - 1)
        if path.is_dir():
            lines.append(f"{indent}📁 {path.name}/")
        else:
            lines.append(f"{indent}📄 {path.name}")
    return "\n".join(lines)

def _build_focused_tree(focus_files: List[str]) -> str:
    """Build a minimal tree showing only the focused files, preserving folder structure."""
    lines = []
    seen_dirs: set[str] = set()

    for rel_path in sorted(focus_files):
        parts = Path(rel_path).parts
        # Print each parent directory once
        for depth in range(1, len(parts)):
            dir_path = "/".join(parts[:depth])
            if dir_path not in seen_dirs:
                indent = "  " * (depth - 1)
                lines.append(f"{indent}📁 {parts[depth - 1]}/")
                seen_dirs.add(dir_path)
        # Print the file
        indent = "  " * (len(parts) - 1)
        lines.append(f"{indent}📄 {parts[-1]}")

    return "\n".join(lines)


def read_codebase(
    workspace_path: str | Path,
    focus_files: Optional[List[str]] = None,
    preview_only: bool = True,
) -> CodebaseContext:
    _root = Path(workspace_path)
    if not _root.exists():
        return CodebaseContext()

    file_contexts: list[FileContext] = []

    for file in sorted(_root.rglob("*")):
        if not file.is_file():
            continue
        rel_path = file.relative_to(_root).as_posix()
        if focus_files and rel_path not in focus_files:
            continue
        if _should_skip(file):
            continue
        try:
            raw       = file.read_text(encoding="utf-8")
            truncated = len(raw) > MAX_FILE_SIZE
            content   = raw[:MAX_FILE_SIZE] if truncated else raw
            if preview_only:
                content = "\n".join(content.splitlines()[:PREVIEW_LINES])
            file_contexts.append(FileContext(
                path=rel_path,
                content=content,
                language=LANGUAGE_MAP.get(file.suffix.lower(), ""),
                truncated=truncated,
            ))
        except Exception as e:
            file_contexts.append(FileContext(
                path=rel_path,
                content="",
                error=str(e),
            ))

    tree = _build_focused_tree(focus_files) if focus_files else _build_tree(_root)
    return CodebaseContext(files=file_contexts, tree=tree, focused=bool(focus_files))

# ─────────────────────────────────────────────
# Patch Application
# ─────────────────────────────────────────────

@tool
def apply_patch(workspace_path: str, modified_files: Dict[str, str]) -> str:
    """Applies file-level patches to the workspace. Send FULL file contents."""

    print("apply_patch CALLED")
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


@tool
def read_file(workspace_path: str, file_path: str) -> str:
    """Reads the full content of a single file from the workspace."""
    print("read_file CALLED")
    root   = Path(workspace_path)
    target = root / file_path

    if not target.exists():
        return f"Error: File '{file_path}' not found."
    if not target.is_file():
        return f"Error: '{file_path}' is not a file."
    if _should_skip(target):
        return f"Error: '{file_path}' is excluded from the workspace."

    try:
        return f"## FILE: {file_path}\n{target.read_text(encoding='utf-8')}"
    except Exception as e:
        return f"Error reading file '{file_path}': {str(e)}"



@tool
def search_code(workspace_path: str, query: str) -> str:
    """Searches the codebase for files containing the query string. Returns matching file paths."""
    root    = Path(workspace_path)
    results = []
    for file in root.rglob("*"):
        if not file.is_file() or _should_skip(file):
            continue
        try:
            if query.lower() in file.read_text(encoding="utf-8").lower():
                results.append(file.relative_to(root).as_posix())
        except Exception:
            pass
    return "\n".join(results[:20]) or "No matches found."


@tool
def apply_patch_diff(workspace_path: str, file_path: str, search: str, replace: str) -> str:
    """Apply a targeted patch inside a file by replacing a specific snippet."""
    root   = Path(workspace_path)
    target = root / file_path
    if not target.exists():
        return f"ERROR: File '{file_path}' not found."
    try:
        content = target.read_text(encoding="utf-8")
    except Exception as e:
        return f"ERROR: Could not read file '{file_path}': {str(e)}"
    occurrences = content.count(search)
    if occurrences == 0:
        return "ERROR: Search block not found in file.\nHint: Ensure exact match (including whitespace and indentation)."
    if occurrences > 1:
        return f"ERROR: Search block matched {occurrences} times.\nRefine your search to be more specific."
    updated = content.replace(search, replace)
    try:
        target.write_text(updated, encoding="utf-8")
    except Exception as e:
        return f"ERROR: Failed to write file '{file_path}': {str(e)}"
    return f"SUCCESS: Applied targeted patch to '{file_path}'."


# ─────────────────────────────────────────────
# Snapshot / Diff
# ─────────────────────────────────────────────

def snapshot_workspace(path: Path) -> Dict[str, str]:
    files = {}
    for f in path.rglob("*"):
        if f.is_file():
            try:
                rel         = f.relative_to(path).as_posix()
                files[rel]  = f.read_text(encoding="utf-8")
            except Exception:
                continue
    return files


def compute_diff(old: Dict[str, str], new: Dict[str, str]) -> Dict[str, str]:
    diff_result = {}
    for file in set(old.keys()) | set(new.keys()):
        # Skip excluded files and anything inside excluded directories
        if file in EXCLUDED_FILES:
            continue
        if any(part in EXCLUDED_DIRS for part in Path(file).parts):
            continue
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


def extract_relevant_files_from_errors(errors: str) -> List[str]:
    import re
    matches = re.findall(r'File "(.+?)"', errors or "")
    return list({m.split("/")[-1] for m in matches if "/" in m})