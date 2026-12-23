"""Monte Carlo rollouts of candidate plans (Spec 6.5.1, 6.5.2).

Every candidate faces the same 64 imagined futures. All random numbers are drawn once per
epoch, before any plan is looked at, and indexed by rollout and by what they describe (an
agent, a cell). This is the method of common random numbers: a difference between two
plans is caused by the plans, not by one of them drawing better luck. Two identical plans
come out exactly equal.

The model is simpler than the simulator on purpose: agents follow their planned path and
wait when smoke blocks it (any risky smoke, if they are out of contact), smoke growth is one
factor per rollout, radio dropouts do not change what an agent does, and unseen rubble is
ignored.
"""

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from samanvay.core.belief import BeliefState
from samanvay.core.constants import (
    AGENT_FAULT_PER_MIN,
    BASE_COORDINATES,
    BASE_PAD_RADIUS_CELLS,
    CELL_METERS,
    DELIVER_DELAY_S,
    FORESIGHT_DT_S,
    FORESIGHT_HORIZON_S,
    FORESIGHT_N_ROLLOUTS,
    GRID_HEIGHT,
    GRID_WIDTH,
    PLUME_DIFFUSION,
    PLUME_DRIFT_FRACTION,
    PLUME_EMISSION,
    PLUME_HALF_LIFE_S,
    PLUME_NO_FLY_THRESHOLD,
    PLUME_UPDATE_S,
    SMOKE_RISK_ONSET,
    TRIAGE_TAU_S,
    TRIAGE_WEIGHTS,
    URGENCY_PRIOR,
    VERIFY_DELIVER_DELAY_S,
    WIND_WALK_DEG_PER_SQRT_MIN,
)
from samanvay.core.energy import drain_rate, reserve_at
from samanvay.core.models import PriorityClass, Task, TaskType
from samanvay.core.plans import Plan
from samanvay.core.plume import smoke_loss_rate
from samanvay.core.registry import STANDARD_AGENT_TYPES, is_air, search_sensor

Floats = NDArray[np.float64]
OPEN_STATUSES = ("pending", "assigned", "executing")
TRACE_OF_SMOKE = 1e-4  # Thinner smoke than this changes nothing an agent does
_URGENCIES = tuple(TRIAGE_WEIGHTS)
_WEIGHT = np.array([TRIAGE_WEIGHTS[u] for u in _URGENCIES])
_TAU = np.array([TRIAGE_TAU_S[u] for u in _URGENCIES])


@dataclass(frozen=True)
class Outcomes:
    """Per-rollout results. Arrays are (plans, rollouts) unless noted."""

    aid: Floats
    lost: Floats
    p1_failed: Floats
    p1_fail_by_task: list[dict[str, float]]  # One entry per plan
    failure_t: Floats  # Seconds until a plan's rescues become impossible, inf if never
    loss_points: list[list[tuple[str, tuple[int, int], float]]]  # Per plan: agent, cell, share of futures


class Futures:
    """The shared random draws and smoke forecasts for one epoch."""

    def __init__(self, belief: BeliefState, agent_ids: list[str], seed: int, n: int = FORESIGHT_N_ROLLOUTS):
        self.n = n
        self.agent_ids = agent_ids
        streams = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(5)]
        survivors, battery, faults, smoke, exposure = streams
        cells = GRID_HEIGHT * GRID_WIDTH
        self.present = survivors.random((n, cells), dtype=np.float32)
        self.noticed = survivors.random((n, cells), dtype=np.float32)
        cumulative = np.cumsum([URGENCY_PRIOR[u] for u in _URGENCIES])
        cumulative[-1] = 1.0
        self.urgency = np.searchsorted(cumulative, survivors.random((n, cells), dtype=np.float32))
        shape = (len(agent_ids), n)
        cv = np.array([STANDARD_AGENT_TYPES[belief.agents[a].type].drain_cv for a in agent_ids])
        self.drain = np.exp(cv[:, None] * battery.standard_normal(shape))
        self.fault_t = faults.exponential(60.0 / AGENT_FAULT_PER_MIN, shape)
        self.exposure_limit = exposure.exponential(1.0, shape)
        self.growth = smoke.uniform(0.8, 1.2, n)
        steps = math.ceil(FORESIGHT_HORIZON_S / PLUME_UPDATE_S)
        walk = smoke.standard_normal((steps, n)) * WIND_WALK_DEG_PER_SQRT_MIN * math.sqrt(PLUME_UPDATE_S / 60.0)
        self.smoke = _spread(belief, self.growth, np.cumsum(walk, axis=0))


