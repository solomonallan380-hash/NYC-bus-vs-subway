"""
make_sample_gtfs.py
-------------------
Generates a SMALL, SYNTHETIC GTFS feed used ONLY for offline/demo runs of the
analysis notebook. It is NOT real MTA data. It mirrors the real GTFS schema
(stops/routes/trips/stop_times/calendar) and encodes a realistic NYC-style
corridor so the analysis code can be exercised end-to-end without network.

The real notebook run (DATA_MODE="live") downloads the actual current MTA feed.

Scenario encoded in this fixture (deliberately realistic, not random):
  Corridor: a north->south run ending at "34 St-Penn Station".
  - A SUBWAY route (route_type=1): fast in-vehicle by day, but at late night
    it runs a slower "local" pattern AND headways stretch out.
  - A LOCAL BUS route (route_type=3): slower in-vehicle but steadier headways.
  Plus two DECOY routes that touch only one end of the corridor, so the
  corridor-discovery step in the notebook has to actually filter.

Expected emergent result (computed by the notebook, not hard-coded there):
  subway wins by day; late at night the bus can beat it.
"""
import csv, os, math

OUT = os.path.join(os.path.dirname(__file__), "data_sample")
os.makedirs(OUT, exist_ok=True)

# ---- corridor geometry: 6 anchor points heading south toward Penn ----
# (lat, lon, human name). Roughly spaced ~0.8 km apart down ~7th Ave.
ANCHORS = [
    (40.7811, -73.9776, "72 St area"),
    (40.7737, -73.9819, "59 St-Columbus Circle area"),
    (40.7660, -73.9830, "50 St area"),
    (40.7580, -73.9855, "Times Sq-42 St area"),
    (40.7527, -73.9882, "34 St-Herald Sq area"),
    (40.7506, -73.9910, "34 St-Penn Station"),
]

def offset(lat, lon, dlat=0.0003, dlon=0.0003):
    """A bus stop sits a few meters off the subway entrance at the same anchor."""
    return (lat + dlat, lon + dlon)

# ---- stops ----
# subway corridor stops S1..S6, bus corridor stops B1..B6 (slightly offset),
# plus decoy stops for the two decoy routes.
stops = []
for i, (lat, lon, name) in enumerate(ANCHORS, start=1):
    stops.append({"stop_id": f"S{i}", "stop_name": name, "stop_lat": lat, "stop_lon": lon})
for i, (lat, lon, name) in enumerate(ANCHORS, start=1):
    blat, blon = offset(lat, lon)
    stops.append({"stop_id": f"B{i}", "stop_name": name, "stop_lat": blat, "stop_lon": blon})
# decoy crosstown bus stops (only near the Times Sq anchor, runs east-west)
stops.append({"stop_id": "X1", "stop_name": "Times Sq (crosstown)", "stop_lat": 40.7585, "stop_lon": -73.9840})
stops.append({"stop_id": "X2", "stop_name": "5 Av (crosstown)",      "stop_lat": 40.7585, "stop_lon": -73.9780})
# decoy subway stops (only near origin, runs a different direction)
stops.append({"stop_id": "Q1", "stop_name": "72 St area (other line)", "stop_lat": 40.7811, "stop_lon": -73.9700})
stops.append({"stop_id": "Q2", "stop_name": "elsewhere",               "stop_lat": 40.7900, "stop_lon": -73.9600})

# ---- routes ----
routes = [
    {"route_id": "SUB1", "route_short_name": "1", "route_long_name": "7 Av Local (corridor)", "route_type": 1},
    {"route_id": "BUSL", "route_short_name": "M-Local", "route_long_name": "7 Av Local Bus (corridor)", "route_type": 3},
    {"route_id": "XBUS", "route_short_name": "M-Cross", "route_long_name": "42 St Crosstown (decoy)", "route_type": 3},
    {"route_id": "SUB2", "route_short_name": "Q", "route_long_name": "Other Line (decoy)", "route_type": 1},
]

calendar = [{"service_id": "WKD", "monday": 1, "tuesday": 1, "wednesday": 1,
             "thursday": 1, "friday": 1, "saturday": 0, "sunday": 0,
             "start_date": "20240101", "end_date": "20241231"}]

# ---- time-band model (the realism lives here) ----
# headway in minutes by hour-of-day band, and in-vehicle run time (min) across
# the whole 6-stop corridor.
def subway_profile(hour):
    if 7 <= hour < 10 or 16 <= hour < 20:   # rush
        return dict(headway=4, runtime=12)
    if 10 <= hour < 16:                      # midday
        return dict(headway=10, runtime=12)
    if 20 <= hour < 24:                      # evening
        return dict(headway=14, runtime=13)
    return dict(headway=24, runtime=20)      # late night: local pattern + sparse

