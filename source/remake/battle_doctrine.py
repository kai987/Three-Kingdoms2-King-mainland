"""A decision-local tactical picture. Do not keep any of it across orders."""
from collections import Counter
from . import battle_grid, troop_types


def distance(p,q):
    return abs(p[0]-q[0])+abs(p[1]-q[1])


def neighbors(p):
    x,y=p
    return ((x-1,y),(x+1,y),(x,y-1),(x,y+1))


class Picture:
    def __init__(self,state,battle,own,friends,enemies):
        self.field=battle_grid._field(battle)
        self.camp=self.field['camp']
        self.defending=own=='defenders'
        positions=battle['extended']['tactical']['positions']
        self.xy={k:(p['x'],p['y']) for k,p in positions.items()}
        self.friendly={self.xy[str(u['id'])] for u in friends}
        self.threat=Counter(p for u in enemies for p in neighbors(self.xy[str(u['id'])]))
        self.near=min(distance(self.camp,self.xy[str(t['id'])]) for t in enemies)
        self.leader=friends[0]['id']
        self.foe=enemies[0]['id']
        self.urgent=self.defending and self.near<=5
        self.traits={}
        for actor in friends:
            officer=state.officers[actor['id']]
            affinity=troop_types.effective_affinity(officer.person_id,officer.profile.terrain_affinity)
            self.traits[actor['id']]=(actor['martial'],officer.profile.intellect,affinity)

    def goal(self,actor,target,point,cost):
        """Prefer a supported flank over a slightly shorter exposed approach."""
        martial,intellect,affinity=self.traits[actor['id']]
        x,y=point
        cell=self.field['classes'][y][x]
        tx,ty=self.xy[str(target['id'])]
        rear=(2*tx-x,2*ty-y) in self.friendly
        supported=any(p in self.friendly for p in neighbors(point))
        exposed=max(0,self.threat[point]-1)
        value=cost+exposed*(3 if intellect>martial else 1)
        value-=4*rear+2*supported+2*(target['id']==self.foe)
        value-=2*(cell==(2,4,3)[affinity])
        if self.urgent:
            value+=distance(self.camp,point)
        return value

    def rank(self,rows):
        for r in rows:
            key=r['actor']
            martial,intellect,affinity=self.traits[key]
            if r['kind']=='tactic':
                r['score']*=1+(intellect>=80)*.25+(r['tactic'] in (4,10,12) and affinity==2)*.25
                if r['tactic']==11 and self.urgent:
                    r['score']+=30
            elif r['kind']=='attack':
                r['score']*=1+.18*(martial>=85)+.15*(r['target']==self.foe)
            elif r['kind']=='move' and not r.get('capture'):
                if self.urgent and self.xy[str(key)]==self.camp:
                    r['score']=-1
                elif self.threat[(r['x'],r['y'])]>1 and martial<80:
                    r['score']*=.55
        # A lone garrison must not vacate the objective to chase a decoy.
        rows[:]=[r for r in rows if r['kind']!='move' or r['score']>=0]


def exhausted(state,battle,own):
    from .battle_supply import daily_units
    from .tactical_ai import _ration_nutrition
    if own!='attackers' or battle['round']<3 or {'coalition','reinforcements'} & battle['extended'].keys():
        return False
    standing=sum(u['troops'] for u in battle[own])
    return (0<standing*4<sum(u['troops'] for u in battle['defenders']) and
            standing*3<sum(u['start'] for u in battle[own]) and
            _ration_nutrition(state,battle,own)<2*daily_units(battle,own))
