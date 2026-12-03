from enum import StrEnum

class VerificationStatus(StrEnum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED_FROM_SOURCE = "VERIFIED_FROM_SOURCE"
    VERIFIED_EXPERIMENTALLY = "VERIFIED_EXPERIMENTALLY"
    MISSING = "MISSING"
    CONFLICT = "CONFLICT"

def is_usable_for_hard_constraint(status: VerificationStatus) -> bool:
    return status in {VerificationStatus.VERIFIED_FROM_SOURCE, VerificationStatus.VERIFIED_EXPERIMENTALLY}