def bus_profile(hour):
    if 7 <= hour < 10 or 16 <= hour < 20:
        return dict(headway=8, runtime=16)
    if 10 <= hour < 16:
        return dict(headway=12, runtime=16)
    if 20 <= hour < 24:
        return dict(headway=12, runtime=16)
    return dict(headway=18, runtime=16)      # bus steadier overnight

def gen_corridor_trips(route_id, stop_prefix, profile_fn, trip_counter):
    """Emit trips + stop_times for one corridor route across a full service day."""
    trips, stop_times = [], []
    for hour in range(24):
        prof = profile_fn(hour)
        headway, runtime = prof["headway"], prof["runtime"]
        minute = 0
        while minute < 60:
            start_sec = hour * 3600 + minute * 60
            tid = f"{route_id}_{trip_counter[0]:05d}"
            trip_counter[0] += 1
            trips.append({"route_id": route_id, "service_id": "WKD", "trip_id": tid,
                          "trip_headsign": "34 St-Penn Station", "direction_id": 1})
            # 6 stops, evenly spaced in time across `runtime` minutes
            for seq in range(1, 7):
                t = start_sec + int((seq - 1) / 5 * runtime * 60)
                hh, rem = divmod(t, 3600)
                mm, ss = divmod(rem, 60)
                clock = f"{hh:02d}:{mm:02d}:{ss:02d}"  # GTFS allows hh>=24
                stop_times.append({"trip_id": tid, "arrival_time": clock,
                                   "departure_time": clock, "stop_id": f"{stop_prefix}{seq}",
                                   "stop_sequence": seq})
            minute += headway
    return trips, stop_times

trips, stop_times = [], []
ctr = [0]
t, st = gen_corridor_trips("SUB1", "S", subway_profile, ctr); trips += t; stop_times += st
t, st = gen_corridor_trips("BUSL", "B", bus_profile, ctr);    trips += t; stop_times += st

# decoy crosstown bus: only touches X1,X2 (not the corridor endpoints) -> filtered out
for hour in range(6, 23):
    for minute in range(0, 60, 10):
        tid = f"XBUS_{ctr[0]:05d}"; ctr[0] += 1
        trips.append({"route_id": "XBUS", "service_id": "WKD", "trip_id": tid,
                      "trip_headsign": "Crosstown", "direction_id": 0})
        for seq, sid in enumerate(["X1", "X2"], start=1):
            t0 = hour * 3600 + minute * 60 + (seq - 1) * 300
            hh, rem = divmod(t0, 3600); mm, ss = divmod(rem, 60)
            stop_times.append({"trip_id": tid, "arrival_time": f"{hh:02d}:{mm:02d}:{ss:02d}",
                               "departure_time": f"{hh:02d}:{mm:02d}:{ss:02d}",
                               "stop_id": sid, "stop_sequence": seq})

# decoy subway: only touches origin area (S1/Q area), never reaches Penn -> filtered out
for hour in range(5, 24):
    for minute in range(0, 60, 8):
        tid = f"SUB2_{ctr[0]:05d}"; ctr[0] += 1
        trips.append({"route_id": "SUB2", "service_id": "WKD", "trip_id": tid,
                      "trip_headsign": "Other", "direction_id": 0})
        for seq, sid in enumerate(["S1", "Q1", "Q2"], start=1):
            t0 = hour * 3600 + minute * 60 + (seq - 1) * 180
            hh, rem = divmod(t0, 3600); mm, ss = divmod(rem, 60)
            stop_times.append({"trip_id": tid, "arrival_time": f"{hh:02d}:{mm:02d}:{ss:02d}",
                               "departure_time": f"{hh:02d}:{mm:02d}:{ss:02d}",
                               "stop_id": sid, "stop_sequence": seq})

def write(name, rows, fields):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for r in rows: w.writerow(r)

write("stops.txt", stops, ["stop_id", "stop_name", "stop_lat", "stop_lon"])
write("routes.txt", routes, ["route_id", "route_short_name", "route_long_name", "route_type"])
write("trips.txt", trips, ["route_id", "service_id", "trip_id", "trip_headsign", "direction_id"])
write("stop_times.txt", stop_times, ["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"])
write("calendar.txt", calendar, ["service_id", "monday", "tuesday", "wednesday", "thursday",
                                  "friday", "saturday", "sunday", "start_date", "end_date"])

print(f"wrote {len(stops)} stops, {len(routes)} routes, {len(trips)} trips, "
      f"{len(stop_times)} stop_times to {OUT}")
