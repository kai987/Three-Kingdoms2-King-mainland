"""Assignments replace one duty at a time. Scores never enter production."""
from . import battle_command, operations
from .errors import GameError
from .officers import is_generated_ref

WEIGHTS = {
    'farm': (75,25,0,0,0),
    'trade': (25,60,15,0,0),
    'people': (15,25,60,0,0),
    'recruit': (0,0,30,70,0),
    'train': (0,0,0,40,60),
}
CIVIL = ('farm','trade','people')


def supervisor(job):
    return 'civil' if job in CIVIL else 'military'


def assigned(post, job, eligible):
    specialist = post.get('specialists',{}).get(job)
    if specialist is not None and specialist in eligible:
        return specialist
    chief = post.get(supervisor(job))
    return chief if chief in eligible else None


def available(game, state, owner):
    from . import domestic as d
    return d._available(state,owner,d._owned_ids(state,owner),d._away_officers(game,state))


def military_candidate(state, key):
    if operations.stage(state)>=23:
        return operations.command_id(state,key)
    return not is_generated_ref(key) or 'birth_month' in state.extension['civil_staff']['people'][key]


def choices(state, workers):
    from . import domestic as d
    scores = {role:[] for role in WEIGHTS}
    for key in sorted(workers,key=d._ref_key):
        officer = state.officers[key]
        p = officer.profile
        stats = (p.politics,p.intellect,p.virtue,p.martial_strength,battle_command.rating(officer))
        military = military_candidate(state,key)
        for job, weights in WEIGHTS.items():
            if job in CIVIL or military:
                scores[job].append([key,sum(w*x for w,x in zip(weights,stats))])
    for rows in scores.values():
        rows.sort(key=lambda p:-p[1])
    return scores


def view(game, state, *, marching=None):
    from . import domestic as d
    owner = state.player
    post = d.appointments(state,owner)
    if marching is None:
        workers = available(game,state,owner)
    else:
        away = marching | {u['id'] for side in ('attackers','defenders') for u in (state.battle or {}).get(side,())}
        workers = d._available(state,owner,d._owned_ids(state,owner),away)
    return dict(scores=choices(state,workers),current={j:assigned(post,j,workers) for j in WEIGHTS},
                appointments=post.get('specialists',{}).copy())


def order(game,state,home,data):
    from . import domestic as d
    from .strategy import check_keys,check
    check_keys(data,'jobs','priority')
    jobs, priority = data['jobs'],data['priority']
    check(isinstance(priority,list) and len(priority)==len(WEIGHTS) and
          all(isinstance(j,str) for j in priority) and set(priority)==WEIGHTS.keys()
          and isinstance(jobs,dict) and jobs.keys()==WEIGHTS.keys())
    post = d.appointments(state,home.owner)
    scores = choices(state,available(game,state,home.owner))
    taken = {post['civil'],post['military']}
    new = {}
    for j,k in jobs.items():
        if k is None or k=='auto':
            continue
        unchanged = k==post.get('specialists',{}).get(j)
        if type(k) not in (int,str) or k in taken or not (unchanged or any(i==k for i,_ in scores[j])):
            raise GameError('專員須為可任職的不同武將，主管兼任請選主管。')
        taken.add(k)
        new[j] = k
    for j in priority:
        if jobs[j]=='auto':
            key = next((k for k,_ in scores[j] if k not in taken),None)
            if key is not None:
                taken.add(key)
                new[j] = key
    if new:
        post['specialists'] = new
    else:
        post.pop('specialists',None)


def check_post(state,post,owner,roster,away):
    from . import domestic as d
    jobs = post.get('specialists',{})
    valid = isinstance(jobs,dict) and jobs.keys()<=WEIGHTS.keys()
    seen = {post['civil'],post['military']}
    if valid:
        for job,key in jobs.items():
            if (type(key) not in (int,str) or key in seen or not d._retained(state,owner,key,roster,away)
                    or job not in CIVIL and not military_candidate(state,key)):
                valid = False
                break
            seen.add(key)
    if not valid:
        raise ValueError('Invalid specialist appointments')
