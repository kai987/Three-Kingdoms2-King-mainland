//! Dense supply predecessors for both the prepriced and dated directed graphs.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::{Ordering, Reverse};
use std::collections::BinaryHeap;

#[derive(Deserialize)]
struct Input {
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
    if request.get("dated").is_some() {
        return dated(request);
    }
    search(Input::deserialize(request).map_err(|e| e.to_string())?)
}

fn search(input: Input) -> Result<Value> {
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
            modes.push(parent);
        }
        result.push(modes);
    }
    Ok(json!(result))
}

// A batch mixes previously priced directions and new roads in catalog order.
// A pair of zero/nonzero costs on a reused road denotes a forbidden/valid
// direction. Fresh roads have exact integer work per day for each direction.
#[derive(Deserialize)]
struct Road(usize, usize, u64, u64, Option<(f64, bool)>);

#[derive(Deserialize)]
struct Dated {
    nodes: usize,
    sources: Vec<usize>,
    dated: Vec<Road>,
    month: u8,
}

fn dated(request: &Value) -> Result<Value> {
    let Dated {
        nodes,
        sources,
        dated,
        month,
    } = Dated::deserialize(request).map_err(|e| e.to_string())?;
    if nodes > 512 || dated.len() > 4096 || !(1..=12).contains(&month) {
        return Err("Invalid dated supply network".into());
    }
    let data = crate::context(request)?;
    let mut fresh = crate::supplied_roads(request, &data)?.into_iter();
    let mut replies = Vec::new();
    let mut edges = Vec::with_capacity(2 * dated.len());
    let month = Value::from(month);
    for Road(a, b, ab, ba, known) in dated {
        if a >= nodes || b >= nodes || a == b {
            return Err("Invalid supply endpoints".into());
        }
        if let Some((km, land)) = known {
            for (src, dst, ticks) in [(a, b, ab), (b, a, ba)] {
                if ticks != 0 {
                    edges.push((src, dst, ticks, km, land));
                }
            }
            continue;
        }
        let raw = fresh.next().ok_or("Missing dated supply road")?;
        let from = crate::string(raw, "from")?;
        let to = crate::string(raw, "to")?;
        let land = crate::string(raw, "mode")? == "land";
        let distance = crate::number(crate::field(raw, "distance_km")?, "Invalid distance")?;
        for (src, dst, origin, target, rate) in [(a, b, from, to, ab), (b, a, to, from, ba)] {
            if !crate::hazards::allowed(&data, raw, origin, target)? {
                replies.push(Value::Null);
                continue;
            }
            let leg = crate::hazards::evaluate(&data, raw, origin, target, &month)?;
            let days = crate::integer(crate::field(&leg, "days")?, "Invalid duration")?;
            let ticks = days.checked_mul(rate).ok_or("Supply duration overflow")?;
            edges.push((src, dst, ticks, distance, land));
            // Ordinary land differs from its catalog row only in direction,
            // baseline days and the absent hazard. Preserve full special and water legs.
            if land && leg["hazard"].is_null() {
                replies.push(leg["base_days"].clone());
            } else {
                replies.push(leg);
            }
        }
    }
    if fresh.next().is_some() {
        return Err("Unexpected dated supply road".into());
    }
    let parents = search(Input {
        nodes,
        sources,
        edges,
    })?;
    Ok(Value::Array(vec![parents, Value::Array(replies)]))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dated_roads_and_reused_links_preserve_parallel_ties_and_direction() {
        let request = json!({
            "data":{"travel_hazards":{},"travel_rules":{"speeds":{"plain":30}}},
            "nodes":3,"month":1,"sources":[0,2],
            "routes":[{"mode":"land","from":"a","to":"b","days":3,"distance_km":45,
                       "one_way":true}],
            "dated":[[0,1,4,4,null], [0,1,12,20,[45,true]], [1,2,3,7,[22,false]]]
        });
        let expected = batch(&json!({"nodes":3,"sources":[0,2],
            "edges":[[0,1,12,45,true],[0,1,12,45,true],[1,0,20,45,true],
                     [1,2,3,22,false],[2,1,7,22,false]]}))
        .unwrap();
        let reply = batch(&request).unwrap();
        assert_eq!(reply, json!([expected, [2, null]]));
        assert_eq!(reply[0][0][0][1], 0);
        assert_eq!(reply[0][1][1][0], 2);
    }

    #[test]
    fn invalid_dated_batches_do_not_produce_partial_forests() {
        let mut row = json!({
            "data":{"travel_hazards":{},"travel_rules":{"speeds":{"plain":30}}},
            "nodes":2,"sources":[0],"dated":[[0,1,1,1,null]],"routes":[],"month":7
        });
        assert_eq!(batch(&row).unwrap_err(), "Missing dated supply road");
        row["routes"] = json!([{"mode":"land","from":"a","to":"b","days":3,"distance_km":45}]);
        row["dated"][0][2] = json!(u64::MAX);
        assert_eq!(batch(&row).unwrap_err(), "Supply duration overflow");
        row["dated"] = json!([]);
        assert_eq!(batch(&row).unwrap_err(), "Unexpected dated supply road");
    }
}
