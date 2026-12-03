def capex(selected: list[dict]) -> float:
    return sum(float(item["cost"]) for item in selected)