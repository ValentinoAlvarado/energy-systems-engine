def all_requirements_covered(requirements: set[str], covered: set[str]) -> bool:
    return requirements.issubset(covered)