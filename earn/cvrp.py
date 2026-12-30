"""Capacitated vehicle routing solver (standard library only).
Clarke-Wright start, then ruin-and-recreate with simulated annealing. Distances are
Euclidean rounded to 2 decimals per leg, matching the NEAR route jobs."""
import math, random, time

def matrix(coords):
    return [[round(math.dist(a, b), 2) for b in coords] for a in coords]

def length(routes, d):
    return round(sum(d[a][b] for r in routes if r for a, b in zip([0] + r, r + [0])), 2)

def check(routes, demand, capacity):
    """Every customer exactly once and no vehicle over capacity."""
    seen = sorted(c for r in routes for c in r)
    return seen == list(range(1, len(demand))) and all(sum(demand[c] for c in r) <= capacity for r in routes)

def savings(d, demand, capacity):
    routes = {i: [i] for i in range(1, len(demand))}
    home = {i: i for i in routes}
    pairs = sorted(((d[0][i] + d[0][j] - d[i][j], i, j) for i in routes for j in routes if i < j), reverse=True)
    for gain, i, j in pairs:
        a, b = home[i], home[j]
        if gain <= 0 or a == b or sum(demand[c] for c in routes[a] + routes[b]) > capacity:
            continue
        x, y = routes[a], routes[b]
        if i not in (x[0], x[-1]) or j not in (y[0], y[-1]):
            continue
        routes[a] = (x if x[-1] == i else x[::-1]) + (y if y[0] == j else y[::-1])
        for c in routes.pop(b):
            home[c] = a
    return list(routes.values())

def two_opt(route, d):
    improved = True
    while improved:
        improved = False
        path = [0] + route + [0]
        for i in range(1, len(path) - 2):
            for j in range(i + 1, len(path) - 1):
                if d[path[i - 1]][path[j]] + d[path[i]][path[j + 1]] < d[path[i - 1]][path[i]] + d[path[j]][path[j + 1]] - 1e-9:
                    path[i:j + 1] = path[i:j + 1][::-1]
                    improved = True
        route = path[1:-1]
    return route

def recreate(routes, removed, d, demand, capacity, rng):
    order = rng.choice(("random", "demand", "far", "near"))
    rng.shuffle(removed)
    if order == "demand":
        removed.sort(key=lambda c: -demand[c])
    elif order == "far":
        removed.sort(key=lambda c: -d[0][c])
    elif order == "near":
        removed.sort(key=lambda c: d[0][c])
    loads = [sum(demand[c] for c in r) for r in routes]
    for c in removed:
        best, spot = 2 * d[0][c], None  # cost of a new vehicle
        for k, r in enumerate(routes):
            if loads[k] + demand[c] > capacity:
                continue
            prev = 0
            for pos, nxt in enumerate(r + [0]):
                extra = d[prev][c] + d[c][nxt] - d[prev][nxt]
                if extra < best and rng.random() > 0.01:  # "blink" for variety
                    best, spot = extra, (k, pos)
                prev = nxt
        if spot is None:
            routes.append([c])
            loads.append(demand[c])
        else:
            routes[spot[0]].insert(spot[1], c)
            loads[spot[0]] += demand[c]
    return routes

def solve(coords, demand, capacity, seconds=60, seed=1):
    if any(q > capacity for q in demand):
        raise ValueError("a customer exceeds vehicle capacity")
    d, n, rng = matrix(coords), len(coords) - 1, random.Random(seed)
    near = {i: sorted(range(1, n + 1), key=lambda j: d[i][j]) for i in range(1, n + 1)}
    current = [two_opt(r, d) for r in savings(d, demand, capacity)]
    cost = length(current, d)
    best, best_cost = [r[:] for r in current], cost
    start, t0, t1 = time.monotonic(), cost / n * 0.5, cost / n * 0.005
    while (elapsed := time.monotonic() - start) < seconds:
        temp = t0 * (t1 / t0) ** (elapsed / seconds)
        for _ in range(50):
            gone, touched, count = set(), set(), rng.randint(4, max(5, min(30, n // 3)))
            where = {c: k for k, r in enumerate(current) for c in r}
            for c in near[rng.randint(1, n)]:
                if len(gone) >= count:
                    break
                k = where[c]
                if c in gone or k in touched:
                    continue
                touched.add(k)  # remove a short string of stops around c
                r = current[k]
                size = rng.randint(1, min(10, len(r)))
                first = max(0, min(r.index(c) - rng.randrange(size), len(r) - size))
                gone.update(r[first:first + size])
            trial = [[c for c in r if c not in gone] for r in current]
            trial = recreate([r for r in trial if r], list(gone), d, demand, capacity, rng)
            trial_cost = length(trial, d)
            if trial_cost < cost - temp * math.log(rng.random() or 1e-12):
                current, cost = trial, trial_cost
                if cost < best_cost - 1e-9:
                    best, best_cost = [r[:] for r in current], cost
    best = [two_opt(r, d) for r in best]
    return best, length(best, d)
