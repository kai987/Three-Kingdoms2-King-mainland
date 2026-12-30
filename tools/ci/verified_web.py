"""Publish a verified candidate's identity and retrieve that exact archive for Pages."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from gate import SHA, read_json, reused_verification, validate_plan, verify_artifact, verify_jobs
from published_base import REPOSITORY, gh_api


SCHEMA = 'tk2-verified-candidate-v1'
DIGEST = re.compile(r'[0-9a-f]{64}')
RECORD_FIELDS = {'schema', 'commit', 'run_id', 'attempt', 'artifact_id',
                 'archive_sha256', 'content_sha256'}


def validate_record(record, *, head, run_id, attempt):
    if (not isinstance(record, dict) or set(record) != RECORD_FIELDS
            or record['schema'] != SCHEMA):
        raise ValueError('Unknown verified candidate record')
    if (not isinstance(record['commit'], str) or not SHA.fullmatch(record['commit'])
            or record['commit'] != head
            or any(type(record[key]) is not int or record[key] < 1
                   for key in ('run_id', 'attempt', 'artifact_id'))
            or (record['run_id'], record['attempt']) != (run_id, attempt)):
        raise ValueError('Verified candidate does not belong to this commit and run attempt')
    if any(not isinstance(record[key], str) or not DIGEST.fullmatch(record[key])
           for key in ('archive_sha256', 'content_sha256')):
        raise ValueError('Verified candidate lacks a valid SHA-256 digest')
    return record


def candidate_identity(*, head, run_id, attempt, artifact_id, archive_sha256, content_sha256):
    return validate_record(
        dict(schema=SCHEMA, commit=head, run_id=run_id, attempt=attempt,
             artifact_id=artifact_id, archive_sha256=archive_sha256, content_sha256=content_sha256),
        head=head, run_id=run_id, attempt=attempt,
    )


def make_record(root, **inputs):
    record = candidate_identity(**inputs)
    verify_artifact(root, record['commit'], record['content_sha256'])
    return record


def confirm_parity(directory, repository, *, api=gh_api, **inputs):
    """Bind a successful post-replay byte check to the still-live immutable artifact."""
    expected = candidate_identity(**inputs)
    plan = validate_plan(read_json(directory / 'test-plan.json'), expected['commit'])
    if not plan['full'] or plan['publish'] or reused_verification(plan) or expected['attempt'] != 1:
        raise ValueError('Parity confirmation requires a fresh, non-publishing full run')
    needs = read_json(directory / 'needs.json')
    verify_jobs(plan, needs)
    raw = needs['wasm-parity'].get('outputs', {}).get('checked_candidate')
    if not isinstance(raw, str) or not raw:
        raise ValueError('Missing post-replay candidate verification')
    checked = json.loads(raw)
    validate_record(checked, head=expected['commit'], run_id=expected['run_id'], attempt=1)
    if checked != expected:
        raise ValueError('Parity verification differs from the original build')
    verify_metadata(expected, api(artifact_endpoint(repository, expected)))
    return expected


def verify_metadata(record, artifact):
    if (artifact.get('id') != record['artifact_id']
            or artifact.get('workflow_run', {}).get('id') != record['run_id']
            or artifact.get('name') != f'candidate-web-{record["commit"]}'
            or artifact.get('expired') is not False
            or artifact.get('digest') != 'sha256:' + record['archive_sha256']):
        raise ValueError('GitHub artifact metadata differs from the verified candidate')


def verify_archive(record, archive, root):
    with Path(archive).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != record['archive_sha256']:
        raise ValueError('Downloaded candidate archive SHA-256 differs from the gate record')
    with ZipFile(archive) as zipped:
        paths = set()
        for member in zipped.infolist():
            name = member.filename.rstrip('/')
            path = PurePosixPath(name)
            if (not path.parts or path.is_absolute() or '..' in path.parts or '\\' in name
                    or path.as_posix() != name or name in paths or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError('Unsafe path in the verified candidate archive')
            paths.add(name)
        zipped.extractall(root)
    return verify_artifact(root, record['commit'], record['content_sha256'])


def artifact_endpoint(repository, record):
    if not REPOSITORY.fullmatch(repository):
        raise ValueError('Invalid GitHub repository')
    return f'repos/{repository}/actions/artifacts/{record["artifact_id"]}'


def prepare(record, repository, root):
    endpoint = artifact_endpoint(repository, record)
    verify_metadata(record, gh_api(endpoint))
    with TemporaryDirectory() as directory:
        archive = Path(directory) / 'candidate.zip'
        with archive.open('wb') as stream:
            subprocess.run(['gh', 'api', endpoint + '/zip'], stdout=stream, check=True)
        return verify_archive(record, archive, root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('record', 'prepare'))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--root', type=Path)
    source.add_argument('--parity-dir', type=Path)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--attempt', type=int, required=True)
    args = parser.parse_args()
    context = dict(head=args.head, run_id=args.run_id, attempt=args.attempt)
    if args.command == 'record':
        inputs = dict(**context, artifact_id=int(os.environ['CANDIDATE_ID']),
                      archive_sha256=os.environ['CANDIDATE_ARCHIVE_SHA'],
                      content_sha256=os.environ['CONTENT_SHA'])
        if args.parity_dir:
            record = confirm_parity(args.parity_dir, os.environ['GITHUB_REPOSITORY'], **inputs)
            print('Matched post-replay bytes and live GitHub artifact metadata')
        else:
            record = make_record(args.root, **inputs)
        args.record.write_text(json.dumps(record, separators=(',', ':')) + '\n', encoding='utf-8')
        print(f'Verified candidate {record["artifact_id"]}, content SHA-256 {record["content_sha256"]}')
    else:
        if not args.root:
            parser.error('prepare requires --root to verify the complete archive')
        record = validate_record(read_json(args.record), **context)
        identity = prepare(record, os.environ['GITHUB_REPOSITORY'], args.root)
        print(f'Verified {len(identity["files"])} files from candidate {record["artifact_id"]}, '
              f'content SHA-256 {record["content_sha256"]}')


if __name__ == '__main__':
    main()
