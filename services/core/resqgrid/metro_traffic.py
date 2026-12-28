"""Synthetic demand profiles and priority passage at mapped road signals."""
from dataclasses import replace
from functools import lru_cache
from heapq import heappop, heappush
from math import ceil

from .traffic import Arrival, _simulate
from .traffic_demo import DEMAND, PLAN

HORIZON = 3600
PROFILES = {
    "weekday-night": ("Weekday · overnight (02:00 IST)", .82, .9, 105),
    "weekday-morning": ("Weekday · morning peak (08:00 IST)", 1.65, 1.22, 38),
    "weekday-day": ("Weekday · midday (13:00 IST)", 1.22, 1.08, 64),
    "weekday-evening": ("Weekday · evening peak (18:00 IST)", 1.82, 1.30, 32),
    "weekend-night": ("Weekend · overnight (02:00 IST)", .87, .93, 95),
    "weekend-day": ("Weekend · midday (13:00 IST)", 1.13, 1.04, 72),
    "weekend-evening": ("Weekend · evening (18:00 IST)", 1.41, 1.17, 48),
}
DEFAULT = "weekday-day"
SPEED_KMH = {"motorway": 86, "trunk": 61, "primary": 48, "secondary": 42, "tertiary": 35, "residential": 26, "living_street": 16, "unclassified": 28, "service": 17}


def numeric_tag(tags, key, direction):
    """Read an unambiguous positive lane count or speed, with direction taking precedence."""
    raw = tags.get(f"{key}:{direction}", tags.get(key, ""))
    if key == "maxspeed" and raw.endswith(" mph"):
        value = raw.removesuffix(" mph")
        return float(value) * 1.609344 if value.isdigit() and 0 < int(value) <= 100 else None
    if key == "maxspeed":
        raw = raw.removesuffix(" km/h").removesuffix(" kph")
    return int(raw) if raw.isdigit() and 0 < int(raw) <= (160 if key == "maxspeed" else 16) else None


def edge_seconds(metres, tags, forward, profile):

    road = tags["highway"]
    family = road.removesuffix("_link")
    urban, highway, _ = PROFILES[profile][1:]
    speed = SPEED_KMH[family] * (.7 if road.endswith("_link") else 1)
    direction = "forward" if forward else "backward"
    limit = numeric_tag(tags, "maxspeed", direction)
    lanes = numeric_tag(tags, "lanes", direction)
    # A general two-way lane count applies to both directions in OSM.
    if lanes and f"lanes:{direction}" not in tags and tags.get("oneway") not in ("yes", "1", "true", "-1") and family != "motorway":
        lanes /= 2
    if limit is not None:
        speed = min(speed, limit)
    factor = highway if family in {"motorway", "trunk"} else urban
    # Narrow approaches are more sensitive to high demand. Unknown lane tags are neutral.
    if lanes is not None and lanes <= 1:
        factor += max(0, factor - 1) * .14
    effective = speed / factor
    if limit is not None:
        effective = min(effective, limit)
    return max(1, ceil(3.6 * metres / effective))


@lru_cache(maxsize=7)
def civilians(profile):
    interval = PROFILES[profile][3]
    return tuple(replace(v, vehicle_id=f"{v.vehicle_id}-{t}", enter_s=t + v.enter_s)
                 for t in range(0, HORIZON - 5, interval) for v in DEMAND if not v.emergency)


@lru_cache(maxsize=120)
def junction(profile, requests):
    arrivals = tuple(sorted((*civilians(profile), *requests), key=lambda v: (v.enter_s, v.vehicle_id)))
    return _simulate(PLAN, arrivals, HORIZON, True)


def route_schedule(routes, costs, points, mapped, profile, run_end):
    """Merge chronological signal arrivals across routes. Earlier requests keep FIFO order."""
    pending, requests, timings = [], {}, {}

    def next_signal(route_id, segment, t):
        path = routes[route_id][1]
        for i in range(segment, len(path) - 1):
            if i and path[i] in mapped and t <= run_end:
                heappush(pending, (t, route_id, i))
                return
            t += costs[path[i], path[i+1]]

    for route_id, (departure, _) in routes.items():
        timings[route_id] = []
        next_signal(route_id, 0, departure)
    while pending:
        entry, route_id, index = heappop(pending)
        path = routes[route_id][1]
        node = path[index]
        a, b = points[path[index-1]], points[node]
        movement = "north" if abs(b[0]-a[0]) > abs(b[1]-a[1]) else "east"
        request = Arrival(route_id, movement, entry, True)
        previous = requests.setdefault(node, [])
        previous.append(request)
        replay = junction(profile, tuple(previous))
        crossing = next(v["passage_s"] for v in replay["vehicles"] if v["vehicle_id"] == route_id)
        if crossing is None:
            raise ValueError("Priority passage exceeded the modeled signal horizon")
        timings[route_id].append((index, node, entry, crossing, movement))
        next_signal(route_id, index + 1, crossing + costs[node, path[index+1]])
    return timings
