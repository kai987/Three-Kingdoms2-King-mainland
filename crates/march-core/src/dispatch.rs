//! Rank simultaneous offers on a single scheduling page. Python owns the
//! original orders, their identities and the live stock recheck on commit.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::Ordering;

#[derive(Deserialize)]
struct Page {
    books: u64,
    reserve: u64,
    efficient: bool,
    rows: Vec<Offer>,
}

// Encoded as positional rows. The host assigns local ids to heterogeneous
// officer references and orders the final string keys once, without hashing.
#[derive(Deserialize)]
struct Offer {
    priority: u64,
    deadline: i64,
    remaining: u64,
    delivered: u64,
    effect: u64,
    net: u64,
    cost: u64,
    units: u64,
    gross: u64,
    gold: u64,
    arrival: i64,
    demand: usize,
    source: usize,
    escorts: Vec<usize>,
    tie: usize,
}

impl Offer {
    fn compare(&self, b: &Self, efficient: bool) -> Ordering {
        let saving = self.delivered.min(self.effect);
        let other = b.delivered.min(b.effect);
        let ratio = |x: u64, y: u64| {
            (b.delivered as u128 * x as u128).cmp(&(self.delivered as u128 * y as u128))
        };
        self.priority
            .cmp(&b.priority)
            .then_with(|| (saving == 0).cmp(&(other == 0)))
            .then(self.deadline.cmp(&b.deadline))
            .then(other.cmp(&saving))
            .then_with(|| ratio(self.remaining.max(1), b.remaining.max(1)))
            .then_with(|| {
                if efficient {
                    ratio(self.cost, b.cost)
                        .then_with(|| ratio(self.units, b.units))
                        .then_with(|| {
                            let loss = |r: &Self| r.gross as i128 - r.delivered as i128;
                            loss(self).cmp(&loss(b))
                        })
                        .then(self.gold.cmp(&b.gold))
                        .then(self.arrival.cmp(&b.arrival))
                } else {
                    (self.arrival, self.gross, self.gold).cmp(&(b.arrival, b.gross, b.gold))
                }
            })
            .then(self.tie.cmp(&b.tie))
    }

    fn compatible(&self, b: &Self, books: u64) -> bool {
        self.demand != b.demand
            && self.source != b.source
            && self.cost <= books - b.cost
            && !self.escorts.iter().any(|id| b.escorts.contains(id))
    }
}

pub(crate) fn select(request: &Value) -> Result<Value> {
    let page = Page::deserialize(request).map_err(|e| e.to_string())?;
    let mut ranked = Vec::new();
    for (i, row) in page.rows.iter().enumerate() {
        if row.cost == 0 || row.units == 0 {
            return Err("Invalid dispatch cost".into());
        }
        if row.cost <= page.books && (row.priority < 3 || page.reserve <= page.books - row.cost) {
            ranked.push((i, row));
        }
    }
    ranked.sort_by(|a, b| a.1.compare(b.1, page.efficient));
    let Some(&(i, winner)) = ranked.first() else {
        return Ok(Value::Null);
    };
    if page.efficient && winner.priority <= 2 {
        for &(_, row) in ranked.iter().take_while(|r| r.1.priority <= 2) {
            if row.demand == winner.demand || row.effect == 0 || winner.compatible(row, page.books)
            {
                continue;
            }
            if let Some((index, _)) = ranked.iter().find(|(_, peer)| {
                peer.demand == winner.demand
                    && peer.effect >= winner.effect
                    && peer.net >= winner.net
                    && peer.compatible(row, page.books)
            }) {
                return Ok(json!(index));
            }
        }
    }
    Ok(json!(i))
}
