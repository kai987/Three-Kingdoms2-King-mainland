//! Experimental derived state for one faction's city recovery. The host owns payments.
use super::Result;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet};
use std::sync::{Mutex, OnceLock};

const MAX_ROWS: usize = 4096;
const MAX_PHASES: usize = 8;
const MAX_PERIODS: usize = 128;

#[derive(Default)]
struct Context {
    generation: u32,
    bids: Vec<Bid>,
    pending: Option<usize>,
    books_after: Option<u32>,
}
#[derive(Default)]
struct Store {
    serial: u32,
    phases: BTreeMap<u32, Context>,
}
fn store() -> &'static Mutex<Store> {
    static STORE: OnceLock<Mutex<Store>> = OnceLock::new();
    STORE.get_or_init(Default::default)
}
fn read<T: serde::de::DeserializeOwned>(args: &Value, key: &str) -> Result<T> {
    let v = args.get(key).ok_or_else(|| format!("missing {key}"))?;
    T::deserialize(v).map_err(|e| e.to_string())
}

// Quantities use u32 on entry, signed 64-bit arithmetic for sums and rounded
// periods, and i128 for ratio cross-products. At most 128 installments of u32
// and 99 escorts participate. No operation approaches signed 64/128-bit limits.
#[derive(Deserialize)]
struct City {
    stock: u32,
    cutoff_stock: u32,
    first_missing: bool,
    gaps: Vec<(u32, u32)>,
    timeline: Vec<[u32; 5]>, // harvest, due, after-meal, before-meal, conditional after-meal
    has_receipts: bool,
    has_conditional: bool,
}
fn shortage(c: City, limit: u32) -> Result<Value> {
    if c.timeline.len() > MAX_PERIODS || c.gaps.len() > MAX_PERIODS {
        return Err("horizon".into());
    }
    let gaps: Vec<_> = c.gaps.into_iter().filter(|x| x.1 != 0).collect();
    let missing = |conditional: bool| -> Vec<(u32, u32)> {
        let cap = i64::from(limit);
        let mut stock = i64::from(c.cutoff_stock);
        let mut out = vec![];
        for (i, [harvest, due, inbound, early, possible]) in c.timeline.iter().copied().enumerate()
        {
            if conditional {
                stock = (stock + i64::from(early)).min(cap)
            }
            let available = (stock + i64::from(harvest)).min(cap);
            let balance = available - i64::from(due);
            if balance < 0 {
                out.push((i as u32 + 1, (-balance) as u32))
            }
            stock = balance.max(0);
            if conditional {
                stock = (stock + i64::from(inbound) + i64::from(possible)).min(cap)
            }
        }
        out
    };
    let base = if c.has_receipts {
        missing(false)
    } else {
        gaps.clone()
    };
    if base.is_empty() {
        return Ok(Value::Null);
    }
    let sum = |x: &[(u32, u32)]| x.iter().map(|r| i64::from(r.1)).sum::<i64>();
    let remaining = sum(&gaps);
    let gross = sum(&base);
    let ahead = gaps.first().unwrap_or(&base[0]).0;
    let priority = if c.stock == 0 && c.first_missing {
        0
    } else if ahead == 1 {
        1
    } else if ahead <= 3 {
        2
    } else {
        4
    };
    let conditional = if c.has_conditional {
        remaining - sum(&missing(true))
    } else {
        0
    };
    Ok(json!([
        ahead,
        priority,
        gross,
        remaining,
        conditional,
        gaps
    ]))
}

