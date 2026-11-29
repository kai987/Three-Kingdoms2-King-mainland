# 复算说明

将本归档分支和开发分支取到同一 Git 仓库。以下环境变量使用自己的绝对路径。归档分支已有原 `validation/v306`。源开发工作树使用 `d26052140abf04104cfaa9f8a5c2230751fa3d90`，旧基线工作树使用 `3e57aa98dab33c849c4f3eeb796e055bf0e527e9`。老账历史追踪工作树固定在 `e5c1c8c9fa9755fe9cc93ad7456076d54308379f`。保存文件应直接从固定路径导入。

```sh
archive=/absolute/path/to/archive-worktree
developer=/absolute/path/to/v3061-developer-worktree
baseline=/absolute/path/to/v306-base-worktree
historical=/absolute/path/to/v306-execution-worktree
scratch="$(mktemp -d)"
bundle="$archive/validation/v3061"
prior="$archive/validation/v306"
tools="$bundle/summary/sources"

(cd "$prior" && shasum -a 256 -c SHA256SUMS.txt)
(cd "$bundle" && shasum -a 256 -c SHA256SUMS.txt)
python3.13 -B "$tools/derive_diagnosis.py" "$prior" "$baseline" "$scratch/data"
diff -u "$bundle/summary/data/original-analysis.json" "$scratch/data/original-analysis.json"
```

`verify_diagnosis.py` 使用原始流水独立重验置于目录中的侧录、历史收据及派生账目。运行会重写派生校验文件，建议把 V3.0.6.1 目录复制到临时目录测算。既有观测文件即可复算，无需推进游戏。

```sh
cp -R "$bundle" "$scratch/v3061"
python3.13 -B "$tools/verify_diagnosis.py" "$prior" "$scratch/v3061" "$developer"
```

如需精确重建两个已登记节点，历史工作树应在原固定版本且源码无修改。需使用计划中记录的 Python、ARM64 Rust 后端、原构建原生库 SHA-256 和 `PYTHONHASHSEED=0`。跨机器时可以直接复核已保存的侧录与回执。新工作区的落盘位置必须为空。

```sh
cd "$historical"
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3.13 -B "$tools/replay_decision_nodes.py" "$prior" N2-on "$scratch/replay/N2-on" --preflight
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3.13 -B "$tools/replay_decision_nodes.py" "$prior" N2-on "$scratch/replay/N2-on"
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3.13 -B "$tools/replay_decision_nodes.py" "$prior" N3-on "$scratch/replay/N3-on"
```

浏览器与请求性能使用同一份派生可信 fixture。正式读档、查询和导出均通过应用界面或既有 API。

```sh
cd "$developer"
mkdir "$scratch/browser"
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
node tools/browser-tests/node_modules/@playwright/test/cli.js install chromium
python3.13 -B game/build_web.py --output "$scratch/browser/site" > "$scratch/browser/build.log"
PYTHONPATH=source:tests MARCH_CORE_BACKEND=rust python3.13 -B -c 'import json,sys; from pathlib import Path; from test_remake_army_ration_budget import historical_return_game; Path(sys.argv[1]).write_text(json.dumps(historical_return_game(player=True).export_save(compact=True), ensure_ascii=False), encoding="utf-8")' "$scratch/browser/player.tk2.json"
python3.13 -B "$tools/serve_return_browser.py" "$developer" "$scratch/browser"
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3.13 -B "$tools/measure_return_request.py" measure "$baseline" "$developer" "$scratch/browser/player.tk2.json" "$scratch/performance.json"
```

[当前 CI 证据包](../checks/github-inputs.zip) 含已取得的 GitHub 日志和报告。先校验 ZIP 与成员摘要。Python 3.13 加 PyYAML 可从提交重新取得期望的工作流矩阵。已有证据可脱机验算。

```sh
unzip "$bundle/summary/checks/github-inputs.zip" -d "$scratch/github"
cp "$bundle/summary/checks/local-focused-tests.log" "$scratch/"
python3.13 -B "$tools/verify_github.py" "$scratch/github" "$scratch" --head d26052140abf04104cfaa9f8a5c2230751fa3d90 --run 46293989035 --attempt 1
```
