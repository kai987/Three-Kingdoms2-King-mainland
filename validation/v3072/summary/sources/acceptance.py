"""Assemble the validation result from measured files without running game commands."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / 'summary/checks'
DATA = ROOT / 'summary/data'


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def assemble():
    identity = read(CHECKS/'source-identity.json')
    ci = read(CHECKS/'github-acceptance.json')
    assert ci['head'] == identity['final_tool_head'] and ci['full'] and not ci['publish']
    assert all(not ci['required_job_statuses'][key] for key in ('failed','cancelled','missing'))
    assert len(ci['offline_evidence_step']['new_tests']) == 4
    assert ci['required_job_statuses']['passed']
    assert ci['browser_total'] and ci['native_tests_passed']
    historical = read(CHECKS/'execution-counts.json')
    assert historical['entered'] == historical['committed'] == historical['sealed'] == 8
    old = read(DATA/'six-arm-comparison.json')
    effects = {'D/'+arm: dict(status=row['old']['status'], regressions=len(row['old']['regressions']))
               for arm,row in old['gates'].items()}
    assert effects == {'D/P': dict(status='rejected', regressions=2), 'D/B': dict(status='rejected', regressions=4)}
    with (DATA/'n2-cargo-groups.csv').open(encoding='utf8') as file:
        rows = list(csv.DictReader(file))
    counts = {name: sum(int(row['delta']) for row in rows if row['category']==name)
              for name in sorted({row['category'] for row in rows})}
    assert len(rows)==47 and counts=={'D_only':1636,'P_only':-557,'comparison_reference_only':0,'matched':-133}
    assert read(DATA/'purchase-and-dispatch.json')['status']=='closed'
    assert all(value['status']=='closed' for value in read(DATA/'domestic-branches.json').values())
    assert all(value['status']=='closed' for value in read(DATA/'procurement-candidates.json').values())
    assert read(CHECKS/'inherited-offline.json')['status']=='passed'
    ordered = read(CHECKS/'ordered-equivalence.json')
    assert all(len(arm)==4 and all(command['status']=='passed' for command in arm) for arm in ordered.values())
    pre = read(ROOT/'preflight/v3072-preflight-final.json')
    assert pre['status']=='passed' and pre['executions']['runners']==8 and pre['executions']['entered']==6
    stage = dict(
        schema='tk2-v3072-domestic-transfer-acceptance-v1', production_source='passed',
        observer_coverage_and_transparency='passed', historical_actuals_and_equivalence='passed',
        historical_execution=dict(entered=8,committed=8,sealed=8,failed=historical.get('failed',0),
            rolled_back=historical.get('rolled_back',0),retried=historical.get('retried',0),
            captured_executed_files=historical['executed_files_verified_against_producer']),
        preflight_local=pre['executions'], domestic_entry_preview_and_transfer='closed',
        regional_procurement_selected_path_and_candidates='closed', earlier_economy_rng_policy='partial',
        inherited_reference_reconciliation='passed', inherited_n2_groups=dict(count=len(rows), deltas=counts),
        prior_effect=effects, default_rules={'306':'off','3062':'off','307':'off'},
        historical_wait_completions=0, new_stationary_receipt_count=4, original_requests_failed=4,
        D160_terminal_credit=3400000, counterfactual='not_run', natural='not_run',
        complete_economic_admission='not_evaluated', release='not_run', deployment='not_run',
        final_tools_ci=dict(status='passed', **{key: ci[key] for key in ('run','attempt','head','full','publish','url')},
            job_statuses=ci['required_job_statuses'], build_artifact_id=ci['build_artifact']['remote']['id'],
            verified_candidate=ci['build_artifact']['verified']))
    write(CHECKS/'stage-status.json', stage)
    python = ci['rule_execution']['by_backend']['python']
    rust = ci['rule_execution']['by_backend']['rust']
    soak = ci['soak_actual_execution_totals']
    skip = [name for group in ci['rule_execution']['by_job'].values() for name in group['skip_details']]
    wasm = ci['actual_build_runtime']
    candidate = ci['build_artifact']['verified']
    status = ci['required_job_statuses']
    offline = ci['offline_evidence_step']
    cases = ci['browser_cases']
    resupply = sum(row['status']=='passed' for row in ci['resupply'])
    jobs = {key:len(value) for key,value in status.items()}
    new_tests = '\n'.join('- `'+name+'`' for name in offline['new_tests'])
    technical = f"""# 最终工具 CI

