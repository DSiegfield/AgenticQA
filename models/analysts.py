from __future__ import annotations

import os
from collections import Counter
from typing import List, Literal

from pydantic import BaseModel, Field, field_validator


# ─────────────────────────────────────────────
# Base comum
# ─────────────────────────────────────────────

class CodeLocation(BaseModel):
    file: str = Field(..., description="Relative file path")
    start_line: int = Field(..., ge=1)
    end_line: int = Field(..., ge=1)


class BaseFinding(BaseModel):
    location: CodeLocation

    title: str = Field(..., description="Short summary of the issue")

    description: str = Field(..., description="What is wrong")
    impact: str = Field(..., description="Why this breaks or is dangerous")

    confidence: float = Field(..., ge=0, le=1)

    severity: Literal["low", "medium", "high", "critical"]


# ─────────────────────────────────────────────
# Tipos por agente
# ─────────────────────────────────────────────

CodeType = Literal["logic", "state", "data-flow", "invariant"]

EdgeType = Literal["boundary", "input", "collection", "numeric"]

SecurityType = Literal["auth", "injection", "data-exposure", "trust-boundary"]

ChaosType = Literal["race", "async", "state", "failure"]


# ─────────────────────────────────────────────
# Code Analyst
# ─────────────────────────────────────────────

class CodeFinding(BaseFinding):
    type: CodeType


class CodeAnalystOutput(BaseModel):
    findings: List[CodeFinding] = Field(
        ...,
        description="Top logic-related issues"
    )

    @field_validator("findings")
    @classmethod
    def limit_findings(cls, v: list) -> list:
        n = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))
        return v[:n]


# ─────────────────────────────────────────────
# Edge Case Agent
# ─────────────────────────────────────────────

class EdgeFinding(BaseFinding):
    type: EdgeType


class EdgeOutput(BaseModel):
    findings: List[EdgeFinding] = Field(
        ...,
        description="Top edge case issues"
    )

    @field_validator("findings")
    @classmethod
    def limit_findings(cls, v: list) -> list:
        n = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))
        return v[:n]


# ─────────────────────────────────────────────
# Security Agent
# ─────────────────────────────────────────────

class SecurityFinding(BaseFinding):
    type: SecurityType


class SecurityOutput(BaseModel):
    findings: List[SecurityFinding] = Field(
        ...,
        description="Top security vulnerabilities"
    )

    @field_validator("findings")
    @classmethod
    def limit_findings(cls, v: list) -> list:
        n = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))
        return v[:n]


# ─────────────────────────────────────────────
# Chaos Agent
# ─────────────────────────────────────────────

class ChaosFinding(BaseFinding):
    type: ChaosType


class ChaosOutput(BaseModel):
    findings: List[ChaosFinding] = Field(
        ...,
        description="Top chaos/runtime issues"
    )

    @field_validator("findings")
    @classmethod
    def limit_findings(cls, v: list) -> list:
        n = int(os.environ.get("NUMBER_OF_FINDINGS", "5"))
        return v[:n]


# ─────────────────────────────────────────────
# Helper: juntar tudo (útil para downstream)
# ─────────────────────────────────────────────

class UnifiedFinding(BaseModel):
    source: Literal["code", "edge", "security", "chaos"]
    type: str
    location: CodeLocation
    title: str
    severity: str
    confidence: float


def merge_all_findings(
    code: CodeAnalystOutput | None,
    edge: EdgeOutput | None,
    security: SecurityOutput | None,
    chaos: ChaosOutput | None,
) -> List[UnifiedFinding]:

    results = []

    def add(source, findings):
        if not findings:
            return
        for f in findings:
            results.append(
                UnifiedFinding(
                    source=source,
                    type=f.type,
                    location=f.location,
                    title=f.title,
                    severity=f.severity,
                    confidence=f.confidence,
                )
            )

    add("code", code.findings if code else [])
    add("edge", edge.findings if edge else [])
    add("security", security.findings if security else [])
    add("chaos", chaos.findings if chaos else [])

    return results


# ─────────────────────────────────────────────
# Helper: ranking de ficheiros problemáticos
# ─────────────────────────────────────────────

def rank_files(findings: List[UnifiedFinding]) -> List[str]:
    counter = Counter()

    for f in findings:
        counter[f.location.file] += (
            2 if f.severity in ["high", "critical"] else 1
        )

    return [file for file, _ in counter.most_common()]


# ─────────────────────────────────────────────
# Helper: escolher target_files
# ─────────────────────────────────────────────

def pick_target_files(
    code: CodeAnalystOutput | None,
    edge: EdgeOutput | None,
    security: SecurityOutput | None,
    chaos: ChaosOutput | None,
    top_k: int = 5
) -> List[str]:

    findings = merge_all_findings(code, edge, security, chaos)
    ranked = rank_files(findings)

    return ranked[:top_k]