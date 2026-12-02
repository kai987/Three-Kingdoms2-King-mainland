"""Route feature-branch verification to its PR and identify covered manual attempts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode

from gate import read_json, validate_plan
from plan import git
from pr_reuse import WORKFLOW, positive, sha, tree
from published_base import BaselineUnavailable, gh_api


def open_pulls(repository, branch, api=gh_api):
    query = urlencode({'state': 'open', 'head': f"{repository.split('/')[0]}:{branch}", 'per_page': 100})
    try:
        rows = api(f'repos/{repository}/pulls?{query}')
    except BaselineUnavailable as error:
        raise RuntimeError('Could not check for an open PR; standalone verification was not started') from error
    if not isinstance(rows, list):
        raise ValueError('Cannot determine whether this branch has an open pull request')
    numbers = []
    for pr in rows:
        if (pr['state'] == 'open' and pr['head']['ref'] == branch
                and pr['head']['repo']['full_name'] == repository and positive(pr['number'])):
            numbers.append(pr['number'])
    return sorted(numbers)


def eligible_tree(repo, repository, event, plan, tested):
    validate_plan(plan, tested)
    pr = event['pull_request']
    head, base = pr['head'], pr['base']
    branch, feature = head['ref'], head['sha']
    if (not plan['full'] or plan['publish'] or plan.get('pr_reuse')
            or head['repo']['full_name'] != repository or base['repo']['full_name'] != repository
            or branch == event['repository']['default_branch'] or not positive(pr['number'])
            or not sha(feature) or not sha(base['sha'])):
        return False
    parents = git(repo, 'show', '-s', '--format=%P', tested).decode().split()
    return parents == [base['sha'], feature] and tree(repo, tested) == tree(repo, feature)


def covered_attempts(repository, pr, api=gh_api):
    head, base = pr['head'], pr['base']
    branch, feature = head['ref'], head['sha']
    endpoint = f'repos/{repository}'
    query = urlencode(dict(event='workflow_dispatch', status='in_progress', branch=branch,
                           head_sha=feature, per_page=100))
    rows = api(f'{endpoint}/actions/workflows/remake.yml/runs?{query}')['workflow_runs']
    attempts = []
    for row in rows:
        run_id, attempt = row['id'], row['run_attempt']
        if (row['event'] != 'workflow_dispatch' or row['path'] != WORKFLOW
                or row['status'] != 'in_progress' or row['head_branch'] != branch
                or row['head_sha'] != feature or row['head_repository']['full_name'] != repository
                or not positive(run_id) or not positive(attempt)):
            continue
        jobs = api(f'{endpoint}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')['jobs']
        if any(job['name'] == 'route' and job['conclusion'] == 'success'
               and job['run_id'] == run_id and job['run_attempt'] == attempt
               and any(step['name'] == 'Admit standalone verification' and step['conclusion'] == 'success'
                       for step in job['steps']) for job in jobs):
            attempts.append(f'{run_id}-{attempt}')
    if attempts:
        current = api(f"{endpoint}/pulls/{pr['number']}")
        if (current['state'] != 'open' or current['head']['sha'] != feature
                or current['base']['sha'] != base['sha'] or current['base']['ref'] != base['ref']
                or current['head']['ref'] != branch or current['head']['repo']['full_name'] != repository):
            return []
    return attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('route', 'eligible', 'covered'))
    command = parser.parse_args().command
    repository = os.environ['GITHUB_REPOSITORY']
    if command == 'route':
        branch = os.environ['GITHUB_REF_NAME']
        numbers = open_pulls(repository, branch)
        outputs = {'standalone': 'false' if numbers else 'true',
                   'branch_key': hashlib.sha256(branch.encode()).hexdigest()}
        if numbers:
            root = os.environ['GITHUB_SERVER_URL']
            links = ', '.join(f'[#{n}]({root}/{repository}/pull/{n}/checks)' for n in numbers)
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
                print(f'Follow the PR checks at {links}. If the plan is already full, follow that run. '
                      'To upgrade a scoped PR, apply the `ci-full` label. This dispatch did not run tests.',
                      file=summary)
    elif command == 'eligible':
        match = eligible_tree(Path.cwd(), repository, read_json(os.environ['GITHUB_EVENT_PATH']),
                              read_json('build/ci/test-plan.json'), os.environ['GITHUB_SHA'])
        outputs = {'eligible': 'true' if match else 'false'}
    else:
        pr = read_json(os.environ['GITHUB_EVENT_PATH'])['pull_request']
        outputs = {'attempts': json.dumps(covered_attempts(repository, pr))}
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        for key, value in outputs.items():
            print(f'{key}={value}', file=output)


if __name__ == '__main__':
    main()
