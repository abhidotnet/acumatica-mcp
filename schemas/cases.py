"""Pydantic models for Case tools (documentation / validation helpers)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class CreateCaseArgs(BaseModel):
    subject: str = Field(description="Case subject / title")
    customer: Optional[str] = Field(None, description="Business account / customer ID")
    case_class: Optional[str] = Field(None, description="Case class ID")
    owner: Optional[str] = Field(None, description="Owner ID")
    description: Optional[str] = Field(None, description="Case description body")
    hold: Optional[bool] = Field(None, description="If true, set initial status to on-hold")


class AssignCaseArgs(BaseModel):
    case_nbr: str = Field(description="Case ID / number (CaseID)")
    owner: str = Field(description="New owner ID")


class HoldCaseArgs(BaseModel):
    case_nbr: str = Field(description="Case ID / number (CaseID)")
    hold: bool = Field(description="Whether to put the case on hold")


class AddNoteArgs(BaseModel):
    case_nbr: str = Field(description="Case ID / number (CaseID)")
    text: str = Field(description="Note body text")


class GetCaseArgs(BaseModel):
    case_nbr: str = Field(description="Case ID / number (CaseID)")


class SearchCasesArgs(BaseModel):
    status: Optional[str] = None
    owner: Optional[str] = None
    subject_contains: Optional[str] = None
    top: int = Field(default=50, ge=1, le=200)
