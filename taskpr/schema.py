"""Strict model contracts. No model output can supply a command, URL or Git target."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Name = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")]
Requirement = Annotated[str, StringConstraints(pattern=r"^AC-[1-9][0-9]*$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Repo(Contract):
    path: Text
    project: Name
    slug: Name
    base: Name = "develop"
    remote: Text
    components: list[Text] = []
    keywords: list[Text] = []
    depends_on: list[Name] = []
    conventions: list[Text] = Field(default_factory=list, max_length=10)
    include: list[Text] = Field(min_length=1)
    tests: dict[Name, Annotated[list[Text], Field(min_length=1)]] = Field(min_length=1)


class Config(Contract):
    repos: dict[Name, Repo] = Field(min_length=1)
    synthetic: bool = False
    driver: Literal["kimi", "opencode"] = "kimi"
    context_chars: int = Field(default=40000, ge=2000, le=200000)
    max_rounds: int = Field(default=3, ge=1, le=5)
    test_timeout: int = Field(default=300, ge=1, le=1800)
    acceptance_field: Name | None = None


class Criterion(Contract):
    id: Requirement
    behavior: Text


class Intent(Contract):
    goal: Text
    constraints: list[Text]
    acceptance: list[Criterion] = Field(max_length=25)
    assumptions: list[Text] = Field(default_factory=list)

    questions: list[Text] = Field(default_factory=list, max_length=1)

    @field_validator("questions", mode="before")
    @classmethod
    def first_question(cls, value):
        return value[:1] if isinstance(value, list) else value


class Change(Contract):
    repo: Name
    files: list[Text] = Field(min_length=1, max_length=20)
    rationale: Text
    evidence: Text
    checks: dict[Requirement, Name] = Field(min_length=1)


class Plan(Contract):
    changes: list[Change]
    risks: list[Text]
    assumptions: list[Text] = Field(default_factory=list)
    questions: list[Text] = Field(default_factory=list)


class Edit(Contract):
    path: Text
    old: str = Field(max_length=32000)
    new: str = Field(max_length=32000)


class Edits(Contract):
    edits: list[Edit] = Field(min_length=1, max_length=35)


class Finding(Contract):
    severity: Literal["blocker", "note"]
    location: Text
    reason: Text


class Review(Contract):
    findings: list[Finding] = Field(max_length=25)


class Summary(Contract):
    overview: Text
    manual_checks: list[Text]
