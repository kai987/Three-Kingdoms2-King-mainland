import ctypes as c
import json
from collections import Counter

class Entry(c.Structure):
    _fields_ = [('code', c.c_void_p), ('offset', c.c_int),
                ('calls', c.c_uint32*2), ('sizes', c.c_uint32*2)]

meter = c.PyDLL('/tmp/count.so')
meter.start_sites.argtypes = [c.c_void_p]
meter.start_sites.restype = meter.clear_sites.restype = None
meter.snapshot.restype = c.POINTER(Entry*65536)
c.pythonapi.PyThreadState_Get.restype = c.c_void_p

def start_probe():
    meter.start_sites(c.pythonapi.PyThreadState_Get())

def stop_probe():
    lost = meter.stop_sites()
    sites = Counter()
    size = Counter()
    lines = {}
    try:
        for site in meter.snapshot().contents:
            if not site.code:
                continue
            code = c.cast(c.byref(site), c.POINTER(c.py_object))[0]
            if site.code not in lines:
                lines[site.code] = {i:line for a,b,line in code.co_lines() for i in range(a,b,2)}
            line = lines[site.code].get(site.offset)
            name = (code.co_filename.split('/')[-1], code.co_qualname, line)
            sites[name] += sum(site.calls)
            size[name] += sum(site.sizes)
        return json.dumps(dict(unattributed=lost, attributed=sum(sites.values()),
                               requested=sum(size.values()), locations=len(sites),
                               top=[[*key,n,size[key]] for key,n in sites.most_common(100)]))
    finally:
        meter.clear_sites()