def _spread(belief: BeliefState, growth: Floats, turn: Floats) -> NDArray[np.float32]:
    """Smoke for every rollout and every 10 s step, as (steps + 1, n, y, x).

    The same physics as ``core.plume``, with all rollouts advanced together.
    """
    steps, n = turn.shape
    out = np.empty((steps + 1, n, GRID_HEIGHT, GRID_WIDTH), dtype=np.float32)
    out[0] = belief.known_plume.astype(np.float32)
    if not out[0].any() and belief.plume_source is None:
        out[1:] = 0.0
        return out
    fade = 0.5 ** (PLUME_UPDATE_S / PLUME_HALF_LIFE_S)
    reach = PLUME_DRIFT_FRACTION * PLUME_UPDATE_S / CELL_METERS * belief.wind_mps
    bearing = np.radians(belief.wind_deg + turn)
    shift_x, shift_y = -reach * np.sin(bearing), reach * np.cos(bearing)
    pad = math.ceil(reach) + 2
    strength = belief.plume_strength * PLUME_EMISSION * (0.5 + belief.wind_mps / 8.0)
    emission = strength * growth.astype(np.float32)[:, None, None]
    who = np.arange(n)[:, None, None]
    padded = np.zeros((n, GRID_HEIGHT + 2 * pad, GRID_WIDTH + 2 * pad), dtype=np.float32)
    out[1:] = 0.0
    for k in range(steps):
        # Only the part of the map that has smoke, or could have some after this step.
        box = _smoky_part(out[k], belief.plume_source, pad)
        if box is None:
            continue
        top, bottom, left, right = box
        padded[:, pad:-pad, pad:-pad] = out[k]
        rows = np.arange(top - 1, bottom + 1)[None, :] + pad
        cols = np.arange(left - 1, right + 1)[None, :] + pad
        # Bilinear upwind lookup, one offset per rollout.
        y0, x0 = np.floor(-shift_y[k]).astype(int), np.floor(-shift_x[k]).astype(int)
        fy = (-shift_y[k] - y0).astype(np.float32)[:, None, None]
        fx = (-shift_x[k] - x0).astype(np.float32)[:, None, None]
        near = np.concatenate([rows + y0[:, None], (rows + y0[:, None])[:, -1:] + 1], axis=1)[:, :, None]
        beside = np.concatenate([cols + x0[:, None], (cols + x0[:, None])[:, -1:] + 1], axis=1)[:, None, :]
        found = padded[who, near, beside]
        across_x = (1 - fx) * found[:, :, :-1] + fx * found[:, :, 1:]
        ring = (1 - fy) * across_x[:, :-1] + fy * across_x[:, 1:]
        if top == 0:
            ring[:, 0] = 0.0
        if bottom == GRID_HEIGHT:
            ring[:, -1] = 0.0
        if left == 0:
            ring[:, :, 0] = 0.0
        if right == GRID_WIDTH:
            ring[:, :, -1] = 0.0
        # Neighbour average with weights 1 (sides) and 0.5 (corners).
        across = 0.5 * (ring[:, :, :-2] + ring[:, :, 2:]) + ring[:, :, 1:-1]
        level = ring[:, 1:-1, :-2] + ring[:, 1:-1, 2:]
        spread = (across[:, :-2] + across[:, 2:] + level) / 6.0
        field = ((1.0 - PLUME_DIFFUSION) * ring[:, 1:-1, 1:-1] + PLUME_DIFFUSION * spread) * fade
        if belief.plume_source is not None:
            sx, sy = belief.plume_source[0] - left, belief.plume_source[1] - top
            field[:, max(0, sy - 2) : sy + 3, max(0, sx - 2) : sx + 3] += 0.2 * emission
            field[:, max(0, sy - 1) : sy + 2, max(0, sx - 1) : sx + 2] += 0.4 * emission
        field[field < TRACE_OF_SMOKE] = 0.0
        out[k + 1, :, top:bottom, left:right] = np.minimum(field, 1.0)
    return out


def _smoky_part(
    smoke: NDArray[np.float32], source: tuple[int, int] | None, margin: int
) -> tuple[int, int, int, int] | None:
    """Rows and columns the smoke can reach in one step, over all rollouts."""
    seen = smoke.max(axis=0) > 0.0
    if source is not None:
        seen[max(0, source[1] - 2) : source[1] + 3, max(0, source[0] - 2) : source[0] + 3] = True
    ys, xs = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    if ys.size == 0:
        return None
    return (
        max(0, int(ys[0]) - margin),
        min(GRID_HEIGHT, int(ys[-1]) + 1 + margin),
        max(0, int(xs[0]) - margin),
        min(GRID_WIDTH, int(xs[-1]) + 1 + margin),
    )


