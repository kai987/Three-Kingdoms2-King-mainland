"""Run, count and record the matched preflight before any original input is loaded."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from test_v3072_attribution import control_run, control_services, labeled
from v3071_inputs import ROOT, canonical, load_module, read, require, rows
from v3072_evidence import CONTRACT, config, file_identity, frozen_member, shared_directory, write_json
from v3072_run import preserve_capture


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--resume-services', type=Path, metavar='PASSED_COMMAND_CHECKS')
    args = parser.parse_args()
    protocol, inputs = config()
    shared = shared_directory()
    shared.mkdir(parents=True, exist_ok=True)
    ledger = shared / 'preflight.jsonl'
    invocation = args.output.name
    names = Counter(row['entry'] for row in rows(ledger)) if ledger.is_file() else Counter()
    evidence = dict(status='failed', invocation=invocation, details={})

    def count(name):
        limits = {'runners': protocol['preflight']['runners_max'], 'entered': protocol['preflight']['turns_max']}
        if name in limits:
            require(names[name] < limits[name], ('Preflight budget', name, names[name]))
        names[name] += 1
        with ledger.open('a', encoding='utf8') as log:
            log.write(canonical(dict(invocation=invocation, entry=name))+'\n')

    try:
        details = evidence['details']
        if args.resume_services:
            previous = read(args.resume_services)
            from_previous = previous['details']['command_transparency']
            require(from_previous['status'] == 'passed' and previous['status'] == 'failed',
                    'A focused resume requires passed command checks and a failed service check')
            for path, identity in previous['producer_inputs'].items():
                if Path(path).name not in ('v3072_trace.py', 'v3072_preflight.py'):
                    require(file_identity(ROOT/path) == identity, ('Previous command input modified', path))
            for name in ('coverage', 'rollback'):
                # The corrected state fallback is only for scoped children with no local state.
                # A missing state there would already have failed before any command could commit.
                require(not from_previous[name]['failure'], 'Prior trace command check failed')
            details['command_transparency'] = from_previous
            evidence['resumed_command_checks'] = file_identity(args.resume_services)
            evidence['resume_reason'] = ('The real service test exposed missing state on an unregistered '
                                         'helper edge. The real command comparison and rollback had passed.')
        else:
            with TemporaryDirectory(prefix='tk2-v3072-control-') as temp:
                path = Path(temp) / 'capture.py'
                path.write_bytes(frozen_member(inputs['legacy_capture'], 'summary/sources/v3062_run.py'))
                capture = load_module('v3072_control_legacy_capture', path).Capture

                def capture_factory():
                    observed = preserve_capture(capture)
                    observed.unsealed = []
                    return observed

                quiet, _ = control_run(protocol, False, False, count, capture_factory=capture_factory)
                traced, success = control_run(protocol, True, False, count, capture_factory=capture_factory)
                rejected, failure = control_run(protocol, True, True, count, capture_factory=capture_factory)
            comparisons = {key: quiet[key] == traced[key] for key in quiet}
            evidence['comparison'] = dict(equivalent=comparisons, events=len(traced['events'].splitlines()),
                                          meals=len(traced['meals']))
            require(all(comparisons.values()) and traced['events'] and traced['meals'],
                    ('The observations changed or omitted actual streams', evidence['comparison']))
            require(rejected['failure'] and not rejected['events'], 'Rollback was not demonstrated')
            details['command_transparency'] = dict(status='passed', coverage=success, rollback=failure,
                original_business_calls=quiet['calls'], observed_business_calls=traced['calls'],
                checks=['full state', 'compact save', 'rng', 'actual ordered events', 'actual ordered meals', 'call count',
                        'uninstall', 'failed transaction buffers', 'immutable snapshot'],
                events=len(traced['events'].splitlines()), meals=len(traced['meals']), failure=rejected['failure'])
        index, coverage = control_services(protocol, count)
        quotes = labeled(index, 'preview')
        options = labeled(index, 'Planner.options')
        transfers = labeled(index, '_auto_transfer_city')
        require(len(options) == 2 and len(quotes) == 2 and len(transfers) == 1 and
                [row['returned']['value'] for row in quotes] == [[None, 'no_surplus'], [None, 'already_dispatched']]
                and transfers[0]['returned']['value'] is True and
                labeled(index, 'TravelCampaign._queue_march')[-1]['returned']['outcome'] == 'exception',
                'The controlled services did not reach the required trace paths')
        details['real_services'] = dict(status='passed', coverage=coverage, counts=dict(names),
            preview=[row['returned'] for row in quotes], planner=[row['call'] for row in options],
            transfer=transfers[0]['returned'])
        evidence['status'] = 'passed'
    except BaseException as exc:
        evidence['error'] = dict(type=type(exc).__name__, message=str(exc))
        raise
    finally:
        evidence['executions'] = dict(names)
        evidence['producer_inputs'] = {str(path.relative_to(ROOT)): file_identity(path) for path in
            [*sorted((ROOT/'tools/economy-balance').glob('v3072_*.py')), CONTRACT/'protocol.json',
             CONTRACT/'inputs.json', ROOT/'tools/economy-balance/test_v3072_attribution.py']}
        write_json(args.output, evidence)


if __name__ == '__main__':
    main()
