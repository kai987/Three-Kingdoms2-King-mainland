"""Measure interpreter CPU and peak RSS for an unchanged campaign test module."""
import gc
import json
import os
import resource
import sys
import time

from run_campaign_tests import ROOT, run_group

samples = []


def track(phase, info):
    global start
    if phase == 'start':
        start = time.process_time()
    else:
        samples.append(time.process_time() - start)


gc.callbacks.append(track)
value = int(sys.argv[1])
if value:
    gc.set_threshold(value, *gc.get_threshold()[1:])
before = time.process_time()
result = run_group([ROOT / 'tests' / f'test_remake_{s}.py' for s in sys.argv[2:]])
print(json.dumps(dict(files=sys.argv[2:], backend=os.environ['MARCH_CORE_BACKEND'],
                      threshold=gc.get_threshold(), total=time.process_time() - before,
                      gb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e9 if sys.platform == 'darwin' else 1e9 / 1024),
                      gc=sum(samples), collections=len(samples), **result)), file=sys.stderr)
assert result['passed']
