//! Predecessors on one already-authorized, already weather-priced directed graph.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::{Ordering, Reverse};
use std::collections::BinaryHeap;

#[derive(Deserialize)]
struct Input {
    #[serde(default)]
    compact: bool,
    nodes: usize,
    sources: Vec<usize>,
    // from, to, travel time, distance, land
    edges: Vec<(usize, usize, u64, f64, bool)>,
}

#[derive(Clone, Copy, PartialEq)]
struct Score(u64, f64, usize);
impl Eq for Score {}
impl Ord for Score {
    fn cmp(&self, other: &Self) -> Ordering {
        self.0
            .cmp(&other.0)
            .then_with(|| self.1.total_cmp(&other.1))
            .then(self.2.cmp(&other.2))
    }
}
impl PartialOrd for Score {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let input = Input::deserialize(request).map_err(|e| e.to_string())?;
    if input.nodes > 512 || input.edges.len() > 8192 {
        return Err("Supply graph too large".into());
    }
    let mut graph = vec![Vec::new(); input.nodes];
    for (idx, &(src, dst, ticks, km, land)) in input.edges.iter().enumerate() {
        if src >= input.nodes || dst >= input.nodes || !km.is_finite() || km < 0.0 || ticks == 0 {
            return Err("Invalid supply edge".into());
        }
        graph[src].push((idx, dst, ticks, km, land));
    }
    let mut result = Vec::new();
    if input.sources.len() > input.nodes {
        return Err("Too many supply origins".into());
    }
    for source in input.sources {
        if source >= input.nodes {
            return Err("Invalid supply origin".into());
        }
        let mut modes = Vec::new();
        for only_land in [true, false] {
            let mut cost = vec![(u64::MAX, f64::INFINITY); input.nodes];
            let mut parent = vec![-1_i32; input.nodes];
            cost[source] = (0, 0.0);
            let mut heap = BinaryHeap::from([Reverse(Score(0, 0.0, source))]);
            while let Some(Reverse(Score(t, d, here))) = heap.pop() {
                if (t, d) != cost[here] {
                    continue;
                }
                for &(idx, dst, ticks, km, land) in &graph[here] {
                    if only_land && !land {
                        continue;
                    }
                    let next = (t.checked_add(ticks).ok_or("Supply cost overflow")?, d + km);
                    if next < cost[dst] {
                        cost[dst] = next;
                        parent[dst] = idx as i32;
                        heap.push(Reverse(Score(next.0, next.1, dst)));
                    }
                }
            }
            // The caller already knows the endpoint of each edge. Omit
            // unreachable destinations and identical second-mode trees.
            if input.compact {
                parent.retain(|&edge| edge >= 0);
                if modes.first() == Some(&parent) {
                    continue;
                }
            }
            modes.push(parent);
        }
        result.push(modes);
    }
    Ok(json!(result))
}
