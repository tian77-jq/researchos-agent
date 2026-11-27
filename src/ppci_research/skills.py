"""Registry describes capabilities, not implemented scientific algorithms."""

from abc import ABC, abstractmethod

from pydantic import Field

from ppci_research.schemas import Record


class SkillSpec(Record):
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    inputs: list[str] = Field(min_length=1)
    outputs: list[str] = Field(min_length=1)
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    deterministic: bool
    requires_external_service: bool


class Skill(ABC):
    @abstractmethod
    def execute(self, inputs: dict) -> dict:
        pass


class SkillRegistry:
    def __init__(self, specs=()):
        self.specs = {}
        for spec in specs:
            self.register(spec)

    def register(self, spec):
        spec = SkillSpec.model_validate(spec.model_dump())
        if spec.name in self.specs:
            raise ValueError("Duplicate skill")
        self.specs[spec.name] = spec

    def get(self, name):
        return self.specs[name]
