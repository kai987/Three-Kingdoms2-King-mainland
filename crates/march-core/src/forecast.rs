//! Read-only grain forecasts. All cities in a request see the same planning instant.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};

#[derive(Deserialize)]
struct City {
    grain: u64,
    // Optional for legacy batches with one common ceiling.
    limit: Option<u64>,
    // Regular harvest, residents, reserves, stationed, frontier, strategic target.
    policy: Option<(u32, u32, u32, u32, bool, u64)>,
    booked: u64,
    fixed: u32,
    safety: u64,
    rations: u32,
    wages: u32,
    #[serde(default)]
    late: u64,
    // Each month-end supplies (harvest including bonuses, new monthly rations, climate loss).
    months: Vec<[u32; 3]>,
    // Each turn supplies ordinary receipts and any pre-meal wharf receipts.
    #[serde(default)]
    receipts: Vec<[u32; 2]>,
    // Sparse ledgers in the campaign planner. Deliveries settle after the
    // meal, dock receipts before it. The old dense ABI remains supported.
    ledger: Option<Ledger>,
}

#[derive(Deserialize)]
struct Ledger {
    turns: usize,
    #[serde(default)]
    inbound: Vec<(usize, u32)>,
    #[serde(default)]
    docks: Vec<(usize, u32)>,
}

impl Ledger {
    fn expand(&self, city: &mut City) -> Result<()> {
        if self.turns > 360 || !city.receipts.is_empty() || city.late != 0 {
            return Err("Invalid grain ledger".into());
        }
        city.receipts.resize(self.turns, [0, 0]);
        for (col, entries) in [&self.inbound, &self.docks].into_iter().enumerate() {
            for &(day, amount) in entries {
                if let Some(row) = day.checked_sub(1).and_then(|i| city.receipts.get_mut(i)) {
                    row[col] = row[col]
                        .checked_add(amount)
                        .ok_or("Grain receipt overflow")?;
                } else if col == 0 && day > self.turns {
                    city.late += u64::from(amount);
                }
            }
        }
        Ok(())
    }

    fn timely(&self, first: Option<usize>) -> u64 {
        let due = first.filter(|&d| d != 0).unwrap_or(self.turns);
        let before = self.docks.iter().filter(|&&(day, _)| day <= due);
        let after = self
            .inbound
            .iter()
            .filter(|&&(day, _)| first.map_or(day <= self.turns, |d| day < d));
        before
            .chain(after)
            .map(|&(_, amount)| u64::from(amount))
            .sum()
    }
}

#[derive(Deserialize)]
struct Batch {
    opening: usize,
    limit: u32,
    cities: Vec<City>,
    // Reports rank shortages in the first three installments. They do not
    // simulate a subsequent transfer or need the full projected balances.
    #[serde(default)]
    report: bool,
}

fn meal(stock: u64, before: u64, harvest: u64, due: u64, limit: u64) -> (u64, u64) {
    // A damaged store blocks new arrivals but never confiscates existing excess.
    let available = (stock + before + harvest).min(stock.max(limit));
    (available.saturating_sub(due), due.saturating_sub(available))
}

