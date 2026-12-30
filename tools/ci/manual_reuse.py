"""Reuse a successful standalone full check of the exact tree tested by a PR."""
import argparse
import io
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlencode
from zipfile import BadZipFile, ZipFile

from gate import read_json, validate_plan
from pr_reuse import LOOKUP_ERRORS, PROOF_KEYS, WORKFLOW, positive, sha, timestamp, tree, write
from published_base import REPOSITORY, gh_api
from plan import git

MAX_PLAN_BYTES = 256 * 1024
GATE_STEPS = {
    'Fail if any required group failed, was cancelled or was skipped',
    'Verify complete timing coverage and report measured shard costs',
    'Verify the original candidate after every required check passed',
    'Upload the verified candidate record',
}


def read_plan(repository, artifact):
    endpoint = f'repos/{repository}/actions/artifacts/{artifact}/zip'
    data = subprocess.check_output(['gh', 'api', endpoint], timeout=30)
    with ZipFile(io.BytesIO(data)) as archive:
        member = archive.getinfo('test-plan.json')
        if member.file_size > MAX_PLAN_BYTES:
            raise ValueError('Oversized standalone test plan')
        return json.loads(archive.read(member))


def find(repo, repository, plan, event, current_run, *, api=gh_api, load_plan=read_plan):
    if (not REPOSITORY.fullmatch(repository or '') or not plan['full'] or plan['publish']
            or 'manual_reuse' in plan or not positive(current_run)):
        return None
    pr = event['pull_request']
    source, base = pr['head'], pr['base']
    feature, branch, tested = source['sha'], source['ref'], plan['head']
    if (source['repo']['full_name'] != repository or base['repo']['full_name'] != repository
            or not sha(feature) or not sha(base['sha'])):
        return None
    if git(repo, 'show', '-s', '--format=%P', tested).decode().split() != [base['sha'], feature]:
        return None
    tested_tree = tree(repo, tested)
    if tested_tree != tree(repo, feature):
        return None

    # Reuse applies to changes tested by the CI policy already on the target branch.
    if git(repo, 'diff', '--name-only', base['sha'], tested, '--', '.github/', 'tools/ci/',
           ':(exclude)tools/ci/test-groups.json'):
        return None

    endpoint = f'repos/{repository}/actions'
    current = api(f'{endpoint}/runs/{current_run}')
    if (current['event'] != 'pull_request' or current['head_sha'] != feature
            or current['path'] != WORKFLOW or current['head_repository']['full_name'] != repository):
        return None
    query = urlencode(dict(event='workflow_dispatch', status='success', head_sha=feature,
                           branch=branch, per_page=5))
    rows = api(f'{endpoint}/workflows/remake.yml/runs?{query}')['workflow_runs']
    for run in rows:
        run_id = run['id']
        # The plan is named by commit. First attempts have no previous plan
        # artifact or successful sibling jobs to accidentally count.
        if (not positive(run_id) or run['run_attempt'] != 1 or run['event'] != 'workflow_dispatch'
                or run['status'] != 'completed' or run['conclusion'] != 'success' or run['path'] != WORKFLOW
                or run['workflow_id'] != current['workflow_id'] or run['head_sha'] != feature
                or run['head_branch'] != branch or run['head_repository']['full_name'] != repository
                or timestamp(run['updated_at']) > timestamp(current['created_at'])
                or not any(ref['path'] == f'{repository}/.github/workflows/web-checks.yml@{feature}'
                           and ref['sha'] == feature and ref['ref'] == f'refs/heads/{branch}'
                           for ref in run.get('referenced_workflows', []))):
            continue

        jobs = api(f'{endpoint}/runs/{run_id}/attempts/1/jobs?per_page=100')['jobs']
        if not any(job['name'] == 'verify / gate' and job['status'] == 'completed'
                   and job['conclusion'] == 'success' and job['head_sha'] == feature
                   and job['run_id'] == run_id and job['run_attempt'] == 1
                   and GATE_STEPS <= {step['name'] for step in job['steps'] if step['conclusion'] == 'success'}
                   for job in jobs):
            continue
        artifacts = api(f'{endpoint}/runs/{run_id}/artifacts?per_page=100')['artifacts']
        matches = [a for a in artifacts if a['name'] == f'test-plan-{feature}' and not a['expired']
                   and positive(a['id']) and 0 < a['size_in_bytes'] <= MAX_PLAN_BYTES]
        if len(matches) != 1:
            continue
        checked = validate_plan(load_plan(repository, matches[0]['id']), feature)
        if (checked['publish'] or 'pr_reuse' in checked or 'manual_reuse' in checked
                or any(checked.get(key) != plan.get(key) for key in PROOF_KEYS)):
            continue
        return dict(run_id=run_id, attempt=1, head=feature, tree=tested_tree)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    plan = validate_plan(read_json(args.plan), os.environ['GITHUB_SHA'])
    if os.environ['GITHUB_EVENT_NAME'] != 'pull_request' or not plan['full']:
        return
    try:
        reuse = find(Path.cwd(), os.environ['GITHUB_REPOSITORY'], plan,
                     read_json(os.environ['GITHUB_EVENT_PATH']), int(os.environ['GITHUB_RUN_ID']))
    except (*LOOKUP_ERRORS, BadZipFile, OverflowError) as error:
        print(f'Standalone verification unavailable: {error}')
        return
    if reuse:
        plan['manual_reuse'] = reuse
        validate_plan(plan, os.environ['GITHUB_SHA'])
        write(args.plan, plan)
    else:
        print('No matching completed standalone full verification; run all PR checks')


if __name__ == '__main__':
    main()
