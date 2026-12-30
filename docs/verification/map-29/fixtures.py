"""Recreate the four known saves with the pinned pre-corridor scenario."""
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root/'source'),str(root/'tests')]
import test_remake_historical_disasters as samples

with tempfile.TemporaryDirectory() as folder:
    path = 'game/data/campaigns/219-07.json'
    scenario = Path(folder)/path
    scenario.parent.mkdir(parents=True)
    scenario.write_bytes(subprocess.check_output(
        ['git','show','a48e3492e88d1fe8fbafc9f78f44ee69b4ddff0b:'+path],cwd=root))
    with patch.object(samples,'ROOT',Path(folder)):
        runpy.run_path(str(root/'docs/verification/map-26/fixtures.py'))
