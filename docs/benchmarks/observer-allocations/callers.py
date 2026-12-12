# Attribute repeated imports and JSON boundaries to game callers. Separate run.
import builtins, sys, json
from collections import Counter

_import, _dumps, _loads = builtins.__import__, json.dumps, json.loads

def wrapper(kind, original):
    def measured(*args, **kw):
        f = sys._getframe(1)
        key = (kind, f.f_code.co_filename.split('/')[-1], f.f_code.co_qualname, f.f_lineno)
        calls[key] += 1
        value = original(*args, **kw)
        if kind != 'import':
            lengths[key] += len(value if kind == 'dumps' else args[0])
        return value
    return measured

def start_probe():
    global calls, lengths
    calls, lengths = Counter(), Counter()
    builtins.__import__ = wrapper('import', _import)
    json.dumps, json.loads = wrapper('dumps', _dumps), wrapper('loads', _loads)

def stop_probe():
    builtins.__import__, json.dumps, json.loads = _import, _dumps, _loads
    return json.dumps(dict(imports=sum(n for key,n in calls.items() if key[0]=='import'),
                           first=[[*key,n] for key,n in calls.most_common(50)],
                           json=[[*key,calls[key],n] for key,n in lengths.most_common(20)]))