def _finds(task: Task, belief: BeliefState, futures: Futures) -> tuple[Floats, float]:
    """People this task would lead to aid for, as (rollouts, urgency), and the further delay."""
    n = futures.n
    counts = np.zeros((n, len(_URGENCIES)))
    if task.type == TaskType.SEARCH:
        sensor = search_sensor((a.type for a in belief.agents.values()), task.low_pass)
        index = np.array([y * GRID_WIDTH + x for x, y in task.cells])
        prior = belief.search_prior.ravel()[index]
        found = (futures.present[:, index] < prior) & (futures.noticed[:, index] < sensor.p_detect)
        for u in range(len(_URGENCIES)):
            counts[:, u] = (found & (futures.urgency[:, index] == u)).sum(axis=1)
        return counts, VERIFY_DELIVER_DELAY_S
    cell = task.location[1] * GRID_WIDTH + task.location[0]
    real = futures.present[:, cell] < task.value_model.p_real
    if task.type == TaskType.DELIVER:
        counts[:, _URGENCIES.index(task.value_model.urgency)] = real
        return counts, 0.0
    counts[np.arange(n), futures.urgency[:, cell]] = real
    return counts, DELIVER_DELAY_S


def simulate(belief: BeliefState, plans: list[Plan], futures: Futures) -> Outcomes:
    """Run every plan through every future. Agents missing from a plan stay where they are."""
    dt, steps, t0 = FORESIGHT_DT_S, int(FORESIGHT_HORIZON_S / FORESIGHT_DT_S), belief.t
    ids, n, n_plans, n_agents = futures.agent_ids, futures.n, len(plans), len(futures.agent_ids)
    shape = (n_plans, n_agents)
    xs = np.zeros((*shape, steps + 1), dtype=np.int64)
    ys = np.zeros_like(xs)
    used = np.zeros((*shape, steps + 1))
    reserve = np.zeros_like(used)
    homing = np.zeros((*shape, steps + 1), dtype=bool)
    for p, plan in enumerate(plans):
        for a, aid in enumerate(ids):
            agent = belief.agents[aid]
            schedule = plan.schedules.get(aid)
            if schedule is None:
                xs[p, a], ys[p, a] = agent.pos
                homing[p, a] = True
                continue
            x, y, charge = schedule.trace(t0, dt, steps)
            xs[p, a], ys[p, a], used[p, a] = np.rint(x), np.rint(y), charge
            at = t0 + dt * np.arange(steps + 1)
            for start, stop in schedule.homing:
                homing[p, a] |= (at >= start) & (at <= stop)
            reserve[p, a] = [
                reserve_at(agent.type, (int(cx), int(cy)), 0, belief.wind_deg, belief.wind_mps)
                for cx, cy in zip(xs[p, a], ys[p, a])
            ]
    away = np.maximum(abs(xs - BASE_COORDINATES[0]), abs(ys - BASE_COORDINATES[1])) > BASE_PAD_RADIUS_CELLS

    air = np.array([is_air(belief.agents[a].type) for a in ids])[None, :, None]
    hover = np.array([drain_rate(belief.agents[a].type, 0, moving=False) for a in ids])[None, :, None]
    alive_type = np.array([belief.agents[a].status not in ("lost", "failed") for a in ids])[None, :, None]
    # The onboard rule: out of contact, an agent takes no smoke risk at all.
    limit = np.array([PLUME_NO_FLY_THRESHOLD if belief.agents[a].connected else SMOKE_RISK_ONSET for a in ids])[
        None, :, None
    ]
    battery = np.broadcast_to(np.array([belief.agents[a].battery for a in ids])[None, :, None], (*shape, n)).copy()
    at_step = np.zeros((*shape, n), dtype=np.int64)
    exposure = np.zeros((*shape, n))
    lost = np.zeros((*shape, n), dtype=bool)
    stopped = np.broadcast_to(~alive_type, (*shape, n)).copy()
    stop_t = np.where(stopped, 0.0, np.inf)

    pi, ai, ni = np.ix_(range(n_plans), range(n_agents), range(n))
    jobs = [
        (p, a, tid, schedule.done_t[tid])
        for p, plan in enumerate(plans)
        for a, aid in enumerate(ids)
        if (schedule := plan.schedules.get(aid)) is not None
        for tid in schedule.done_t
    ]
    job_p = np.array([j[0] for j in jobs], dtype=np.int64)
    job_a = np.array([j[1] for j in jobs], dtype=np.int64)
    job_step = np.array([math.ceil((j[3] - t0) / dt) for j in jobs], dtype=np.int64)
    done_at = np.full((len(jobs), n), np.inf)

    for k in range(steps):
        smoke = futures.smoke[min(int(k * dt / PLUME_UPDATE_S), futures.smoke.shape[0] - 1)]
        nxt = np.minimum(at_step + 1, steps)
        here = smoke[ni, ys[pi, ai, at_step], xs[pi, ai, at_step]]
        ahead = smoke[ni, ys[pi, ai, nxt], xs[pi, ai, nxt]]
        waits = air & (ahead >= limit) & (ahead >= here)
        out = away[pi, ai, at_step]
        active = ~stopped & ~lost
        go = active & ~waits
        change = used[pi, ai, nxt] - used[pi, ai, at_step]
        spent = np.where(change > 0.0, change * futures.drain[None], change)
        spent = np.where(waits & out, hover * dt * futures.drain[None], spent)
        battery = np.where(active, np.minimum(1.0, battery - spent), battery)
        exposure += np.where(active & air & out, smoke_loss_rate(here) * dt, 0.0)
        at_step = np.where(go, nxt, at_step)
        now_lost = active & away[pi, ai, at_step] & ((exposure >= futures.exposure_limit[None]) | (battery <= 0.0))
        lost |= now_lost
        gives_up = active & (
            (away[pi, ai, at_step] & ~homing[pi, ai, at_step] & (battery <= reserve[pi, ai, at_step]))
            | ((k + 1) * dt >= futures.fault_t[None])
        )
        stopped |= gives_up
        stop_t = np.where((now_lost | gives_up) & np.isinf(stop_t), (k + 1) * dt, stop_t)
        if len(jobs):
            reached = (at_step[job_p, job_a] >= job_step[:, None]) & ~(lost | stopped)[job_p, job_a]
            done_at = np.where(reached & np.isinf(done_at), (k + 1) * dt, done_at)
    if len(jobs):
        # Work that ends past the horizon still counts if the agent is on its way to it.
        late = steps * dt + (job_step[:, None] - at_step[job_p, job_a]) * dt
        going = ~(lost | stopped)[job_p, job_a] & (job_step[:, None] > steps)
        done_at = np.where(np.isinf(done_at) & going, late, done_at)

    loss_points: list[list[tuple[str, tuple[int, int], float]]] = [[] for _ in plans]
    where = Counter(
        (int(p), int(a), int(xs[p, a, at_step[p, a, i]]), int(ys[p, a, at_step[p, a, i]]))
        for p, a, i in np.argwhere(lost)
    )
    for (plan_i, agent_i, cell_x, cell_y), times in where.items():
        loss_points[plan_i].append((ids[agent_i], (cell_x, cell_y), times / n))

    aid_total = np.zeros((n_plans, n))
    p1_failed = np.zeros((n_plans, n), dtype=bool)
    finds = {tid: _finds(belief.tasks[tid], belief, futures) for tid in {j[2] for j in jobs}}
    finish: dict[tuple[int, str], Floats] = {}
    owner: dict[tuple[int, str], int] = {}
    for j, (p, a, tid, _) in enumerate(jobs):
        counts, delay = finds[tid]
        when = np.where(np.isfinite(done_at[j]), t0 + done_at[j] + delay, np.inf)[:, None]
        aid_total[p] += (counts * _WEIGHT * np.exp(-when / _TAU)).sum(axis=1)
        finish[p, tid] = done_at[j]
        owner[p, tid] = a
    failure_t = np.full((n_plans, n), np.inf)
    by_task: list[dict[str, float]] = [{} for _ in plans]
    for task in belief.tasks.values():
        if task.priority_class != PriorityClass.P1 or task.status.value not in OPEN_STATUSES:
            continue
        deadline = task.created_t + TRIAGE_TAU_S[task.value_model.urgency] - t0
        for p in range(n_plans):
            failed = finish.get((p, task.id), np.full(n, np.inf)) > deadline
            p1_failed[p] |= failed
            by_task[p][task.id] = float(failed.mean())
            gone = stop_t[p, owner[p, task.id]] if (p, task.id) in owner else np.zeros(n)
            when = np.where(failed, np.minimum(gone, max(0.0, deadline)), np.inf)
            failure_t[p] = np.minimum(failure_t[p], when)
    return Outcomes(aid_total, lost.any(axis=1).astype(float), p1_failed.astype(float), by_task, failure_t, loss_points)
