from __future__ import annotations
from typing import Optional
from pydantic import BaseModel

LANGUAGE_MAP = {
    ".py": "python", ".js": "javascript", ".ts": "typescript",
    ".jsx": "javascript", ".tsx": "typescript", ".json": "json",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".md": "markdown",
}


class FileContext(BaseModel):
    path: str
    content: str
    language: str = ""
    truncated: bool = False
    error: Optional[str] = None

    def format_for_local_llm(self) -> str:
        """Optimized for small code models (Qwen2.5 Coder, DeepSeek Coder, etc.)"""
        lang  = self.language or ""
        attrs = f'path="{self.path}"'
        if self.truncated:
            attrs += ' truncated="true"'
        if self.error:
            return f'<file {attrs}>\nERROR: {self.error}\n</file>'
        return f'<file {attrs}>\n```{lang}\n{self.content}\n```\n</file>'

    def format_for_frontier_llm(self) -> str:
        """Optimized for frontier models (Claude, GPT-4o, Gemini, etc.)"""
        meta = f"[{self.language}]" if self.language else ""
        trunc = " • truncated" if self.truncated else ""
        if self.error:
            return (
                f"<file path=\"{self.path}\">\n"
                f"  <error>{self.error}</error>\n"
                f"</file>"
            )
        return (
            f"<file path=\"{self.path}\"{f' language={self.language}' if self.language else ''}{' truncated=true' if self.truncated else ''}>\n"
            f"{self.content}\n"
            f"</file>"
        )


class CodebaseContext(BaseModel):
    files: list[FileContext] = []
    tree: str = ""
    focused: bool = False

    def format_for_local_llm(self) -> str:
        """
        For Qwen2.5 Coder, DeepSeek Coder, etc.
        - XML delimiters so the model never confuses structure with code
        - Code fences with language tag inside — small code models rely heavily on these
        - Explicit <note> when focused so the model doesn't hallucinate missing files
        """
        parts = []
        if self.tree:
            parts.append(f"<project_tree>\n{self.tree}\n</project_tree>")
        if self.focused:
            parts.append(
                "<note>Focused scan — only files relevant to the current errors are shown. "
                "Other files exist but are omitted to save context.</note>"
            )
        parts.extend(f.format_for_local_llm() for f in self.files)
        return "\n\n".join(parts)

    def format_for_frontier_llm(self) -> str:
        """
        For Claude, GPT-4o, Gemini, etc.
        - Clean XML, no code fences needed — frontier models don't need the hint
        - Richer metadata in attributes (language, truncated)
        - Minimal noise, maximum signal
        """
        parts = []
        if self.tree:
            parts.append(f"<project_tree>\n{self.tree}\n</project_tree>")
        if self.focused:
            parts.append(
                "<context>Focused scan. "
                f"Showing {len(self.files)} file(s) relevant to current errors.</context>"
            )
        parts.extend(f.format_for_frontier_llm() for f in self.files)
        return "\n\n".join(parts)