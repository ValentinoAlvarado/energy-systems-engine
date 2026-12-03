from dataclasses import dataclass

@dataclass(frozen=True)
class SelectionProblem:
    candidate_ids: tuple[str, ...]
    costs: tuple[float, ...]
    required_capabilities: frozenset[str]

    def __post_init__(self) -> None:
        if len(self.candidate_ids) != len(self.costs):
            raise ValueError("candidate_ids and costs must have equal length")
        if any(cost < 0 for cost in self.costs):
            raise ValueError("Costs must be non-negative")