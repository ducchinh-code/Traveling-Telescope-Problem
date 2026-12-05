"""Solve the time-dependent telescope route as a sparse mixed-integer program."""

from bisect import bisect_left
from collections import Counter
from typing import NamedTuple

import highspy
import numpy as np


SLEW_WEIGHT = 0.01
TIME_TOLERANCE = 1e-6


class Arc(NamedTuple):
    origin: int
    destination: int
    slot: int
    slew: float
    earliest_departure: float
    latest_departure: float


class RouteSolution(NamedTuple):
    visits: tuple
    finish_times: np.ndarray
    arcs: tuple
    status: str
    objective: float
    objective_bound: float
    gap: float
    runtime: float


def _feasible_arcs(earliest, latest, exposure, slots, slews):
    end = len(exposure) - 1
    visits = [i for i in range(1, end) if earliest[i] <= latest[i] + TIME_TOLERANCE]
    arcs = [Arc(0, end, -1, 0, 0, 0)]
    for i in visits:
        arcs.append(Arc(0, i, -1, 0, 0, 0))
        arcs.append(Arc(i, end, -1, 0, earliest[i], max(earliest[i], latest[i])))
        for j in visits:
            if i == j:
                continue
            for slot in range(len(slots) - 1):
                slew = slews[i, j, slot]
                lower = max(earliest[i], slots[slot])
                upper = min(latest[i], slots[slot + 1], latest[j] - exposure[j] - slew)
                if lower <= upper + TIME_TOLERANCE:
                    arcs.append(Arc(i, j, slot, slew, lower, max(lower, upper)))
    return arcs


def _initial_route(earliest, latest, exposure, priority, cadence, groups, slots, slews):
    """Build a feasible starting route with greedy orderings and insertions."""
    end = len(exposure) - 1
    visit_nodes = {i: [i] for i in range(1, end)}
    for group in groups:
        visit_nodes[group[0]] = group
        for i in group[1:]:
            del visit_nodes[i]

    boundaries = list(slots[1:-1])

    def completion(i, origin, now, slot, previous_visit):
        slew = slews[origin, i, slot]
        finish = max(earliest[i], now + slew + exposure[i], previous_visit + cadence[i])
        return finish, slew

    best_score, best_visits, best_times = 0, [], []
    for order in (
        lambda i, finish, now: (finish, -priority[i]),
        lambda i, finish, now: ((finish - now) / max(priority[i], 1), finish),
        lambda i, finish, now: (latest[i] - finish + 2 * (finish - now), finish),
    ):
        visits = []
        times = []
        counts = dict.fromkeys(visit_nodes, 0)
        last_finish = dict.fromkeys(visit_nodes, -np.inf)
        origin, now, score = 0, 0.0, 0.0
        while True:
            slot = bisect_left(boundaries, now)
            candidates = []
            for i, nodes in visit_nodes.items():
                if counts[i] == len(nodes) or priority[i] <= 0:
                    continue
                finish, slew = completion(i, origin, now, slot, last_finish[i])
                if finish <= latest[i] + TIME_TOLERANCE:
                    candidates.append((order(i, finish, now), i, finish, slew))
            if not candidates:
                break
            _, origin, now, slew = min(candidates)
            visits.append(origin)
            times.append(now)
            counts[origin] += 1
            last_finish[origin] = now
            score += priority[origin] - SLEW_WEIGHT * slew

        if score > best_score:
            best_score, best_visits, best_times = score, visits, times

    def evaluate(visits):
        times = []
        last_finish = {}
        origin, now, score = 0, 0.0, 0.0
        for i in visits:
            when, slew = completion(i, origin, now, bisect_left(boundaries, now),
                                    last_finish.get(i, -np.inf))
            if when > latest[i] + TIME_TOLERANCE:
                return -np.inf, []
            times.append(when)
            last_finish[i] = when
            origin, now = i, when
            score += priority[i] - SLEW_WEIGHT * slew
        return score, times

    while best_visits:
        counts = Counter(best_visits)
        improved_score, improved_visits, improved_times = best_score, best_visits, best_times
        for i, nodes in visit_nodes.items():
            if counts[i] == len(nodes) or priority[i] <= 0:
                continue
            for pos in range(len(best_visits) + 1):
                visits = best_visits[:pos] + [i] + best_visits[pos:]
                score, times = evaluate(visits)
                if score > improved_score + TIME_TOLERANCE:
                    improved_score, improved_visits, improved_times = score, visits, times
        if improved_visits is best_visits:
            break
        best_score, best_visits, best_times = improved_score, improved_visits, improved_times

    # Assign repeated visits to the same ordered suffix used by the MILP.
    counts = Counter(best_visits)
    next_node = {i: len(nodes) - counts[i] for i, nodes in visit_nodes.items()}
    visits = []
    for i in best_visits:
        visits.append(visit_nodes[i][next_node[i]])
        next_node[i] += 1
    return visits, best_times