在已推送的 `{ci['head']}` 上执行第 {ci['attempt']} 次完整手动验证，实际计划为 `force_full=true`、`publish=false`。[GitHub Actions]({ci['url']})

| 验证项 | 实际结果 |
| --- | --- |
| 作业 | {jobs['passed']} 通过，{jobs['skipped']} 按计划跳过，{jobs['failed']} 失败，{jobs['cancelled']} 取消，{jobs['missing']} 缺失 |
| 证据登记 | {len(offline['tests'])} 项通过，本轮新增 {len(offline['new_tests'])} 项 |
| Python 战役 | {python['passed']:,} 通过，{python['skipped']} 按后端条件跳过 |
| Rust 战役 | {rust['passed']:,} 通过，{rust['skipped']} 跳过 |
| 原生 Rust | {ci['native_tests_passed']:,} 项通过，并通过格式和 Clippy 检查 |
| Rust/WASM 向量 | {wasm['wasm_vectors']:,} 项通过 |
| Pyodide | {wasm['pyodide']['pyodide']}，{wasm['pyodide']['requests']} 条真实请求，与 CPU 重放结果相等 |
| Node | {ci['node_test_scripts']} 个交互与源码测试脚本 |
| 桌面与触控浏览器 | 桌面 {cases['desktop-chromium']} 次，触控 {cases['touch-chromium']} 次。共 {ci['browser_shards']} 个分片，较早失败的测试尝试 {ci['browser_earlier_failed_attempts']} 次 |
| 专项浏览器补给 | {resupply} 次通过，{len(ci['resupply'])-resupply} 次按现有条件跳过 |
| 战役长程回归 | {soak['execution_jobs']} 个执行分片，{soak['physical_backend_legs']} 条后端执行，完成 {soak['completed']:,} 个后端旬 |

{jobs['skipped']} 个按计划跳过的作业为完整验证模式下的 docs-only 检查和已由矩阵代替的局部检查。Python 按后端条件跳过的项目来自实际日志。详细检查见 [测试通过及跳过记录](../checks/github-acceptance.json)。

{chr(10).join('- `'+row+'`' for row in skip)}

浏览器分片和最终 gate 核对了 Web 构建作业产生的同一候选 `{candidate['artifact_id']}`，归档 SHA-256 为 `{candidate['archive_sha256']}`，内容 SHA-256 为 `{candidate['content_sha256']}`。向量实际读取 Git 中的 `{wasm['wasm_vector_input']['path']}`，SHA-256 为 `{wasm['wasm_vector_input']['sha256']}`。Linux 第二份重建经过跨平台清单检查，SHA-256 为 `{wasm['wasm_cross_host_build']['rebuilt_sha256']}`。该重建产物未单独执行向量。Pyodide 与浏览器使用 Web 构建候选，含当前默认玩法和原有粮道救援检查。307 的候选机制仍使用既有 Python/Rust 回归与封存原账验证。V3.0.7.2 只新增验证工具及其运行证据。

## 本轮新增的实际测试

{new_tests}

[执行日志](../checks/github-offline-step.log) · [实际计划](../checks/github-test-plan.json) · [候选身份](../checks/verified-candidate.json) · [原生二进制清单](../checks/native-binary-inspection.json) · [浏览器用例](../checks/github-browser-case-sets.json) · [长程验证](../checks/github-soak-index.json)
"""
    (ROOT/'summary/docs/technical.md').write_text(technical, encoding='utf8')


if __name__=='__main__':
    assemble()
