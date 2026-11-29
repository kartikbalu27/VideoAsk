"""Decide: turn per-look P(yes) into events.

A look is "yes" when P(yes) >= cutoff. An event is a run of yes looks; up to `max_gap` looks in a row that
are not yes (below the cut-off, failed or invalid) may sit inside a run without splitting it. The event's
start and end are the times of its first and last yes look.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class Event:
    start_s: float
    end_s: float
    peak_p_yes: float
    peak_s: float
    mean_p_yes: float
    yes_looks: int

    def as_dict(self) -> dict:
        return {k: round(v, 4) if isinstance(v, float) else v for k, v in asdict(self).items()}


def build_events(looks: list[tuple[float, float | None]], cutoff: float, max_gap: int = 1) -> list[Event]:
    """looks: [(time_s, p_yes or None)] in time order."""
    yes = [i for i, (_, p) in enumerate(looks) if p is not None and p >= cutoff]
    groups: list[list[int]] = []
    for i in yes:
        if groups and i - groups[-1][-1] <= max_gap + 1:
            groups[-1].append(i)
        else:
            groups.append([i])
    events = []
    for g in groups:
        ps = [looks[i][1] for i in g]
        peak = max(range(len(g)), key=lambda j: ps[j])
        events.append(Event(start_s=looks[g[0]][0], end_s=looks[g[-1]][0], peak_p_yes=ps[peak],
                            peak_s=looks[g[peak]][0], mean_p_yes=sum(ps) / len(ps), yes_looks=len(g)))
    return events


def event_of(t: float, events: list[Event]) -> int | None:
    """1-based number of the event a look time falls in, or None."""
    for n, e in enumerate(events, 1):
        if e.start_s <= t <= e.end_s:
            return n
    return None
