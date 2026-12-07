# Physics accuracy

The simulator uses direct three-dimensional Newtonian gravity and fixed-step
kick–drift–kick leapfrog. NASA supplies initial positions and velocities; all
17 catalog bodies subsequently interact through the same solver. Graphics never
change the physical positions or radii.

## Choosing the step

The default is **10 minutes**, with 5-minute and 2.5-minute options. Io's short
orbit needs much smaller steps than the original planet-only simulation.
Playback speed controls how many fixed steps run, not their size. Very high
playback rates may be limited by the available CPU.

A 30-day comparison starting at 2026-01-01 TDB gave these maximum sampled
position differences relative to Jupiter, against a 2.5-minute integration:

| Step | Io | Europa | Ganymede | Callisto |
| --- | ---: | ---: | ---: | ---: |
| 1 hour | 316,876 km | 61,147 km | 12,195 km | 1,959 km |
| 10 minutes | 8,539 km | 1,600 km | 318 km | 51 km |
| 5 minutes | 1,708 km | 320 km | 64 km | 10 km |

These are numerical comparisons within this model, not errors against future
NASA ephemerides. The finer integration also has error. Energy conservation
alone does not guarantee accurate orbital phase. Smaller steps are preferable
for close observation or longer runs.

The model omits planetary oblateness (including Jupiter's J2), tides, relativity,
collisions, and bodies outside the catalog. It cannot predict exact transit or
eclipse times. Surface orientations are illustrative and tidal locking is not
enforced.

Moon trails sample every half hour into a separate bounded history. Planetary
trails retain daily samples. Both end at the interpolated displayed position;
moon trails follow the parent and are clipped to at most one revolution.

## Reproduce the checks

```bash
python scripts/benchmark_physics.py --days 90 --output physics-benchmark.json
python -m unittest discover -s tests -v
```

The benchmark compares 20-, 15-, and 10-minute steps against a 2.5-minute
reference, with a separate 5-minute reference check. It samples the full system
daily. Use `--years 3` for a longer comparison; this takes more time.

Automated checks cover 90-day full-system convergence, monthly parent-relative
moon errors, and three-year Galilean orbital bounds and conservation at the
default step. They also retain the analytic inclined two-body checks and original
planar-solver regression. Desktop tests check grouping, selection, system framing,
following, and rendering.

The benchmark reads [frozen NASA responses](../tests/fixtures/nasa_horizons_2026-01-01.json)
with request settings and provenance. These are test data, never an application
fallback. The [older five-year report](physics-benchmark.json) covers only the
original Sun and eight planets; it does not describe the expanded moon system.
