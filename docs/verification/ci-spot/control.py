"""Run one known failing regression with only the previous validator substituted."""
from contextlib import nullcontext
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / p) for p in ('source', 'tests', 'tools/ci')]
from remake import events
from test_remake_coastal_passage import SeasonalWeather
import spot

plan = spot.selection(929)
assert 'tests/test_remake_coastal_passage.py' in plan['modules']
base = json.loads(spot.PROFILE.read_text())['base']
raw = subprocess.check_output(['git', 'show', base + ':source/remake/events.py'], cwd=ROOT)
with tempfile.TemporaryDirectory() as work:
    path = Path(work) / 'events.py'
    path.write_bytes(raw)
    spec = importlib.util.spec_from_file_location('remake.previous_events', path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    for name, context in [('previous', patch.object(events, 'validate', previous.validate)),
                          ('candidate', nullcontext())]:
        case = SeasonalWeather('test_chibi_turn_62_validates_both_hemispheres')
        with context:
            result = case.run()
        assert result.testsRun == 1 and not result.skipped and not result.failures
        if name == 'previous':
            assert len(result.errors) == 1
            error = result.errors[0][1].strip().splitlines()[-1]
            assert error == 'ValueError: Campaign event JSON value', error
        else:
            assert result.wasSuccessful(), result.errors
        print(name, case.id(), 'pass' if result.wasSuccessful() else error)
