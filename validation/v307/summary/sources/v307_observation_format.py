"""Read the sealed V307 observation window. No campaign execution."""
from pathlib import Path


def frozen_tracks(audit, decoder, repo, data, settings, protocol_sha, stage):
    out = {}
    frontier = audit.read(repo/'game/data/campaigns/208-10.json').get('frontier_outposts', {})
    frozen = audit.read(data/'execution-freeze.json')
    for case, params in settings['cases'].items():
        out[case] = {}
        base = None
        for arm in ('B','P','D') if stage=='local' else ('B','D'):
            root = data/stage
            directory = root/case/arm
            opening = audit.read(directory/'opening-assets.json')
            save = directory/'opening.save.json.gz'
            state, _, _ = decoder(save,dict(params,scenario=settings['scenario']))
            fields = state['extension']
            normalized = state.copy()
            normalized['extension'] = fields.copy()
            for name in set(settings['arms']['D']):
                value = normalized['extension'].pop(name,None)
                if value!=settings['arms'][arm].get(name):
                    raise ValueError(f'Unexpected opening rule {case}/{arm}/{name}')
            if base is None:
                base = normalized
            elif normalized != base:
                raise ValueError(f'Opening differs by more than flags: {case}/{arm}')
            if stage=='local' and opening['normalized_world']!=frozen['boundary'][case]['world']:
                raise ValueError(f'Opening differs from pinned command-64: {case}/{arm}')
            receipt=audit.read(directory/'receipt.json')
            first,last = params[f'{stage}_commands']
            if receipt.get('normal_terminal'):
                last = receipt['commands'][-1]['index']
            if (not receipt['commands'] or receipt['engine']!=frozen['engine'] or
                    receipt['input_sha256']!=opening['input_sha256'] or
                    receipt['sealed']!=last-first+1):
                raise ValueError(f'Missing matching execution seal: {case}/{arm}')
            opening.update(seed=params['seed'],commands=(first,last))
            track=audit.check_track(case,arm,(save,opening),opening,Path('.'),root,decoder,frontier,protocol_sha)
            track['created_kinds'] = audit.unique((r for r in track['legacy'] if r['kind']=='v307_created_kind'),
                                                    lambda r:(r['owner'],r['unit_id']))
            track['created_kinds']={k:r['mission_kind'] for k,r in track['created_kinds'].items()}
            validate_receipt_links(track)
            out[case][arm]=track
    return out


def validate_receipt_links(track):
    ledger = track['legacy']
    decisions, transitions = [], {}
    for row in ledger:
        if row['kind']=='node_wait_decision':
            decisions.append(row)
        if row['kind']=='road_march_transition':
            key=(row['owner'],row['unit_id'],row['tick'],row['action'])
            if key in transitions:
                raise ValueError(f'Multiple transitions at one action boundary: {key}')
            transitions[key]=row
    for row in decisions:
        book = row['relay']
        now = row['tick']
        ids = [x[0] for x in book['tail']]
        if ids!=list(range(now-9,now+1)) or any(x[1][2] for x in book['tail']):
            raise ValueError('Wait gate lacks ten actual zero-motion meals')
        funds=book['bag']*book['divisor']+book['credit']
        due=max(0,(book['units']*book['weight']-funds+book['divisor']-1)//book['divisor'])
        if not 0<=book['allowance']<due==book['basic']:
            raise ValueError('Wait gate entered without real lack of departure funds')
        matches=[]
        for rescue in row['rescues']:
            if 'eta' in rescue and rescue['eta']!=max(now+1,now+rescue['conservative_days']):
                raise ValueError('Invalid future handoff clock')
            if 'funds_at_meeting' in rescue and rescue['funds_at_meeting']!=funds-book['units']*rescue['wait_weight']:
                raise ValueError('Unbalanced wait meal funds')
            if 'net' in rescue:
                after=max(0,min(rescue['required'],rescue['maximum']-max(0,rescue['escort_protection']-rescue['escort_bag'])))
                if after!=rescue['net']:
                    raise ValueError('Wrong handoff haircut order')
            if rescue['reason']=='eligible':
                if not now<rescue['eta']<=min(rescue['deadline'],now+10) or rescue['funds_at_meeting']<0 or (
                        rescue['funds_at_meeting']+rescue['net']*book['divisor'] < book['units']*rescue['next_weight']):
                    raise ValueError('Unfunded convoy qualifies for wait')
                matches.append(rescue)
        if matches:
            chosen=min(matches,key=lambda r:(r['eta'],r['convoy']))
            if row['decision']!='wait' or row['chosen_convoy']!=chosen['convoy']:
                raise ValueError('Wrong qualifying convoy')
        elif row['decision']=='wait':
            raise ValueError('Missing qualifying convoy')
        if row['decision'] in ('return_started','received_here'):
            exit=row['exit']
            action='return_successor' if row['decision']=='return_started' else 'retreat_received'
            actual=transitions[(row['owner'],row['unit_id'],now,action)]
            if funds<book['units']*exit['weight'] or actual['bag']!=book['bag'] or actual['credit_units']!=book['credit']:
                raise ValueError('Unequal real return funds')
            if action=='return_successor' and (actual['target']!=exit['city'] or actual['path']!=exit['quote']['path']):
                raise ValueError('Actual return differs from qualified route')
            if action=='retreat_received' and (actual['city']!=exit['city'] or actual['stored_grain']!=book['bag']):
                raise ValueError('Actual immediate receipt differs from selected node')
