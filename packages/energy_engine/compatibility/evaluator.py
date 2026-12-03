from dataclasses import dataclass, field

@dataclass
class CompatibilityResult:
    status: str
    reasons: list[str] = field(default_factory=list)

def classify(checks: list[bool], unknown_critical_fields: list[str] | None = None) -> CompatibilityResult:
    unknown = unknown_critical_fields or []
    if not all(checks):
        return CompatibilityResult("INCOMPATIBLE", ["One or more deterministic constraints failed"])
    if unknown:
        return CompatibilityResult("NOT_VERIFIABLE", [f"Critical fields missing: {', '.join(unknown)}"])
    return CompatibilityResult("COMPATIBLE")