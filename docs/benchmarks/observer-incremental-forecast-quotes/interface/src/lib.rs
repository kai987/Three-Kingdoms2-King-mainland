//! Isolated measurement WASM. Has no order, game, RNG or save entry point.
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};

#[link(wasm_import_module = "perf")]
extern "C" {
    fn now() -> f64;
}
fn clock() -> f64 {
    unsafe { now() }
}
thread_local! { static TIMES: RefCell<[f64;4]> = const { RefCell::new([0.;4]) }; }
#[no_mangle]
pub extern "C" fn metric(i: usize) -> f64 {
    TIMES.with(|t| t.borrow()[i])
}
const BYTES: usize = 512 * 1024;
const MAX_ROWS: usize = 8192;
type Row = [i32; 6];
type Aggregate = [i64; 9];

#[derive(Default)]
struct Probe {
    generation: Option<i32>,
    rows: BTreeMap<(i32, i32), Row>,
    cities: BTreeMap<i32, Aggregate>,
}
impl Probe {
    fn apply(&mut self, kind: i32, r: Row, sign: i64, changed: &mut BTreeSet<i32>) {
        // Columns: warehouse, gold, reserves, market, active troops, convoy commitment,
        // gross inbound cargo, granary hold, local governor-policy floor.
        let [city, a, b, c, d, e] = r;
        let mut add = |city: i32, col: usize, v: i64| {
            if city >= 0 {
                changed.insert(city);
                self.cities.entry(city).or_default()[col] += sign * v;
            }
        };
        match kind {
            1 => {
                for (col, v) in [a, b, c, d].into_iter().enumerate() {
                    add(city, col, v.into())
                }
                add(city, 8, e.into())
            }
            2 => {
                if b != 0 && c != 0 && d == 0 {
                    add(city, 4, a.into())
                }
            }
            3 => {
                add(city, 5, i64::from(b) + i64::from(c));
                if d != 0 {
                    add(a, 6, b.into())
                }
            }
            4 => add(city, 7, i64::from(a) + i64::from(b)),
            _ => unreachable!(),
        }
    }
    fn update(&mut self, words: &[i32]) -> Option<Vec<i64>> {
        if words.len() < 5 || (words.len() - 5) % 8 != 0 || words[0] != 1 {
            return None;
        }
        let (op, gen, books, receipt) = (words[1], words[2], words[3], words[4]);
        if op == 2 {
            if self.generation != Some(gen) || words.len() != 5 {
                return None;
            }
            *self = Self::default();
            return Some(vec![gen.into(), 0, 0]);
        }
        if (op == 0 && (gen != 0 || self.generation.is_some() || receipt != 0))
            || (op == 1
                && (self.generation.and_then(|n| n.checked_add(1)) != Some(gen)
                    || !(1..=3).contains(&receipt)))
            || !matches!(op, 0 | 1)
            || books < 0
        {
            return None;
        }
        let mut changed = BTreeSet::new();
        for raw in words[5..].chunks_exact(8) {
            let kind = raw[0].checked_abs()?;
            if !(1..=4).contains(&kind) || raw[1] < 0 || raw[2..].iter().any(|&i| i < -1) {
                return None;
            }
            let key = (kind, raw[1]);
            if let Some(old) = self.rows.remove(&key) {
                self.apply(kind, old, -1, &mut changed)
            }
            if raw[0] > 0 {
                if self.rows.len() >= MAX_ROWS {
                    return None;
                }
                let new = raw[2..].try_into().ok()?;
                self.apply(kind, new, 1, &mut changed);
                self.rows.insert(key, new);
            }
        }
        self.generation = Some(gen);
        let start = clock();
        let mut response = vec![gen.into(), books.into(), self.rows.len() as i64];
        for city in changed {
            response.push(city.into());
            response.extend_from_slice(&self.cities[&city]);
        }
        TIMES.with(|t| t.borrow_mut()[2] = clock() - start);
        Some(response)
    }
}
thread_local! {
    static PROBE:RefCell<Probe>=RefCell::new(Probe::default());
    static INPUT:RefCell<Vec<u8>>=RefCell::new(vec![0;BYTES]);
    static OUTPUT:RefCell<Vec<u8>>=const {RefCell::new(Vec::new())};
}
#[no_mangle]
pub extern "C" fn input() -> *mut u8 {
    INPUT.with(|v| v.borrow_mut().as_mut_ptr())
}
#[no_mangle]
pub extern "C" fn output() -> *const u8 {
    OUTPUT.with(|v| v.borrow().as_ptr())
}
#[no_mangle]
pub extern "C" fn exchange(n: usize, binary: bool) -> i32 {
    if n > BYTES {
        return -1;
    }
    TIMES.with(|t| *t.borrow_mut() = [0.; 4]);
    let begin = clock();
    let decoded = INPUT.with(|buf| {
        let b = buf.borrow();
        if binary {
            if n % 4 != 0 {
                return None;
            }
            Some(
                b[..n]
                    .chunks_exact(4)
                    .map(|p| i32::from_le_bytes(p.try_into().unwrap()))
                    .collect(),
            )
        } else {
            serde_json::from_slice::<Vec<i32>>(&b[..n]).ok()
        }
    });
    let Some(words) = decoded else { return -1 };
    let parsed = clock();
    let result = PROBE.with(|s| s.borrow_mut().update(&words));
    let Some(out) = result else {
        // Failed frames discard the entire derived context. The host may initialize again.
        PROBE.with(|s| *s.borrow_mut() = Probe::default());
        return -1;
    };
    let applied = clock();
    let bytes = if binary {
        out.into_iter().flat_map(i64::to_le_bytes).collect()
    } else {
        serde_json::to_vec(&out).unwrap()
    };
    let size = bytes.len() as i32;
    OUTPUT.with(|v| *v.borrow_mut() = bytes);
    TIMES.with(|t| {
        let mut t = t.borrow_mut();
        t[0] = parsed - begin;
        t[1] = applied - parsed - t[2];
        t[3] = clock() - applied;
    });
    size
}
