from dataclasses import dataclass, field

@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    @property
    def valid(self) -> bool:
        return not self.errors