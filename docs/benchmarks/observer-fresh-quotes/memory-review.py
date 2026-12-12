"""Describe the archived peaks without changing the retention rule or dropping samples."""
import json
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent
result = json.loads((here/'results.json').read_text())
summary = {}
for arm in 'AB':
    data = json.loads((here/'raw'/f'memory-{arm}.json').read_text())
    records = {row['label']: row for row in data['snapshots']}
    peaks = data['peaks']
    peak = max(peaks)
    assert peak == result['runtime'][arm]['memory']['peak_rss_bytes']
    assert len(peaks) == 100
    summary[arm] = {
        'cold_rss': data['coldRss'],
        'snapshots': {k:dict(rss=records[k]['rss'], linear_memory=records[k]['heap'],
                             python_tracked=records[k]['python']['tracked'])
                      for k in ('ready','restored','turn-1','turn-2','turn-12','turn-100','restored-original')},
        'peak_rss': peak, 'peak_at_command': 1+peaks.index(peak),
        'median_of_command_peaks': median(peaks),
        'maxima_by_ten_commands': [max(peaks[i:i+10]) for i in range(0,100,10)]}
a,b = summary.values()
summary['ready_difference_bytes'] = b['snapshots']['ready']['rss'] - a['snapshots']['ready']['rss']
summary['peak_difference_bytes'] = b['peak_rss'] - a['peak_rss']
summary['peak_ratio'] = b['peak_rss']/a['peak_rss']
summary['passed_rss'] = summary['peak_ratio'] <= 1.10
print(json.dumps(summary,indent=2))
