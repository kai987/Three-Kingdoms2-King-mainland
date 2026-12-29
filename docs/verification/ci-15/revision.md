# Checkout dependency correction

The [first candidate run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52555269388) failed in Rust shard 2 and Python shards 2 and 6. See [the job errors](52555269388/errors.json) and [raw step outcomes](52555269388/jobs.json). The final gate correctly failed. This run is charged separately in usage.csv and excluded from passing medians.

Two consumers need the same files as the full web build. The terrain tests load approved original map inputs, including road-centers-before-junctions.png. The minimal default scenario release also invokes the terrain preflight and includes map detail tiles. Group both test modules with the full inventory readers on each backend. Check their membership before scheduling and after changing weights. The media filters, weight samples and execution limits are unchanged.

The initial control remains the first A, with the failed candidate slot replaced by a complete workflow. No successful B measurement was made on the first revision. The final paired series uses one fixed candidate. The first A and replacement B have a longer separation because of the correction. The supplemental local tests run both consumer modules on both backends, then check the remaining reduced checkout in isolation.