#[derive(Deserialize)]
struct Bid {
    // key order: demand, channel, source, target, mode, lexical escort ids
    key: (String, String, String, String, String, Vec<String>),
    priority: u32,
    original: u32,
    remaining: u32,
    installments: Vec<(u32, u32)>,
    arrival: u32,
    worst: u32,
    net: u32,
    conservative: u32,
    load: u32,
    rations: u32,
    days: u32,
    back: u32,
    books: u32,
    gold: u32,
    deadline: u32,
    #[serde(skip)]
    delivered: i64,
    #[serde(skip)]
    saved: i64,
    #[serde(skip)]
    original_effect: i64,
    #[serde(skip)]
    units: i64,
}
type Ratio = (i64, i64);
fn ratio(a: Ratio, b: Ratio) -> Ordering {
    (i128::from(a.0) * i128::from(b.1)).cmp(&(i128::from(b.0) * i128::from(a.1)))
}
impl Bid {
    fn prepare(&mut self) -> Result<()> {
        if self.books == 0
            || self.key.5.len() > 99
            || self.installments.len() > MAX_PERIODS
            || [
                &self.key.0,
                &self.key.1,
                &self.key.2,
                &self.key.3,
                &self.key.4,
            ]
            .into_iter()
            .any(|s| s.len() > 256)
            || self.key.5.iter().any(|s| s.len() > 256)
        {
            return Err("unsupported offer".into());
        }
        let tick = if self.priority <= 2 {
            self.worst
        } else {
            self.arrival
        };
        let after = if self.installments.is_empty() {
            if tick <= self.deadline {
                i64::from(self.remaining)
            } else {
                0
            }
        } else {
            self.installments
                .iter()
                .filter(|(day, _)| tick < *day)
                .map(|x| i64::from(x.1))
                .sum()
        };
        self.delivered = after.min(i64::from(self.net));
        self.original_effect = if tick < self.original {
            after.min(i64::from(self.conservative))
        } else {
            0
        };
        self.saved = self.delivered.min(self.original_effect);
        let rounded = |x: u32| ((i64::from(x) + 9) / 10) * 10;
        let period = if self.key.4.is_empty() {
            1
        } else {
            rounded(self.days) + rounded(self.back) + 10
        };
        self.units = (period * self.key.5.len() as i64).max(1);
        Ok(())
    }
    fn compare(&self, b: &Bid) -> Ordering {
        self.priority
            .cmp(&b.priority)
            .then((self.saved == 0).cmp(&(b.saved == 0)))
            .then(self.original.cmp(&b.original))
            .then(b.saved.cmp(&self.saved))
            .then_with(|| {
                ratio(
                    (b.delivered, i64::from(b.remaining.max(1))),
                    (self.delivered, i64::from(self.remaining.max(1))),
                )
            })
            .then_with(|| {
                ratio(
                    (b.delivered, i64::from(b.books)),
                    (self.delivered, i64::from(self.books)),
                )
            })
            .then_with(|| ratio((b.delivered, b.units), (self.delivered, self.units)))
            .then_with(|| {
                (i64::from(self.load) + i64::from(self.rations) - self.delivered)
                    .cmp(&(i64::from(b.load) + i64::from(b.rations) - b.delivered))
            })
            .then(self.gold.cmp(&b.gold))
            .then(self.arrival.cmp(&b.arrival))
            .then(self.key.cmp(&b.key))
    }
    fn compatible(&self, b: &Bid, books: u32) -> bool {
        self.key.0 != b.key.0
            && self.key.2 != b.key.2
            && !self.key.5.iter().any(|s| b.key.5.contains(s))
            && u64::from(self.books) + u64::from(b.books) <= u64::from(books)
    }
}

