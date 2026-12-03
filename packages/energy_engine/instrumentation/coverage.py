def uncovered_variables(required: set[str], measured_or_estimated: set[str]) -> set[str]:
    return required - measured_or_estimated