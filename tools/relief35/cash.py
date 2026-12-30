"""Keep the emergency-stock experiment independent of both the full panel and controls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys

if __name__ == '__main__':
    config = json.loads(Path('docs/verification/relief35/cash.json').read_text())
    root = Path(sys.argv[1]) / 'liquidation'

    def pilot(args):
        case, seed = args
        return subprocess.call([sys.executable, '-B', 'tools/trade34/run.py', 'one',
                                str(root), 'budget', case, str(seed)])

    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        sys.exit(int(any(list(pool.map(pilot, config['pilots'])))))
