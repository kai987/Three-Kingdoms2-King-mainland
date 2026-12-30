"""Compare all recorded observations, ignoring only wall-clock milliseconds."""
from pathlib import Path
from itertools import zip_longest
import gzip
import sys
import json

def compare(expected,actual):
    count=0
    for i,(a,b) in enumerate(zip_longest(expected,actual),1):
        if a is None or b is None:
            raise ValueError(('different length',i))
        first,second=map(json.loads,(a,b))
        first.pop('ms')
        second.pop('ms')
        if first!=second:
            keys=set(first)|set(second)
            raise ValueError((i,first['scenario'],first['seed'],first['turn'],
                              sorted(k for k in keys if first.get(k)!=second.get(k))))
        count+=1
    print(count,'rows match except timing')

if __name__=='__main__':
    with gzip.open(Path(__file__).with_name(sys.argv[1]+'.jsonl.gz'),'rt') as expected,open(sys.argv[2]) as actual:
        compare(expected,actual)