impl Context {
    fn page(&mut self, args: &Value) -> Result<Value> {
        let fresh: Vec<Bid> = read(args, "fresh")?;
        let groups: Vec<Vec<usize>> = read(args, "groups")?;
        if self.bids.len() + fresh.len() > MAX_ROWS
            || groups.len() > MAX_ROWS
            || groups.iter().map(Vec::len).sum::<usize>() > MAX_ROWS
        {
            return Err("page limit".into());
        }
        for mut b in fresh {
            b.prepare()?;
            self.bids.push(b)
        }
        let mut kept = vec![];
        for mut ids in groups {
            if ids.iter().any(|&i| i >= self.bids.len()) {
                return Err("offer handle".into());
            }
            ids.sort_by(|&i, &j| self.bids[i].compare(&self.bids[j]));
            if ids.len() <= 5 {
                kept.extend(ids);
                continue;
            }
            let mut chosen = vec![];
            let mut rest = vec![];
            let mut sources = BTreeSet::new();
            for i in ids {
                if sources.insert(&self.bids[i].key.2) {
                    chosen.push(i)
                } else {
                    rest.push(i)
                }
                if chosen.len() == 5 {
                    break;
                }
            }
            if chosen.len() < 5 {
                let identity = |i: usize| {
                    let k = &self.bids[i].key;
                    (&k.2, &k.4, &k.5)
                };
                let mut alternatives: BTreeSet<_> = chosen.iter().copied().map(identity).collect();
                let mut repeats = vec![];
                for i in rest {
                    if alternatives.insert(identity(i)) {
                        chosen.push(i)
                    } else {
                        repeats.push(i)
                    }
                    if chosen.len() == 5 {
                        break;
                    }
                }
                chosen.extend(repeats.into_iter().take(5 - chosen.len()));
            }
            kept.extend(chosen);
        }
        Ok(json!(kept))
    }
    fn select(&mut self, args: &Value) -> Result<Value> {
        if self.pending.is_some() {
            return Err("unacknowledged decision".into());
        }
        let books: u32 = read(args, "books")?;
        if self.books_after.is_some_and(|known| known != books) {
            return Err("books changed since ack".into());
        }
        let reserve: u32 = read(args, "reserve")?;
        let mut ids: Vec<usize> = read(args, "ids")?;
        if ids.len() > MAX_ROWS || ids.iter().any(|&i| i >= self.bids.len()) {
            return Err("selection handles".into());
        }
        ids.retain(|&i| {
            let b = &self.bids[i];
            b.books
                <= if b.priority >= 3 {
                    books.saturating_sub(reserve)
                } else {
                    books
                }
        });
        ids.sort_by(|&i, &j| self.bids[i].compare(&self.bids[j]));
        let Some(&winner) = ids.first() else {
            return Ok(Value::Null);
        };
        let w = &self.bids[winner];
        let mut selected = winner;
        if w.priority <= 2 {
            for &j in &ids {
                let b = &self.bids[j];
                if b.priority > 2 {
                    break;
                }
                if b.key.0 != w.key.0 && b.original_effect > 0 && !w.compatible(b, books) {
                    if let Some(&i) = ids.iter().find(|&&k| {
                        let p = &self.bids[k];
                        p.key.0 == w.key.0
                            && p.original_effect >= w.original_effect
                            && p.net >= w.net
                            && p.compatible(b, books)
                    }) {
                        selected = i;
                        break;
                    }
                }
            }
        }
        self.pending = Some(selected);
        Ok(json!(selected))
    }
}
pub(crate) fn call(args: &Value) -> Result<Value> {
    let action: &str = args["action"].as_str().ok_or("action")?;
    let mut store = store().lock().map_err(|_| "context lock")?;
    if action == "open" {
        if store.phases.len() >= MAX_PHASES {
            return Err("too many recovery phases".into());
        }
        store.serial = store.serial.checked_add(1).ok_or("context id exhausted")?;
        let id = store.serial;
        store.phases.insert(id, Context::default());
        return Ok(json!(id));
    }
    let id: u32 = read(args, "handle")?;
    if action == "close" {
        return Ok(json!(store.phases.remove(&id).is_some()));
    }
    let c = store.phases.get_mut(&id).ok_or("expired recovery phase")?;
    if c.generation != read::<u32>(args, "generation")? {
        return Err("stale decision".into());
    }
    match action {
        "inspect" => {
            let ids: Vec<usize> = read(args, "ids")?;
            if ids.len() > MAX_ROWS {
                return Err("inspect limit".into());
            }
            let mut keys = Vec::new();
            for id in ids {
                let b = c.bids.get(id).ok_or("unknown bid")?;
                keys.push(json!([
                    b.priority,
                    b.saved == 0,
                    b.original,
                    -b.saved,
                    [-b.delivered, b.remaining.max(1)],
                    [-b.delivered, b.books],
                    [-b.delivered, b.units],
                    i64::from(b.load) + i64::from(b.rations) - b.delivered,
                    b.gold,
                    b.arrival,
                    b.key
                ]));
            }
            let owned_bytes = c.bids.capacity() * std::mem::size_of::<Bid>()
                + c.bids
                    .iter()
                    .map(|b| {
                        b.key.0.capacity()
                            + b.key.1.capacity()
                            + b.key.2.capacity()
                            + b.key.3.capacity()
                            + b.key.4.capacity()
                            + b.key.5.capacity() * std::mem::size_of::<String>()
                            + b.key.5.iter().map(|s| s.capacity()).sum::<usize>()
                            + b.installments.capacity() * std::mem::size_of::<(u32, u32)>()
                    })
                    .sum::<usize>();
            Ok(json!({"ranks":keys, "retained_bytes":owned_bytes,"bids":c.bids.len()}))
        }
        "demand" => {
            let cities: Vec<City> = read(args, "cities")?;
            let limit: u32 = read(args, "limit")?;
            if cities.len() > 512 {
                return Err("city limit".into());
            }
            Ok(Value::Array(
                cities
                    .into_iter()
                    .map(|x| shortage(x, limit))
                    .collect::<Result<Vec<_>>>()?,
            ))
        }
        "page" => c.page(args),
        "select" => c.select(args),
        "ack" => {
            let selected: usize = read(args, "selected")?;
            if c.pending != Some(selected) {
                return Err("wrong acknowledgement".into());
            }
            let outcome: &str = args["outcome"].as_str().ok_or("outcome")?;
            if !matches!(outcome, "paid" | "spent" | "refused") {
                return Err("unsupported outcome".into());
            }
            // Only immutable quote terms are memoized. The host resubmits the
            // live eligible handles after checking stock, commitments and rosters.
            c.generation = c.generation.checked_add(1).ok_or("generation exhausted")?;
            c.books_after = Some(read(args, "books")?);
            c.pending = None;
            Ok(json!(c.generation))
        }
        _ => Err("unknown recovery request".into()),
    }
}
