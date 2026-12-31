//! Whole-route projections for a single read of a supply price book.
//! DAY is the common multiple of 1000 * [644, 560, 460, 322, 483].
//! Split only at midnight. Rations round once, cargo exposure once per day.
use crate::Result;
use serde::Deserialize;
use serde_json::{json, Value};

const DAY: u64 = 38_640_000;
type Route = (u32, Vec<[u32; 4]>);

pub(crate) fn batch(request: &Value) -> Result<Value> {
    let routes = Vec::<Route>::deserialize(&request["routes"]).map_err(|e| e.to_string())?;
    let mut days_left = 250_000;
    let mut results = Vec::with_capacity(routes.len());
    for (wait, parts) in routes {
        let mut rates = Vec::new();
        let (mut left, mut meals, mut cargo, mut daily) = (DAY, 0_u64, 0_u64, 0_u64);
        for [work, speed, food, loss] in parts {
            let divisor = u64::from(speed) * 1000;
            if divisor == 0 || !DAY.is_multiple_of(divisor) {
                return Err("Unsupported travel speed".into());
            }
            let mut time = u64::from(work) * (DAY / divisor);
            while time > 0 {
                let take = time.min(left);
                let cost = take * u64::from(loss);
                meals = meals
                    .checked_add(take * u64::from(food))
                    .ok_or("Meal overflow")?;
                cargo = cargo.checked_add(cost).ok_or("Cargo overflow")?;
                daily += cost;
                left -= take;
                time -= take;
                if left == 0 {
                    if days_left == 0 {
                        return Err("Weather projection too large".into());
                    }
                    days_left -= 1;
                    rates.push(daily / DAY);
                    daily = 0;
                    left = DAY;
                }
            }
        }
        if left < DAY {
            meals = meals
                .checked_add(left * u64::from(wait))
                .ok_or("Rest overflow")?;
            rates.push(daily / DAY);
        }
        results.push(json!([meals / DAY, cargo / DAY, rates]));
    }
    Ok(Value::Array(results))
}
