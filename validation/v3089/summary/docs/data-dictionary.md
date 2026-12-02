# 核账口径

xuantu-turns.csv 每行对应一次真实玄菟供餐和同旬资金、采购、交付。remaining_eta 是剩余旬数；original_eta、deadline 和 actual_delivery_turn 是游戏回合编号。实收后该队的在途行留空。

xuantu-decisions.csv 只记录调度器进入实际提交入口的请求；accepted 对应实际成交，扣金、仓储和命令书分别取执行前后的值。未到达的在途货物不能加到城仓。

holdout-comparison.csv 的缺粮城旬为城市实际供餐不足记录数，未付粮为应付减实付。重复采购和重复发运限于能够核对同一需求、期限和收据的城市调度订单，未覆盖的交易不作重复认定。

support_books 包括粮食市场采购、运粮发运及已记录的直接军粮接济，all_books 是所有命令支出。convoy_rationed_person_days 是押运人员消耗口粮的逐日人次数。粮食计量均为游戏粮点。

观战控制组和默认关闭组使用独立代码检出。开启候选后的战斗、兵力与需求都可以分化，比较必须同时查看应付、实付和实际未付粮。
