# Bus or Subway? A data-driven answer for one NYC corridor

When is the bus actually a better choice than the train? Maps apps give you *an*
answer but never the *why* — and never tell you that the answer can flip depending on
the time of day. This project answers that question for a single NYC corridor using
the MTA's own published schedule data (GTFS), and surfaces a non-obvious pattern:
**by day the subway wins; late at night the bus can beat it.**

It started with a bad commute — a missed bus and a wrong turn on the subway trying to
reach 34 St–Penn Station. Instead of building yet another navigation app (a solved
problem owned by Google Maps), this is a focused **data analysis** of competing
transit options.

## The headline

![Effective trip time by hour](crossover.png)

Decision metric: **effective trip time = scheduled in-vehicle time + ½ × headway**.
The `½ × headway` term is the expected wait if you arrive at a random time — it's why
a fast-but-infrequent train can lose to a slower-but-steady bus. In the shaded hours,
the bus is the better choice: late at night the subway runs a slower pattern *and*
its headways stretch out, so the steadier bus comes out ahead.

## What this is — and isn't

- **Is:** an analysis of two competing modes on one corridor, with the competing
  routes *discovered from the data* via a spatial join (not hard-coded).
- **Isn't:** a navigation app or a router. No multi-leg trip stitching.

## Scope (v1), stated honestly

- **MTA only** — NYC subway vs. local bus. NJ Transit / PATH is future work.
- **Scheduled service, not realtime.** The timetable is not reality; a subway that's
  faster on paper but chronically delayed could be the wrong call. This is the single
  biggest caveat (see *Limitations*) and the obvious next step.
- **One corridor, one direction.**

## A note on the data (please read)

The analysis is built to run on **real, current MTA GTFS feeds**. Set
`DATA_MODE = "live"` in the notebook and it downloads the actual feeds directly from
the MTA (the static feeds require no API key).

So the notebook also runs **offline and instantly** for any reviewer, it ships with a
small **synthetic demo feed** in `data_sample/`. It mirrors the real GTFS schema and
encodes a realistic corridor, but **it is not real MTA data** — and it is labeled as
such everywhere it appears. The analysis code is identical in both modes; only the
data source changes. Nothing synthetic is ever presented as real.

## Method

1. **Load & clean GTFS** — including the real-world gotcha that GTFS times can exceed
   `24:00:00` for after-midnight trips (handled, not dropped).
2. **Decode `route_type`** — the one GTFS field that answers "subway, bus, or rail?"
3. **Discover the corridor's routes** — keep only routes with a stop near *both* the
   origin and 34 St–Penn Station, in the right order (haversine spatial join). Decoy
   routes that touch only one end are filtered out automatically.
4. **Compute per-hour metrics** — median run time and median headway → effective time.
5. **Find the crossover** and expose a `recommend(hour)` function that returns the
   better mode, the vehicle you'll be waiting for, and the numbers behind it.

## Run it

```bash
pip install -r requirements.txt
python make_sample_gtfs.py          # regenerate the synthetic demo feed
jupyter notebook bus_vs_subway.ipynb  # runs offline in "sample" mode as-is
```

To run on real data, set `DATA_MODE = "live"` in the first code cell. The notebook
will download the current MTA static feeds directly (no API key required). Confirm
the URLs are still current on the [MTA developer page](https://www.mta.info/developers)
— the notebook will warn you if a URL returns a non-200 status.

The **interactive slider** (Section 5) lets you pick any hour and see the
recommendation live. Requires `ipywidgets` (included in `requirements.txt`); if it
isn't available the cell falls back to a plain-text table.

The **GTFS-realtime section** (Section 6) fetches the live subway vehicle-position
feed and shows scheduled vs. actual run-time deltas. No API key needed.

## Limitations

- Scheduled ≠ real — no realtime delays modeled in v1.
- One corridor / one direction; findings don't auto-generalize.
- No walking or transfer modeling (that's routing, deliberately out of scope).
- Median schedules hide bunching/variance.

## Future work

1. Add **GTFS-realtime** (subway feeds are keyless) to compare *actual* vs scheduled
   times — turning "scheduled faster" into "reliably faster."
2. **Multi-agency**: merge NJ Transit + PATH (the loader already namespaces IDs per
   feed, so the groundwork is in place).
3. Generalize to any origin/destination.

## Repo structure

```
bus_vs_subway.ipynb     # the analysis (sample + live modes; interactive widget; GTFS-RT)
make_sample_gtfs.py     # generates the labeled synthetic demo feed
data_sample/            # synthetic GTFS (offline demo only — NOT real MTA data)
crossover.png           # the headline chart (regenerated by the notebook)
requirements.txt
.gitignore
```
