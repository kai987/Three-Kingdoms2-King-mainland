# 复算

使用本归档 checks 中指定的开发提交。上一轮输入是 V3.0.8.1 归档提交 9dfdff44875a16c8bb61249a89957a891ff15312 中的 validation/v3081，先用其 SHA256SUMS 核对。PRIOR 指向该目录，THIS 指向本轮归档的 validation/v3082，OUT 指向新的输出目录。复算之前从开发源码根目录运行。

~~~sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
for line in 1 2 3; do
  python3 -B tools/economy-balance/v3082_screen.py "$PRIOR/raw" "$OUT/line$line" "$line"
done
python3 -B tools/economy-balance/v3082_orders.py "$PRIOR" "$OUT/orders"
python3 -B tools/economy-balance/v3082_holdout.py "$THIS/raw/holdout" --analyze-to "$OUT/independent-data"
~~~

重新运行自然观战使用 v3082_holdout.py "$OUT/holdout"；各臂从同一开局走 108 旬。复算独立种子的三条线路时将 v3082_screen.py 的第一个参数换成 "$THIS/raw"。decisions.jsonl.gz 按运行时的调用顺序保存报价输入，同一旬同一餐次可有多次决策，次数不能作为独立战局数。正式规则没有使用事后真实餐次筛选订单。

在同一批新种子账目中，对每一笔可确认重复的订单，再从原提交前重走正式交易和实验性一次拒绝两条路径。两次复放均跟到原订单最后一个餐次；后续 AI 仍可重新购买、调拨和行动。拒绝同一报价只在隔离实验脚本内生效。运行下列命令时，第二条命令以第一条产生的独立结果为输入，并重用前述历史逐单复放和三条线路记录。
~~~sh
python3 -B tools/economy-balance/v3082_orders.py "$THIS" "$OUT/independent-orders"
python3 -B tools/economy-balance/v3082_report.py "$THIS/raw" "$OUT/independent-data"
~~~
