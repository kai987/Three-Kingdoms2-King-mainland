# Scope of the invariant checks

| Property | Domain | Evidence |
| --- | --- | --- |
| A board mask expands to exactly the in-bounds orthogonal neighbors | All 160-bit boards | SMT proof against the production operator |
| A moving piece takes the preferred shortest legal first step | One snapshot, unit-cost moves, fixed walls and living occupants | BFS distance-layer induction in the source report plus 600 comparisons with an independent scalar search |
| Cargo loss is bounded and the new fractional balance accounts for the charge | Unbounded nonnegative integer stock, rate in [0, scale], carry in [0, scale) | SMT proof of the production arithmetic |
| More cities never decrease the faction's granted orders | All three supported grant schemas and all 513 legal counts | Exhaustive evaluation of the production rule |
| Total surviving troops equal the floor of the army-wide survival ratio, while each officer stays within quota | Nonnegative troops, 0 ≤ numerator ≤ denominator, denominator positive, representable totals | Arithmetic argument below, plus 2,816 generated points on each backend |
| Reading a view and restoring either save representation preserve the next spectator turn | 29 published openings, recorded seeds and turns | Paired campaign logs. Campaigns use current default rules |
| Local predicates in runtime validation are enforced for all reachable states | Unresolved | The guard source index is a starting point for review. It establishes neither reachability nor enforcement across every command |
| Every squad benefits monotonically from a better army survival ratio | False | Squads [1,3,3], ratios 3/7 and 4/7, results [1,1,1] and [0,2,2] |
| A monthly route token captures changes in passability while calendar and city ownership are unchanged | False at the baseline | The frozen-river regression exercises two states with the same saved weather tick |
| A route batch returns the same answers for a list and an iterator over it | False at the baseline | Ordinary Python one-shot iterators were consumed before output assembly |

## Survivor allocation

Let troop counts be nonnegative integers tᵢ and let 0 ≤ n ≤ d with d > 0. Write tᵢ n = d qᵢ + rᵢ, where 0 ≤ rᵢ < d. Summing and taking the integer quotient gives

    floor(sum(tᵢ) n / d) = sum(qᵢ) + floor(sum(rᵢ) / d).

The program initially assigns each qᵢ. Let k be the last term. If all remainders vanish, k is zero. Otherwise let j be the number of positive remainders. Their sum is strictly below j d, so k < j. Sorting remainders descending and awarding one additional survivor to the first k entries therefore awards only to positive remainders. This proves both global conservation and each officer's lower/upper quota. If rᵢ is positive then qᵢ < tᵢ because n ≤ d, so this operation cannot exceed the original squad strength. Ties change which officers receive the extra men and cannot change the total. The Rust implementation checks the intermediate whole-army product; the argument applies to successfully represented inputs, including the supported game troop counts.

Neither this result nor the symbolic cargo calculation implies that a multi-turn campaign always conserves an undifferentiated resource. Production, battle casualties, fire, consumption, migration and caps are intentional flows. Such a claim requires a ledger and pre/postconditions for each settlement phase.
