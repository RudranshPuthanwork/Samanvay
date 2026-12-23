"""The strong baseline: vehicle routing with OR-Tools (Spec 10.2, B3).

This is only used for comparison. It needs the optional ``ortools`` package and is never
part of SAMANVAY's own decisions.
"""

from samanvay.core.constants import CELL_METERS
from samanvay.core.energy import GROUND_DETOUR_FACTOR
from samanvay.core.grid import Cell, octile
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air

SCALE = 100_000  # The solver works in whole numbers
HORIZON_S = 3600
TIME_LIMIT_S = 1


def _seconds(type_id: str, a: Cell, b: Cell) -> int:
    detour = 1.0 if is_air(type_id) else GROUND_DETOUR_FACTOR
    return round(octile(a, b) * CELL_METERS * detour / STANDARD_AGENT_TYPES[type_id].speed_mps)


def solve_routes(
    starts: list[Cell],
    types: list[str],
    kits: list[int],
    entries: list[Cell],
    exits: list[Cell],
    requires: list[set[str]],
    delivers: list[bool],
    work_s: list[list[int]],
    value_now: list[float],
    value_later: list[float],
) -> list[list[int]]:
    """Which tasks each agent does and in what order, to collect the most value.

    A task left out costs its full value. A task done late costs what it loses per second,
    taken as constant over the next ten minutes.
    """
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    n, k = len(entries), len(starts)
    # Nodes: tasks, one start per agent, and one shared end that costs nothing to reach.
    manager = pywrapcp.RoutingIndexManager(n + k + 1, k, [n + v for v in range(k)], [n + k] * k)
    routing = pywrapcp.RoutingModel(manager)

    def make(vehicle: int):  # type: ignore[no-untyped-def]
        def seconds(from_index: int, to_index: int) -> int:
            a, b = manager.IndexToNode(from_index), manager.IndexToNode(to_index)
            if b >= n:
                return 0 if a >= n else work_s[vehicle][a]
            begin = starts[vehicle] if a >= n else exits[a]
            return (0 if a >= n else work_s[vehicle][a]) + _seconds(types[vehicle], begin, entries[b])

        return seconds

    callbacks = [routing.RegisterTransitCallback(make(v)) for v in range(k)]
    routing.AddDimensionWithVehicleTransits(callbacks, 0, HORIZON_S, True, "time")
    time = routing.GetDimensionOrDie("time")
    load = routing.RegisterUnaryTransitCallback(
        lambda index: int((node := manager.IndexToNode(index)) < n and delivers[node])
    )
    routing.AddDimensionWithVehicleCapacity(load, 0, [max(0, c) for c in kits], True, "kits")
    for v in range(k):
        routing.SetArcCostEvaluatorOfVehicle(callbacks[v], v)  # Breaks ties in favour of less travel
    for i in range(n):
        index = manager.NodeToIndex(i)
        able = [v for v in range(k) if requires[i] <= STANDARD_AGENT_TYPES[types[v]].capabilities]
        if able:
            routing.VehicleVar(index).SetValues([-1, *able])  # -1 stands for left out
        routing.AddDisjunction([index], max(1, round(value_now[i] * SCALE)) if able else 0)
        decay = max(0.0, value_now[i] - value_later[i]) / 600.0
        time.SetCumulVarSoftUpperBound(index, 0, round(decay * SCALE))
    search = pywrapcp.DefaultRoutingSearchParameters()
    search.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    search.time_limit.FromSeconds(TIME_LIMIT_S)
    solution = routing.SolveWithParameters(search)
    if solution is None:
        return [[] for _ in range(k)]
    routes = []
    for v in range(k):
        route, index = [], solution.Value(routing.NextVar(routing.Start(v)))
        while not routing.IsEnd(index):
            route.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))
        routes.append(route)
    return routes
