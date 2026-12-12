//! Predecessors on one already-authorized, already weather-priced directed graph.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::{Ordering, Reverse};
use std::collections::{BTreeMap, BinaryHeap};
use std::sync::{Mutex, OnceLock};

#[derive(Deserialize)]
struct Input {
    nodes: usize,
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

type Edge = (usize, usize, u64, f64, bool);
type Parents = Vec<Vec<i32>>;

struct Graph {
    outgoing: Vec<Vec<Edge>>,
    origins: Vec<usize>,
}

impl Graph {
    fn parse(request: &Value) -> Result<Self> {
        let input = Input::deserialize(request).map_err(|e| e.to_string())?;
        if input.nodes > 512 || input.edges.len() > 8192 {
            return Err("Supply graph too large".into());
        }
        let mut outgoing = vec![Vec::new(); input.nodes];
        let mut origins = Vec::with_capacity(input.edges.len());
        for (idx, (src, dst, ticks, km, land)) in input.edges.into_iter().enumerate() {
            if src >= input.nodes || dst >= input.nodes || !km.is_finite() || km < 0.0 || ticks == 0
            {
                return Err("Invalid supply edge".into());
            }
            outgoing[src].push((idx, dst, ticks, km, land));
            origins.push(src);
        }
        Ok(Self { outgoing, origins })
    }

    fn search(&self, source: usize) -> Result<Parents> {
        let nodes = self.outgoing.len();
        if source >= nodes {
            return Err("Invalid supply origin".into());
        }
        let mut modes = Vec::new();
        for only_land in [true, false] {
            let mut cost = vec![(u64::MAX, f64::INFINITY); nodes];
            let mut parent = vec![-1_i32; nodes];
            cost[source] = (0, 0.0);
            let mut heap = BinaryHeap::from([Reverse(Score(0, 0.0, source))]);
            while let Some(Reverse(Score(t, d, here))) = heap.pop() {
                if (t, d) != cost[here] {
                    continue;
                }
                for &(idx, dst, ticks, km, land) in &self.outgoing[here] {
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
            modes.push(parent);
        }

        Ok(modes)
    }
}

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let graph = Graph::parse(request)?;
    if request.get("pairs").is_some() {
        return open(graph, request);
    }
    let sources =
        Vec::<usize>::deserialize(crate::field(request, "sources")?).map_err(|e| e.to_string())?;
    if sources.len() > graph.outgoing.len() {
        return Err("Too many supply origins".into());
    }
    let result = sources
        .into_iter()
        .map(|source| graph.search(source))
        .collect::<Result<Vec<_>>>()?;
    Ok(json!(result))
}

// Each ticket identifies a single already-priced, already-authorized graph.
// No mutable balances, officers, city ownership or RNG are kept in this cache.
struct Planner {
    graph: Graph,
    parents: BTreeMap<usize, Parents>,
}

impl Planner {
    fn query(&mut self, request: &Value) -> Result<Value> {
        let pairs = crate::field(request, "pairs")?
            .as_array()
            .ok_or("Invalid supply pairs")?;
        if pairs.is_empty() || pairs.len() > 512 {
            return Err("Invalid supply pair count".into());
        }
        let pairs = pairs
            .iter()
            .map(|pair| {
                let [src, dst] = <[usize; 2]>::deserialize(pair).map_err(|e| e.to_string())?;
                if src == dst || src.max(dst) >= self.graph.outgoing.len() {
                    return Err("Invalid supply pair".into());
                }
                Ok((src, dst))
            })
            .collect::<Result<Vec<_>>>()?;
        let before = self.parents.len();
        let mut paths = Vec::with_capacity(2 * pairs.len());
        for (source, destination) in pairs {
            let entry = self.parents.entry(source);
            let trees = match entry {
                std::collections::btree_map::Entry::Occupied(o) => o.into_mut(),
                std::collections::btree_map::Entry::Vacant(v) => {
                    v.insert(self.graph.search(source)?)
                }
            };
            // Land then fastest, in caller order. An empty path is unreachable.
            for parent in trees.iter() {
                let mut path = Vec::new();
                let mut node = destination;
                if parent[node] >= 0 {
                    while node != source {
                        let edge = parent[node] as usize;
                        path.push(edge);
                        node = self.graph.origins[edge];
                    }
                    path.reverse();
                }
                paths.push(path);
            }
        }
        Ok(json!([self.parents.len() - before, paths]))
    }
}

#[derive(Default)]
struct Planners {
    next: u32,
    live: BTreeMap<u32, Planner>,
}

fn planners() -> &'static Mutex<Planners> {
    static PLANNERS: OnceLock<Mutex<Planners>> = OnceLock::new();
    PLANNERS.get_or_init(|| Mutex::new(Planners::default()))
}

fn open(graph: Graph, request: &Value) -> Result<Value> {
    let mut planner = Planner {
        graph,
        parents: BTreeMap::new(),
    };
    let answer = planner.query(request)?;
    let mut registry = planners().lock().unwrap_or_else(|e| e.into_inner());
    // Capacity pressure uses the stateless API. Never evict another live phase.
    if registry.live.len() >= 16 || registry.next == u32::MAX {
        return Ok(Value::Null);
    }
    registry.next += 1;
    let id = registry.next;
    registry.live.insert(id, planner);
    Ok(Value::Array(vec![json!(id), answer]))
}

pub(crate) fn access(request: &Value, close: bool) -> Result<Value> {
    let id = u32::deserialize(crate::field(request, "ticket")?).map_err(|e| e.to_string())?;
    let mut registry = planners().lock().unwrap_or_else(|e| e.into_inner());
    if close {
        return Ok(Value::Bool(registry.live.remove(&id).is_some()));
    }
    registry
        .live
        .get_mut(&id)
        .ok_or("Unknown supply planner")?
        .query(request)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn request() -> Value {
        json!({"nodes":4, "edges":[[0,2,1,1,true],[0,1,1,1,true],[1,3,1,1,true],
             [2,3,1,1,true],[0,1,1,1,true],[3,0,1,1,false]], "pairs":[[0,3],[3,0]]})
    }

    #[test]
    fn retained_trees_are_independent_and_tickets_are_not_recycled() {
        let first = batch(&request()).unwrap();
        assert_eq!(first[1], json!([2, [[1, 2], [1, 2], [], [5]]]));
        let second = batch(&request()).unwrap();
        let query = json!({"ticket":first[0],"pairs":[[0,1],[3,2],[1,3]]});
        assert_eq!(
            access(&query, false).unwrap(),
            json!([1, [[1], [1], [], [5, 0], [2], [2]]])
        );
        assert_eq!(access(&query, false).unwrap()[0], 0);
        assert_eq!(access(&query, true).unwrap(), true);
        assert!(access(&query, false).is_err());
        assert_eq!(access(&query, true).unwrap(), false);
        assert_ne!(first[0], second[0]);
        let query = json!({"ticket":second[0],"pairs":[[1,3]]});
        assert_eq!(access(&query, false).unwrap()[0], 1);
        assert_eq!(access(&query, true).unwrap(), true);
    }

    #[test]
    fn reject_bad_batch_before_caching_any_origin() {
        let mut planner = Planner {
            graph: Graph::parse(&request()).unwrap(),
            parents: BTreeMap::new(),
        };
        for pairs in [
            json!([]),
            json!([[0, 3], [2, 2]]),
            json!([[4, 1]]),
            json!(vec![[1, 0]; 513]),
        ] {
            assert!(planner.query(&json!({"pairs":pairs})).is_err());
            assert!(planner.parents.is_empty());
        }
    }
}