def solve_route(earliest, latest, exposure, priority, cadence, repeat_visits, slots, slews,
                *, time_limit, gap):
    """Maximize priority minus slew cost within the time windows and visit cadence."""
    size = len(exposure)
    end = size - 1
    arcs = _feasible_arcs(earliest, latest, exposure, slots, slews)
    incoming = [[] for _ in range(size)]
    outgoing = [[] for _ in range(size)]
    for a, arc in enumerate(arcs):
        outgoing[arc.origin].append(a)
        incoming[arc.destination].append(a)

    # The columns are visit flags, completion times, arc flags and arc departures.
    visit = np.arange(size)
    finish = np.arange(size, 2 * size)
    use = np.arange(2 * size, 2 * size + len(arcs))
    depart = use + len(arcs)
    costs = np.concatenate((priority, np.zeros(size), [-SLEW_WEIGHT * arc.slew for arc in arcs],
                            np.zeros(len(arcs))))
    bounds = np.concatenate((np.ones(size), np.maximum(latest, 0), np.ones(len(arcs)),
                             [arc.latest_departure for arc in arcs]))
    bounds[[visit[0], visit[end], finish[0], finish[end]]] = 0

    starts = [0]
    indices = []
    values = []
    row_lower = []
    row_upper = []

    def add_row(terms, lower=-np.inf, upper=np.inf):
        for column, coefficient in terms:
            if coefficient:
                indices.append(column)
                values.append(coefficient)
        starts.append(len(indices))
        row_lower.append(lower)
        row_upper.append(upper)

    add_row(((use[a], 1) for a in outgoing[0]), 1, 1)
    add_row(((use[a], 1) for a in incoming[end]), 1, 1)
    for i in range(1, end):
        add_row([(visit[i], -1)] + [(use[a], 1) for a in incoming[i]], 0, 0)
        add_row([(visit[i], -1)] + [(use[a], 1) for a in outgoing[i]], 0, 0)
        add_row([(finish[i], 1)] + [(depart[a], -1) for a in outgoing[i]], 0, 0)
        arrival = [(depart[a], -1) for a in incoming[i]]
        arrival.extend((use[a], -arcs[a].slew - exposure[i]) for a in incoming[i])
        add_row([(finish[i], 1)] + arrival, lower=0)
        add_row([(finish[i], 1), (visit[i], -earliest[i])], lower=0)
        add_row([(finish[i], 1), (visit[i], -latest[i])], upper=0)

    for a, arc in enumerate(arcs):
        add_row([(depart[a], 1), (use[a], -arc.earliest_departure)], lower=0)
        add_row([(depart[a], 1), (use[a], -arc.latest_departure)], upper=0)

    for group in repeat_visits:
        for previous, current in zip(group, group[1:]):
            add_row([(visit[previous], 1), (visit[current], -1)], upper=0)
            # The cadence applies only when the earlier visit is selected.
            add_row([(finish[current], 1), (finish[previous], -1),
                     (visit[previous], -cadence[current])], lower=0)

    occupied = [(visit[i], exposure[i]) for i in range(1, end)]
    occupied.extend((use[a], arc.slew) for a, arc in enumerate(arcs))
    add_row(occupied, upper=slots[-1])

    # Time ordering already excludes cycles with positive exposure or travel.
    # Rank only the zero-time links, which otherwise could form disconnected tours.
    zero_time = [a for a, arc in enumerate(arcs) if arc.origin and arc.destination != end
                 and exposure[arc.destination] + arc.slew <= TIME_TOLERANCE]
    if zero_time:
        rank = np.arange(len(costs), len(costs) + size)
        costs = np.append(costs, np.zeros(size))
        bounds = np.append(bounds, np.full(size, size - 1))
        for a in zero_time:
            i, j = arcs[a].origin, arcs[a].destination
            add_row([(rank[j], 1), (rank[i], -1), (use[a], -size)], lower=1 - size)

    model = highspy.HighsLp()
    model.num_col_ = len(costs)
    model.num_row_ = len(row_lower)
    model.sense_ = highspy.ObjSense.kMaximize
    model.col_cost_ = costs
    model.col_lower_ = np.zeros(len(costs))
    model.col_upper_ = bounds
    model.row_lower_ = np.asarray(row_lower)
    model.row_upper_ = np.asarray(row_upper)
    integrality = [highspy.HighsVarType.kContinuous] * len(costs)
    for i in (*visit, *use):
        integrality[i] = highspy.HighsVarType.kInteger
    model.integrality_ = integrality
    model.a_matrix_.format_ = highspy.MatrixFormat.kRowwise
    model.a_matrix_.start_ = np.asarray(starts, dtype=np.int32)
    model.a_matrix_.index_ = np.asarray(indices, dtype=np.int32)
    model.a_matrix_.value_ = np.asarray(values, dtype=float)

    highs = highspy.Highs()
    highs.setOptionValue("time_limit", float(time_limit))
    highs.setOptionValue("mip_rel_gap", float(gap))
    if highs.passModel(model) == highspy.HighsStatus.kError:
        raise RuntimeError("HiGHS could not load the telescope scheduling model.")

    seed = np.zeros(len(costs))
    seed_visits, seed_times = _initial_route(earliest, latest, exposure, priority, cadence,
                                            repeat_visits, slots, slews)
    arc_index = {(arc.origin, arc.destination, arc.slot): a for a, arc in enumerate(arcs)}
    route = [0, *seed_visits, end]
    seed[visit[seed_visits]] = 1
    seed[finish[seed_visits]] = seed_times
    for index, (i, j, when) in enumerate(zip(route, route[1:], [0, *seed_times])):
        slot = -1 if i == 0 or j == end else min(np.searchsorted(slots[1:], when), len(slots) - 2)
        a = arc_index.get((i, j, slot))
        if a is None:
            # Floating-point noise at a time-slot boundary can invalidate the start.
            break
        seed[use[a]] = 1
        seed[depart[a]] = when
        if zero_time:
            seed[rank[i]] = index
    else:
        highs.setSolution(len(seed), np.arange(len(seed), dtype=np.int32), seed)

    if highs.run() == highspy.HighsStatus.kError:
        raise RuntimeError("HiGHS failed while solving the telescope scheduling model.")
    solution = highs.getSolution()
    info = highs.getInfo()
    if (not solution.value_valid
            or info.primal_solution_status != highspy.SolutionStatus.kSolutionStatusFeasible):
        return None

    columns = np.asarray(solution.col_value)
    selected = {arc.origin: arc for a, arc in enumerate(arcs) if columns[use[a]] > 0.5}
    path = []
    node = 0
    while node in selected:
        arc = selected.pop(node)
        path.append(arc)
        node = arc.destination
    if node != end or selected:
        raise RuntimeError("HiGHS returned an incomplete telescope route.")
    return RouteSolution(tuple(arc.destination for arc in path[:-1]), columns[finish], tuple(path),
                         highs.modelStatusToString(highs.getModelStatus()), info.objective_function_value,
                         info.mip_dual_bound, info.mip_gap, highs.getRunTime())
