//! One read of the effective, directed road graph before faction orders begin.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Deserialize)]
struct Forces<'a> {
    #[serde(borrow)]
    cities: BTreeMap<&'a str, &'a str>,
    #[serde(borrow)]
    graph: BTreeMap<&'a str, Vec<&'a str>>,
    #[serde(borrow)]
    allies: Vec<(&'a str, &'a str)>,
}

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let forces = Forces::deserialize(request).map_err(|e| e.to_string())?;
    let allies: BTreeSet<_> = forces
        .allies
        .iter()
        .flat_map(|&(a, b)| [(a, b), (b, a)])
        .collect();
    let mut fronts = Vec::new();
    for (node, adjacent) in forces.graph {
        let Some(&owner) = forces.cities.get(node) else {
            continue;
        };
        if owner != "neutral"
            && adjacent.iter().any(|next| {
                forces.cities.get(next).is_some_and(|&other| {
                    other != owner && other != "neutral" && !allies.contains(&(owner, other))
                })
            })
        {
            fronts.push(node);
        }
    }
    Ok(json!(fronts))
}
