"""Read the archived GitHub job timestamps and reproduce the paired comparison."""
from datetime import datetime
import json
from pathlib import Path


def parse(timestamp):
    return datetime.fromisoformat(timestamp.replace('Z', '+00:00'))


def timings(sample):
    jobs = [job for job in sample['job_timestamps'] if job['conclusion'] == 'success']
    first_start = min(parse(job['started_at']) for job in jobs)
    gate = next(job for job in jobs if job['name'] == 'verify / gate')
    campaign = [job for job in jobs if job['name'].startswith('verify / campaign-rules (')]
    assert len(campaign) == 12
    campaign_time = sum((parse(job['completed_at']) - parse(job['started_at'])).total_seconds()
                        for job in campaign)
    return int((parse(gate['completed_at']) - first_start).total_seconds()), int(campaign_time)


def coverage(sample):
    result = sample['verification']
    suites = {
        name: (suite['count'], suite['skipped'], suite['test_ids_sha256'], suite['files_sha256'])
        for name, suite in result['suites'].items()
    }
    return result['modules'], suites, result['browser_executions'], result['browser_case_sha256']


def main():
    evidence = json.loads(Path(__file__).with_name('measurements.json').read_text())
    samples = evidence['samples']
    control = coverage(samples['A1'])
    passed = 0
    for a, b in [('A1', 'B1'), ('A2', 'B2')]:
        for label in (a, b):
            sample = samples[label]
            assert sample['verification']['sha'] == evidence['measured_commit']
            assert sample['verification']['mode'] == label[0]
            assert coverage(sample) == control
        gate_a, campaign_a = timings(samples[a])
        gate_b, campaign_b = timings(samples[b])
        saved = gate_a - gate_b
        passed += saved >= evidence['required_seconds_per_pair']
        print(f'{a}/{b}: gate {gate_a}s -> {gate_b}s; saved {saved}s; '
              f'campaign runner time saved {campaign_a - campaign_b}s')
    print(f'Gate improvement threshold reached in {passed}/2 pairs')


if __name__ == '__main__':
    main()
