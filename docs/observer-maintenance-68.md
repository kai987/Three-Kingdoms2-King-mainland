# Observer maintenance through Stage 6.8

This build retains the Stage 6.3 planner from [PR #148](https://github.com/kai987/Three-Kingdoms2-King-mainland/pull/148). Direct Python views of the browser session now receive independent scenario previews. Editing nested route coordinates in one view could previously change later previews. The worker still encodes replies under the session lock. Campaign rules, saves, the response format and cloud configuration stay unchanged.

## What carried forward

The links lead to the controlled studies on the development branch. Timings are July turn 736 medians in milliseconds for each study's own paired builds. The five prototypes did not qualify for production. Their measurements cannot be combined into an estimated speedup.

| Study | Control → prototype | Release regression coverage |
| --- | ---: | --- |
| [6.4](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/5b27496f57dcff2c4ff80108fd206de8159b965f/docs/observer-phase-64.md) | 1,118.55 → 1,094.40 | Both legs of return journeys, whole and partial days, mixed-speed meals and cargo loss |
| [6.5](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/5b27496f57dcff2c4ff80108fd206de8159b965f/docs/observer-offers-65.md) | 1,127.40 → 1,143.60 | Escort eligibility, absences, locks and changing grain reservations |
| [6.6](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/5b27496f57dcff2c4ff80108fd206de8159b965f/docs/observer-stability-66.md) | 1,096.60 → 1,105.05 | Nested preview isolation, invalid references, expansion limits and stale catalog tokens |
| [6.7](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/5b27496f57dcff2c4ff80108fd206de8159b965f/docs/observer-scheduling-67.md) | 1,050.50 → 1,037.45 | Repricing after city purchases, shipments and partial failures |
| [6.8](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/5b27496f57dcff2c4ff80108fd206de8159b965f/docs/observer-lanes-68.md) | 1,078.40 → 1,075.30 | Repeated rejection counts and order, reverse shipments, granary holds and command budgets |

Run the focused suites from the repository root with the native core built.

```sh
for backend in python rust; do
  PYTHONPATH=source:tests MARCH_CORE_BACKEND="$backend" python3 -B -m unittest \
    test_remake_browser_runtime test_remake_session_cache test_remake_view_transport \
    test_remake_winter_weather test_remake_logistics test_remake_economic_dependencies \
    test_remake_transport_coordination || exit 1
done
```
