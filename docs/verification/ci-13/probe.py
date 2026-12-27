import collections, hashlib, json, sys, time, unittest, resource
sys.path[:0]=['tests','source']
import test_remake_portraits as mod
m=mod.builder
raw=m.png_pixels
rows=collections.Counter()
seconds=collections.Counter()
def counted(data,expected_size=m.NATIVE):
    k=(hashlib.sha256(data).hexdigest(),tuple(expected_size)); rows[k]+=1
    t=time.perf_counter()
    try:return raw(data,expected_size)
    finally:seconds[k]+=time.perf_counter()-t
m.png_pixels=counted
start=time.perf_counter()
res=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(mod))
print('wall',time.perf_counter()-start,'rss',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'png',sum(rows.values()),len(rows),sum(seconds.values()))
for size in collections.Counter(k[1] for k in rows):
 keys=[k for k in rows if k[1]==size];n=sum(rows[k] for k in keys);sec=sum(seconds[k] for k in keys)
 if n>3: print(size,len(keys),n,round(sec,2))
sys.exit(not res.wasSuccessful())