fn forecast(mut city: City, opening: usize, limit: u64, report: bool) -> Result<Value> {
    let ledger = city.ledger.take();
    if let Some(book) = &ledger {
        book.expand(&mut city)?;
    }
    if city.months.len() != (opening + city.receipts.len()) / 3 {
        return Err("Forecast month inputs differ from horizon".into());
    }
    let limit = city.limit.unwrap_or(limit);
    let initial = city.grain.saturating_sub(city.booked);
    let mut stock = initial;
    let mut adverse = initial;
    let mut rations = u64::from(city.rations);
    let mut zero = (city.grain == 0 && city.fixed > 0).then_some(0);
    let mut risk_day = None;
    let mut extra_gap = 0u64;
    let mut running = 0i64;
    let mut reserve = 0;
    let turns = city.receipts.len();
    let mut rows = Vec::with_capacity(if report { 0 } else { turns });
    let mut urgent = [0; 3];
    let mut months = city.months.into_iter();
    for (index, [after, before]) in city.receipts.into_iter().enumerate() {
        let installment = ((opening + index) % 3 + 1) as u64;
        let mut harvest = 0;
        let mut loss = 0;
        let mut wages = 0;
        if installment == 3 {
            let [income, next_rations, climate_loss] = months.next().ok_or("Missing month")?;
            if climate_loss > income {
                return Err("Climate loss exceeds harvest".into());
            }
            harvest = u64::from(income);
            loss = u64::from(climate_loss);
            rations = u64::from(next_rations);
            wages = u64::from(city.wages);
        }
        let due = rations * installment / 3 - rations * (installment - 1) / 3 + wages;
        running += due as i64 - harvest as i64;
        reserve = reserve.max(running);
        let (settled, missing) = meal(stock, before.into(), harvest, due, limit);
        stock = (settled + u64::from(after)).min(settled.max(limit));
        if missing > 0 {
            zero.get_or_insert(index + 1);
        }
        let (low, deficit) = meal(adverse, before.into(), harvest - loss, due, limit);
        adverse = (low + u64::from(after)).min(low.max(limit));
        if deficit > missing && city.fixed > 0 {
            risk_day.get_or_insert(index + 1);
            extra_gap = (extra_gap + deficit - missing).min(u64::from(city.fixed));
        }
        if report {
            if let Some(gap) = urgent.get_mut(index) {
                *gap = missing;
            }
        } else {
            rows.push([harvest, due, missing, settled]);
        }
    }
    let tail = if turns == 0 {
        0
    } else {
        city.safety.saturating_sub(stock).saturating_sub(city.late)
    };
    let mut result = json!([
        zero,
        reserve,
        tail,
        limit.saturating_sub(initial),
        risk_day.map(|day| (day, extra_gap)),
        if report { json!(urgent) } else { json!(rows) }
    ]);
    if let Some((regular, civilians, reserves, stationed, frontier, target)) = city.policy {
        // Keep the signed balance until the final clamp. Wartime availability
        // uses actual stock, exports use uncommitted stock only.
        let (active_rate, reserve_rate) = if frontier { (30, 30) } else { (18, 9) };
        let spare = (i128::from(regular) - i128::from(civilians) - i128::from(city.wages)) * 100
            - i128::from(reserves) * reserve_rate;
        let local = spare.max(0) / active_rate;
        let bonus = city.grain.saturating_sub(u64::from(city.fixed));
        let wartime = (spare + i128::from(bonus) * 100).max(0) / active_rate;
        let allocation = if frontier {
            i128::from(reserves)
        } else {
            (spare - i128::from(stationed) * active_rate).max(0) / (active_rate - reserve_rate)
        };
        let floor = u64::from(city.fixed).max(reserve as u64) + extra_gap;
        let values = json!([
            local as u64,
            wartime as u64,
            (i128::from(stationed) - local).max(0) as u64,
            allocation as u64,
            active_rate as u64,
            reserve_rate as u64,
            floor,
            initial.saturating_sub(city.fixed.into()),
            initial.saturating_sub(city.safety),
            initial.saturating_sub(target),
            initial.saturating_sub(floor)
        ]);
        result.as_array_mut().unwrap().push(values);
    }
    if let Some(book) = ledger {
        result
            .as_array_mut()
            .unwrap()
            .push(json!(book.timely(zero)));
    }
    Ok(result)
}

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let batch = Batch::deserialize(request).map_err(|e| e.to_string())?;
    if batch.opening > 2 {
        return Err("Invalid opening installment".into());
    }
    crate::parallel::ordered(batch.cities, 32, move |city| {
        forecast(city, batch.opening, batch.limit.into(), batch.report)
    })
}
