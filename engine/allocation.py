"""Day 9 exact two-pass allocation. Pure functions; no database or money movement.
Capacity is a trusted input from a future funding-state adapter, never from HTTP.
"""
from dataclasses import dataclass
from .money import MAX_MINOR, MoneyError, split_minor


@dataclass(frozen=True)
class Node:
    key: str
    parent: str | None
    weight_bps: int
    tie_order: int


@dataclass(frozen=True)
class Capacity:
    limit: int | None  # None = uncapped; 0 = ineligible/full
    cycle_id: str | None = None
    rent_month_id: str | None = None


@dataclass(frozen=True)
class Portion:
    origin: str
    destination: str
    amount: int
    reason: str
    cycle_id: str | None = None
    rent_month_id: str | None = None


@dataclass(frozen=True)
class Plan:
    total: int
    initial: tuple[tuple[str, int], ...]
    lines: tuple[Portion, ...]


def initial_split(total, nodes):
    nodes = tuple(nodes)
    if type(total) is not int or not 1 <= total <= MAX_MINOR:
        raise MoneyError('Invalid income amount.')
    by_key = {n.key: n for n in nodes}
    if not nodes or len(by_key) != len(nodes) or any(not isinstance(n.key, str) or not n.key for n in nodes):
        raise MoneyError('Invalid or duplicate category identity.')
    groups = {}
    for n in nodes:
        if n.parent is not None and (n.parent not in by_key or by_key[n.parent].parent is not None):
            raise MoneyError('Only a two-level category hierarchy is supported.')
        groups.setdefault(n.parent, []).append(n)
    def split(amount, group):
        return split_minor(amount, ((n.key, n.weight_bps, n.tie_order) for n in group))
    roots = groups.get(None, [])
    root_amounts = split(total, roots)
    final = {}
    for root in roots:
        children = groups.get(root.key, [])
        if children:
            final.update(split(root_amounts[root.key], children))
        else:
            final[root.key] = root_amounts[root.key]
    # Saved leaf tie order, then stable identifier (not input/database iteration order).
    return tuple(sorted(final.items(), key=lambda item: (by_key[item[0]].tie_order, item[0])))


def validate_routes(routes, leaves):
    for origin, destinations in routes.items():
        if origin is not None and origin not in leaves:
            raise MoneyError('Invalid redistribution origin.')
        if len(set(destinations)) != len(destinations) or any(d not in leaves or d == origin for d in destinations):
            raise MoneyError('Invalid or repeated redistribution destination.')
    active, visited = set(), set()
    def visit(key):
        if key in active:
            raise MoneyError('Explicit redistribution routes cannot contain cycles.')
        if key in visited:
            return
        active.add(key)
        for dest in routes.get(key, ()):
            visit(dest)
        active.remove(key)
        visited.add(key)
    for key in sorted(leaves):
        visit(key)


def allocate(total, nodes, capacities, routes, unallocated):
    """Apply direct shares first, then flat explicit/global overflow routes.
    Routes are {origin leaf or None (global): ordered destination leaves}.
    Capacities must cover all budget leaves exactly; unallocated is a separate fallback.
    No recursively invoked routes, no implicit sibling routing, no money creation.
    """
    initial = initial_split(total, nodes)
    leaves = {key for key, _ in initial}
    if not isinstance(unallocated, str) or not unallocated or unallocated in leaves or set(capacities) != leaves:
        raise MoneyError('Capacity state does not match terminal categories.')
    remaining = {}
    for key, cap in capacities.items():
        if not isinstance(cap, Capacity) or (cap.limit is not None and (type(cap.limit) is not int or cap.limit < 0)) or (cap.rent_month_id and not cap.cycle_id):
            raise MoneyError('Invalid capacity or funding attribution.')
        remaining[key] = cap.limit
    routes = {k: tuple(v) for k, v in routes.items()}
    validate_routes(routes, leaves)
    lines, overflow = [], []

    def credit(origin, dest, wanted, reason):
        cap = remaining[dest]
        accepted = wanted if cap is None else min(wanted, cap)
        if accepted:
            state = capacities[dest]
            lines.append(Portion(origin, dest, accepted, reason, state.cycle_id, state.rent_month_id))
            if cap is not None:
                remaining[dest] -= accepted
        return wanted - accepted

    for origin, amount in initial:
        cap = remaining[origin]
        rest = credit(origin, origin, amount, 'capped' if cap is not None and amount > cap else 'direct')
        if rest:
            overflow.append((origin, rest))
    for origin, rest in overflow:
        seen = {origin}
        for dest in (*routes.get(origin, ()), *routes.get(None, ())):
            if not rest:
                break
            if dest in seen:
                continue
            seen.add(dest)
            rest = credit(origin, dest, rest, 'redirect')
        if rest:
            lines.append(Portion(origin, unallocated, rest, 'unallocated'))
    plan = Plan(total, initial, tuple(lines))
    # Independently check conservation by origin, not merely the global total.
    actual = dict.fromkeys(leaves, 0)
    destinations = dict.fromkeys(leaves, 0)
    for line in plan.lines:
        if line.amount <= 0 or line.origin not in leaves or line.destination not in leaves | {unallocated}:
            raise MoneyError('Invalid allocation line.')
        actual[line.origin] += line.amount
        if line.destination in leaves:
            destinations[line.destination] += line.amount
    if actual != dict(initial) or sum(actual.values()) != total or any(capacities[k].limit is not None and v > capacities[k].limit for k, v in destinations.items()):
        raise MoneyError('Allocation conservation or capacity check failed.')
    return plan
