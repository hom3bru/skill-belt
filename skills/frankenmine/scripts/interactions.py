"""Paired attribution over measured subsets. Never impute the value of a missing run."""
from itertools import combinations
from math import comb, fsum
import random
from statistics import mean


def plan(parts, budget, seed, pairs=()):
    if (not parts or not all(isinstance(x, str) and x.strip() for x in parts)
            or len(parts) != len(set(parts)) or len(parts) > 32 or not 1 <= budget <= 1024):
        raise ValueError("use 1..32 unique parts and a budget of 1..1024 subsets")
    n = len(parts)
    whole = frozenset(parts)
    needed = {whole, frozenset()}
    for p in parts:
        needed.update((frozenset([p]), whole - {p}))
    targets = set()
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or any(p not in parts for p in pair):
            raise ValueError("a priority pair needs two known part IDs")
        key = frozenset(pair)
        if len(key) != 2 or key in targets:
            raise ValueError("duplicate part or priority pair")
        targets.add(key)
        # Alone and single-removal runs already supply the other three corners
        # at the empty and fully populated backgrounds.
        needed.update((key, whole - key))
    if len(needed) > budget:
        raise ValueError("budget must cover at least " + str(len(needed)) + " mandatory subsets")
    orders = []
    if 2**n <= budget:
        needed.update(frozenset(group) for size in range(2, n-1) for group in combinations(parts, size))
    else:
        # Freeze the sample size before drawing. Skipping orders based on overlap biases the sample.
        count = (budget - len(needed)) // (n - 3)
        rng = random.Random(seed)
        for _ in range(count):
            order = rng.sample(parts, n)
            orders.append(order)
            needed.update(frozenset(order[:i]) for i in range(2, n-1))
    result = dict(parts=parts, seed=seed, subsets=sorted([sorted(s) for s in needed], key=lambda s: (len(s), s)),
                orders=orders, mode="exact" if len(needed) == 2**n else "sample" if orders else "partial",
                scope="Budget counts subsets only. Also measure existing and fresh on every paired case.")

    if targets:
        result["priority_pairs"] = sorted(sorted(key) for key in targets)
    return result


def analyze(m, parts, rows, values, sign, summary, orders, case_ids):
    n = len(parts)
    extra = m.get("coalitions", [])
    if not isinstance(extra, list) or not isinstance(orders, list):
        raise ValueError("coalitions and orders must be lists")
    if n > 32 or len(extra) > 1024 or len(orders) > 1024:
        if extra or orders:
            raise ValueError("split analysis into groups of at most 32 parts and 1024 subsets or orders")
        return {}
    for row in extra:
        members = row.get("parts") if isinstance(row, dict) else None
        if (not isinstance(members, list) or any(not isinstance(p, str) or p not in parts for p in members)
                or len(set(members)) != len(members) or frozenset(members) in rows):
            raise ValueError("unknown or duplicate coalition")
        rows[frozenset(members)] = values(row.get("values"))
    all_parts = frozenset(parts)
    cases = range(len(rows[all_parts]))
    complete = len(rows) == 2**n
    paths = {p: [] for p in parts}
    for order in orders:
        if (not isinstance(order, list) or len(order) != n or not all(isinstance(x, str) for x in order)
                or frozenset(order) != all_parts):
            raise ValueError("each order must contain every part once")
        base = frozenset()
        for p in order:
            if base | {p} not in rows:
                raise ValueError("unmeasured prefix in order")
            paths[p].append(base)
            base |= {p}
    mode = "exact" if complete else "order-average" if orders else "incomplete"
    result = dict(method=mode, measured=len(rows), possible=2**n, orders=len(orders), pairs=[])
    # Bound CPU and detail on imported records, including tiny rows repeated in many orders.
    if len(cases) * (len(rows)*n*n + len(orders)*n) > 12_000_000:
        if extra or orders:
            raise ValueError("analysis too large, partition paired cases or reduce the subset budget")
        return dict(method="over-budget", measured=len(rows), possible=2**n, pairs=[])
    if complete or orders:
        result["contributions"] = {}
        for p in parts:
            if complete:
                # Fraction of permutations in which exactly this subset precedes p.
                terms = [(s, 1/(n * comb(n-1, len(s)))) for s in rows if p not in s]
            else:
                terms = [(s, 1/len(orders)) for s in paths[p]]
            result["contributions"][p] = summary([
                sign * fsum(weight * (rows[s | {p}][i] - rows[s][i]) for s, weight in terms)
                for i in cases])
    if not m["additive"]:
        return result
    for a, b in combinations(parts, 2):
        # Compare adding a with and without b, holding every other part fixed.
        pair = {a, b}
        contexts = [s for s in rows if not s & pair and s | pair in rows
                    and s | {a} in rows and s | {b} in rows]
        if not contexts:
            continue
        observed = []
        for s in contexts:
            with_both, left, right = rows[s | pair], rows[s | {a}], rows[s | {b}]
            observed.append([sign * ((with_both[i] - left[i]) - (right[i] - rows[s][i])) for i in cases])
        by_case = list(zip(*observed))
        low = min(range(len(contexts)), key=lambda j: mean(observed[j]))
        high = max(range(len(contexts)), key=lambda j: mean(observed[j]))
        result["pairs"].append(dict(parts=[a, b], contexts=len(contexts), possible=2**(n-2),
                                    weakest=dict(background=sorted(contexts[low]), delta=mean(observed[low])),
                                    strongest=dict(background=sorted(contexts[high]), delta=mean(observed[high])),
                                    reversals=[case_ids[i] for i, changes in enumerate(by_case) if min(changes) < 0 < max(changes)],
                                    delta=summary([mean(changes) for changes in by_case])))
    return result
