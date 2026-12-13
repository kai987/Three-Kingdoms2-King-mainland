"""Compare the full fresh streams byte-for-byte before referring to the archived copies."""
import json
from pathlib import Path
import sys
from parity import HERE, PRIOR, ARMS, read
from check_campaigns import compare


def campaigns(out):
    result = {}
    for arm in ARMS:
        result[arm] = compare(out/'years-A',out/f'years-{arm}')
        assert result[arm]==read('campaigns',PRIOR)
    return result


if __name__=='__main__':
    print(json.dumps(campaigns(Path(sys.argv[1])),indent=2))
