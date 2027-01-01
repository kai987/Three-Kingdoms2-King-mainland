//! One bounded helper per native process. Workers own only immutable inputs;
//! the caller alone handles the ABI, campaign state and ordered result merge.
use crate::Result;
use serde_json::Value;

#[cfg(not(target_arch = "wasm32"))]
mod native {
    use std::sync::{mpsc, OnceLock};

    type Job = Box<dyn FnOnce() + Send>;
    static HELPER: OnceLock<Option<mpsc::SyncSender<Job>>> = OnceLock::new();

    pub(super) fn submit(job: Job) {
        let queue = HELPER.get_or_init(|| {
            if std::thread::available_parallelism().ok()?.get() < 2 {
                return None;
            }
            let (tx, rx) = mpsc::sync_channel::<Job>(1);
            std::thread::Builder::new()
                .name("campaign-quotes".into())
                .spawn(move || {
                    for task in rx {
                        task();
                    }
                })
                .ok()?;
            Some(tx)
        });
        match queue {
            Some(tx) => {
                if let Err(mpsc::TrySendError::Full(run) | mpsc::TrySendError::Disconnected(run)) =
                    tx.try_send(job)
                {
                    run();
                }
            }
            None => job(),
        }
    }
}

pub(crate) fn ordered<T, F>(items: Vec<T>, threshold: usize, f: F) -> Result<Value>
where
    T: Send + 'static,
    F: Fn(T) -> Result<Value> + Clone + Send + 'static,
{
    #[cfg(not(target_arch = "wasm32"))]
    if items.len() >= threshold {
        let mut left = items;
        let right = left.split_off(left.len().div_ceil(2));
        let (tx, rx) = std::sync::mpsc::channel();
        let job = f.clone();
        native::submit(Box::new(move || {
            let _ = tx.send(right.into_iter().map(job).collect::<Result<Vec<_>>>());
        }));
        let first = left.into_iter().map(f).collect::<Result<Vec<_>>>();
        let last = rx.recv().map_err(|_| "Batch helper stopped")?;
        let mut rows = first?;
        rows.extend(last?);
        return Ok(Value::Array(rows));
    }
    // Browser workers partition large batches before entering this WASM instance.
    #[cfg(target_arch = "wasm32")]
    let _ = threshold;
    items
        .into_iter()
        .map(f)
        .collect::<Result<Vec<_>>>()
        .map(Value::Array)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn uneven_batches_keep_input_and_error_order() {
        let jobs = (0..65).collect::<Vec<i32>>();
        assert_eq!(
            ordered(jobs.clone(), 8, |x| Ok(x.into())).unwrap(),
            serde_json::json!(jobs)
        );
        assert_eq!(
            ordered(jobs, 8, |x| if x == 1 || x == 58 {
                Err(x.to_string())
            } else {
                Ok(x.into())
            }),
            Err("1".into())
        );
    }
}
