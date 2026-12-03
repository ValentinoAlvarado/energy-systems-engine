def serial_link_compatible(protocol_a: str, protocol_b: str, baud_a: int,
                           baud_b: int, framing_a: str, framing_b: str) -> bool:
    return (protocol_a.upper() == protocol_b.upper()
            and baud_a == baud_b and framing_a == framing_b)