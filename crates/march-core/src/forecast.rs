//! Read-only grain forecasts. All cities in a request see the same planning instant.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};

#[derive(Deserialize)]
struct City {
    grain: u64,
    // Optional for legacy batches with one common ceiling.
    limit: Option<u64>,
    booked: u64,
    fixed: u32,
    safety: u64,
    rations: u32,
    wages: u32,
    late: u64,
    // Each month-end supplies (harvest including bonuses, new monthly rations, climate loss).
    months: Vec<[u32; 3]>,
    // Each turn supplies ordinary receipts and any pre-meal wharf receipts.
    receipts: Vec<[u32; 2]>,
}

#[derive(Deserialize)]
struct Batch {
    opening: usize,
    limit: u32,
    cities: Vec<City>,
}

fn meal(stock: u64, before: u64, harvest: u64, due: u64, limit: u64) -> (u64, u64) {
    // A damaged store blocks new arrivals but never confiscates existing excess.
    let available = (stock + before + harvest).min(stock.max(limit));
    (available.saturating_sub(due), due.saturating_sub(available))
}

fn forecast(city: City, opening: usize, limit: u64) -> Result<Value> {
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
    let mut rows = Vec::with_capacity(city.receipts.len());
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
        rows.push([harvest, due, missing, settled]);
    }
    let tail = if rows.is_empty() {
        0
    } else {
        city.safety.saturating_sub(stock).saturating_sub(city.late)
    };
    Ok(json!([
        zero,
        reserve,
        tail,
        limit.saturating_sub(initial),
        risk_day.map(|day| (day, extra_gap)),
        rows
    ]))
}

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let batch = Batch::deserialize(request).map_err(|e| e.to_string())?;
    if batch.opening > 2 {
        return Err("Invalid opening installment".into());
    }
    batch
        .cities
        .into_iter()
        .map(|city| forecast(city, batch.opening, batch.limit.into()))
        .collect::<Result<Vec<_>>>()
        .map(Value::Array)
}
