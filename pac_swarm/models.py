"""Data contracts shared by the agents and the deterministic gates."""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any, Literal, Union

import yaml
from pydantic import BaseModel, Field, field_validator

Scalar = Union[bool, int, float, str]
FieldPath = list[str]


class SetField(BaseModel):
    path: FieldPath = Field(min_length=1, description="Keys from the document root, one per item")
    value: Scalar


class Case(BaseModel):
    """One test: start from the compliant example, change some fields, expect a verdict."""

    name: str = Field(min_length=1)
    expect: Literal["block", "allow"]
    set: list[SetField] = Field(default_factory=list)
    remove: list[FieldPath] = Field(default_factory=list)
    null: list[FieldPath] = Field(default_factory=list)  # fields that are present but hold nothing
    why: str = ""

    def slug(self) -> str:
        return re.sub(r"[^a-z0-9]+", "_", self.name.lower()).strip("_") or "case"

    def paths(self) -> list[FieldPath]:
        return [s.path for s in self.set] + self.remove + self.null

    def build(self, base: dict[str, Any]) -> dict[str, Any]:
        doc = copy.deepcopy(base)
        values = [(s.path, s.value) for s in self.set] + [(p, None) for p in self.null]
        for path, value in values:
            node = doc
            for key in path[:-1]:
                child = node.get(key)
                if not isinstance(child, dict):
                    child = node[key] = {}
                node = child
            node[path[-1]] = value
        for path in self.remove:
            node = doc
            for key in path[:-1]:
                node = node.get(key)
                if not isinstance(node, dict):
                    break
            else:
                node.pop(path[-1], None)
        return doc


class QACase(Case):
    rule: str = Field(default="", description="Rule id this case targets, e.g. KTP-1")


class Mandate(BaseModel):
    """Written by people. The agents read it and can never change it."""

    id: str
    prefix: str
    title: str
    owner: str
    statement: str
    compliant_example: dict[str, Any]
    optional_fields: list[FieldPath] = Field(default_factory=list)
    acceptance: list[Case] = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", v):
            raise ValueError("use lowercase letters, digits and dashes")
        return v

    @field_validator("prefix")
    @classmethod
    def _prefix(cls, v: str) -> str:
        if not re.fullmatch(r"[A-Z]{2,6}", v):
            raise ValueError("use 2 to 6 capital letters")
        return v

    @classmethod
    def load(cls, path: str | Path) -> "Mandate":
        return cls.model_validate(yaml.safe_load(Path(path).read_text()))

    @property
    def kind(self) -> str:
        return self.compliant_example["kind"]

    @property
    def package(self) -> str:
        return "governance." + self.id.replace("-", "_")

    def catalogue(self) -> list[FieldPath]:
        """Every field the agents may use. Anything else is treated as invented."""
        found: list[FieldPath] = []

        def walk(node: Any, path: FieldPath) -> None:
            if path:
                found.append(path)
            if isinstance(node, dict):
                for key, value in node.items():
                    walk(value, path + [str(key)])

        walk(self.compliant_example, [])
        for path in self.optional_fields:
            if path not in found:
                found.append(path)
        return found


class RuleDraft(BaseModel):
    title: str
    violation_when: str = Field(description="Plain English condition under which the resource is blocked")
    fields: list[FieldPath] = Field(min_length=1, description="Fields the rule reads")
    required_fields: list[FieldPath] = Field(
        default_factory=list, description="Fields whose absence is itself a violation"
    )
    exceptions: str = Field(default="", description="Exactly when this rule does not apply, or empty")


class SpecDraft(BaseModel):
    """What the Architect returns."""

    summary: str
    rules: list[RuleDraft] = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)


class Rule(RuleDraft):
    id: str


class Spec(BaseModel):
    summary: str
    rules: list[Rule]
    assumptions: list[str] = Field(default_factory=list)


class QADraft(BaseModel):
    """A case as QA writes it. The verdict comes last, after the reasoning."""

    set: list[SetField] = Field(default_factory=list)
    remove: list[FieldPath] = Field(default_factory=list)
    why: str = Field(default="", description="Which rule applies, and whether its exception applies")
    expect: Literal["block", "allow"]
    rule: str = Field(default="", description="For block: the rule id, e.g. KTP-1. For allow: empty")
    name: str = Field(min_length=1)

    def case(self) -> QACase:
        return QACase(**self.model_dump())


class TestPlan(BaseModel):
    """What QA returns."""

    __test__ = False
    cases: list[QADraft] = Field(min_length=1)


class RuleCheck(BaseModel):
    rule: str
    condition_met: bool = Field(description="Is violation_when true for this resource?")
    exception_applies: bool = Field(description="Does the exception of this rule apply? False if it has none")


class SecondOpinion(BaseModel):
    """QA's fresh judgement of one resource, made without seeing the test or the policy."""

    checks: list[RuleCheck] = Field(min_length=1)

    @property
    def violated(self) -> list[str]:
        return [c.rule for c in self.checks if c.condition_met and not c.exception_applies]

    @property
    def verdict(self) -> str:
        return "block" if self.violated else "allow"
