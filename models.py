"""Pydantic models for diff-explainer."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class Category(str, Enum):
    bug_fix = "bug_fix"
    feature = "feature"
    refactor = "refactor"
    config_change = "config_change"
    dependency_update = "dependency_update"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class RiskFlag(BaseModel):
    severity: Severity
    description: str
    file: Optional[str] = None


class FileChange(BaseModel):
    path: str
    additions: int = 0
    deletions: int = 0
    summary: Optional[str] = None


class ReviewQuestion(BaseModel):
    question: str
    context: Optional[str] = None


class DiffExplanation(BaseModel):
    summary: Optional[str] = Field(None, description="2-3 sentence plain-English explanation")
    category: Optional[Category] = None
    risk_flags: List[RiskFlag] = Field(default_factory=list)
    review_checklist: List[ReviewQuestion] = Field(default_factory=list)
    files_changed: List[FileChange] = Field(default_factory=list)
