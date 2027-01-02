//! One independent set of candidates per faction, in officer reference order.
//! Manual incumbents and unavailable residents have already been removed.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::Reverse;

#[derive(Deserialize)]
struct Slate {
    civil: bool,
    military: bool,
    // politics, intellect, virtue, martial ability, may command
    people: Vec<(i64, i64, i64, i64, bool)>,
}

impl Slate {
    fn choose(&self) -> (Option<usize>, Option<usize>) {
        let people = &self.people;
        let reserve =
            self.military && people.len() > 1 && people.iter().filter(|p| p.4).count() == 1;
        let civil = (0..people.len())
            .filter(|&i| self.civil && !(reserve && people[i].4))
            .max_by_key(|&i| {
                let p = people[i];
                (p.0, p.1, p.2, Reverse(i))
            });
        let military = (0..people.len())
            .filter(|&i| self.military && people[i].4 && Some(i) != civil)
            .max_by_key(|&i| (people[i].3, people[i].1, Reverse(i)));
        (civil, military)
    }
}

pub(crate) fn choose(request: &Value) -> Result<Value> {
    let slates = Vec::<Slate>::deserialize(&request["slates"]).map_err(|e| e.to_string())?;
    Ok(json!(slates.iter().map(Slate::choose).collect::<Vec<_>>()))
}
