import json, statistics, subprocess, timeit, types
from remake import siege
base='1ca67786805720b3aa733db61fb5237e5fc92cec'
old=types.ModuleType('remake.old_siege')
old.__package__='remake'
exec(compile(subprocess.check_output(['git','show',base+':source/remake/siege.py']), '<baseline>', 'exec'),old.__dict__)
b=dict(attackers=[dict(id=1)],defenders=[dict(id=2)])
cases=[('adjacent','field',(0,0),(1,0),[]),('field corner to corner','field',(0,0),(15,9),[]),('castle corner to corner','siege',(0,0),(15,9),[]),('split board','field',(0,0),(15,9),[(8,y)for y in range(10)])]
records=[]
for name,mode,src,goal,blockers in cases:
 times={}
 checks=[]
 for mod in (old,siege):
  p=dict(x=0,y=0,kind='infantry',troops=2,withdrawn=False)
  row=dict(units=[p,*[dict(p,x=x,y=y) for x,y in blockers]],mode=mode,fort=2)
  def step():
   p['x'],p['y']=src
   return mod._move_toward(b,row,p,goal)
  checks.append((step(),p['x'],p['y']))
  times[mod.__name__]=[1e6*x/500 for x in timeit.repeat(step,number=500,repeat=7)]
 assert checks[0]==checks[1]
 records.append(dict(case=name,raw_us=times,ratio=statistics.median(times[old.__name__])/statistics.median(times[siege.__name__])))
print(json.dumps(records,indent=2))
