import collections,os,sys,time,threading,unittest,pathlib,json
counts=collections.Counter()
frames=collections.Counter()
stop=threading.Event()
tid=threading.get_ident()
def probe():
 while not stop.wait(.017):
  frame=sys._current_frames()[tid]
  seen=set()
  while frame:
   key=frame.f_code.co_filename.split('/')[-1]+':'+frame.f_code.co_name
   if not seen:frames[key]+=1
   seen.add(key)
   frame=frame.f_back
  counts.update(seen)
suite=unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
t=threading.Thread(target=probe,daemon=True);t.start()
a=time.perf_counter()
result=unittest.TextTestRunner().run(suite)
stop.set();t.join()
print(json.dumps(dict(wall=time.perf_counter()-a,top=frames.most_common(12),total=frames.total(),stack=counts.most_common(46)),indent=2))
sys.exit(not result.wasSuccessful())
