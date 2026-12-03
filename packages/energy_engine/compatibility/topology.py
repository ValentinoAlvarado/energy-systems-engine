def validate_bus_members(node_ids: list[str], unique_addresses: bool = True) -> bool:
    return len(node_ids) == len(set(node_ids)) if unique_addresses else True