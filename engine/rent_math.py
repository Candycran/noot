"""Exact annual rent milestones. All amounts are integer minor units."""
from dataclasses import dataclass
from .money import MAX_MINOR


def monthly_schedule(annual):
    if type(annual) is not int or not 1 <= annual <= MAX_MINOR:
        raise ValueError('Invalid annual rent amount.')
    q, r = divmod(annual, 12)
    return tuple(q + (i < r) for i in range(12))


@dataclass(frozen=True)
class Milestone:
    planned: int
    carry_in: int
    contributions: int
    scheduled_need: int
    remaining: int
    carry_out: int


def milestone(planned, carry_in, contributions):
    if any(type(x) is not int for x in (planned, carry_in, contributions)) or planned < 0:
        raise ValueError('Invalid rent milestone state.')
    carry_out = carry_in + contributions - planned
    return Milestone(planned, carry_in, contributions, max(0, planned-carry_in), max(0,-carry_out),carry_out)
