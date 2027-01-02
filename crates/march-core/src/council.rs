//! A read-only council. All indices are local to a single proposal snapshot.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeSet;

type Pair = (usize, usize);

#[derive(Deserialize)]
struct Board {
    powers: Vec<u64>,
    borders: Vec<Vec<usize>>,
    allies: Vec<Pair>,
    truces: Vec<Pair>,
}

fn both(&(a, b): &Pair) -> [Pair; 2] {
    [(a, b), (b, a)]
}

pub(crate) fn assess(request: &Value) -> Result<Value> {
    let b = Board::deserialize(request).map_err(|e| e.to_string())?;
    let sides = b.powers.len();
    if b.borders.len() != sides
        || b.borders.iter().flatten().any(|&i| i >= sides)
        || b.allies
            .iter()
            .chain(&b.truces)
            .any(|&(a, b)| a >= sides || b >= sides)
    {
        return Err("Invalid council index".into());
    }
    let allies: BTreeSet<_> = b.allies.iter().flat_map(both).collect();
    let mut forbidden = allies.clone();
    forbidden.extend(b.truces.iter().flat_map(both));
    let mut partners = Vec::new();
    for (side, rivals) in b.borders.iter().enumerate() {
        for &other in rivals {
            let threshold = b.powers[side].max(b.powers[other]);
            if rivals.iter().any(|&r| {
                b.powers[r] >= threshold
                    && b.borders[other].contains(&r)
                    && !allies.contains(&(side, r))
                    && !allies.contains(&(other, r))
            }) {
                partners.push((side, other));
            }
        }
    }
    let mut attacks = Vec::new();
    for (side, ally) in allies {
        let enemies: Vec<_> = b.borders[ally]
            .iter()
            .copied()
            .filter(|&r| {
                r != side
                    && r != ally
                    && !forbidden.contains(&(side, r))
                    && !forbidden.contains(&(ally, r))
            })
            .collect();
        attacks.push((side, ally, enemies));
    }
    Ok(json!([partners, attacks]))
}

#[derive(Deserialize)]
struct Targets {
    minimum: u64,
    ratio: u64,
    shortlist: bool,
    garrisons: Vec<Vec<u64>>,
}

// Only ten healthy units can enter battle. The host supplies cities in id
// order, so the original slot breaks equal requirements deterministically.
pub(crate) fn targets(request: &Value) -> Result<Value> {
    let t = Targets::deserialize(request).map_err(|e| e.to_string())?;
    let mut result = Vec::with_capacity(t.garrisons.len());
    for (slot, mut troops) in t.garrisons.into_iter().enumerate() {
        troops.sort_unstable_by(|a, b| b.cmp(a));
        let defend = troops
            .into_iter()
            .take(10)
            .try_fold(0u64, u64::checked_add)
            .ok_or("Garrison overflow")?;
        let scaled = (defend as u128 * t.ratio as u128).div_ceil(100);
        let required = t
            .minimum
            .max(u64::try_from(scaled).map_err(|_| "Attack requirement overflow")?);
        result.push((slot, defend, required));
    }
    if t.shortlist {
        result.sort_unstable_by_key(|&(slot, _, required)| (required, slot));
        result.truncate(3);
    }
    Ok(json!(result))
}
