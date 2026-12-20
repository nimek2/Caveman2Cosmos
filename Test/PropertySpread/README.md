# Property propagation and city spread

Run from the repository root with Python 3, Git and g++ in a checkout containing commit `c0ea473`.

```sh
python3 -B Test/PropertySpread/correction.py
python3 -B Test/PropertySpread/test.py --repeat 5
```

The independent correction test feeds two consecutive contexts with different lengths to the DLL correction code. Before the fix the deltas were `-5 5 -10 5 5` and eight entries remained in scratch. With the fix they are `-8 8 -18 8 10` and three entries remain. The fix applies even with every option off. It can change actual property values in existing games.

The comparison uses the fixed commit as its baseline. It extracts the solver, diffuse rules, city and player influence calculations, spread and decay loops, competition and city manipulator traversal from C++. Every combination of player controls 4, 5 and 6 must reproduce the baseline byte for byte. Optional `--only cities` and `--only properties` isolate the two workloads. Set `CXXFLAGS` to enable sanitizers.

* The four solver rounds use 13,824 plots, 382 city objects and 8,690 unit objects. They include sparse and dense gradients, negative quantities, a zero rate, effects from other sources, duplicate targets, zero-only predictions, changing radii and a source selected by a relation. The trace records all five values on every object and counts target-condition evaluations each round.
* The two city rounds use the Sunlight histogram of 382 cities across 51 slots with 29 religion definitions and 23 corporations. They change connectivity between phases, technologies, headquarters, deferred resources, religious influence and XML effects. The trace includes thresholds at every random trial, draw labels, bounds and values, city changes, final memberships, resource-based influence and nonempty manipulator callbacks.

## Example measurements

Five paired runs with g++ at -O2 on Linux gave these medians. The counts cover all rounds in each workload.

| Work | Fixed baseline | Options 4, 5, 6 |
|---|---:|---:|
| Property solver, four rounds | 347.1 ms | 111.7 ms |
| Neighborhood enumerations for propagation | 206,857 | 56,769 |
| Rule activation checks | 1,153,096 | 827,832 |
| City spread fixture, two rounds | 278.3 ms | 25.8 ms |
| City connectivity tests | 6,941,348 | 447,196 |
| Explicit competition flag reads | 60,650,402 | 1,064 |
| Technology checks | 8,534,527 | 35,286 |
| Building lookups | 4,466,027 | 1,024 |
| Random draws | 19,012 | 19,012 |

These fixtures substitute game objects, XML data, spatial relations, property storage, RNG and engine callbacks. The owner histogram comes from the integration suite. The workloads do not replay a save. City timing includes trace writes. Solver timing excludes the final state dump. For in-game verification, build the Windows DLL at the fixed baseline and the optimized revision, then compare the same save, seed and map with only controls 4–6 changing. Check the property vectors and spread draws separately from later AI choices.
