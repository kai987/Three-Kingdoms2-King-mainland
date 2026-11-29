"""Independently test key raw joins, bounded execution receipts and ledger closure."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess


def digest_bytes(value):
    return sha256(value).hexdigest()


def digest(path):
    return digest_bytes(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def canonical(row):
    # The pinned receipt uses a two-byte literal backslash-n separator.
    # Actual original file bytes are verified separately with real line feeds.
    return json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()+bytes((92,110))


def stream(path):
    with gzip.open(path,'rb') as fd:
        for line in fd:
            assert line.endswith(b'\n'), path
            yield line,json.loads(line)


def read_csv(path):
    with path.open(newline='') as fd:
        return list(csv.DictReader(fd))


def ordered_prefix(old_path, stop):
    originals=defaultdict(list)
    for raw,r in stream(old_path):
        if r['commit']>stop:
            break
        originals[r['commit']].append((raw,r))
    return originals


def verify_chain(rows, known, key):
    grain, owner = known['opening_grain'], known['opening_owner']
    for row in rows:
        if row['kind']=='ownership':
            assert row['before']==owner,(key,'ownership discontinuity',row['sequence'])
            owner=row['after']
        else:
            assert row['owner']==owner and int(row['before'])==grain,(key,'grain discontinuity',row['sequence'])
            grain+=int(row['delta'])
            assert int(row['after'])==grain,(key,'arithmetic discontinuity',row['sequence'])
    assert grain==known['terminal_grain'] and owner==known['terminal_owner'],(key,'terminal mismatch')


def expect_failure(fn, label):
    try:
        fn()
    except (AssertionError, KeyError):
        return label
    raise AssertionError(f'{label}: invalid evidence was accepted')


def replay_checks(archive, current, plan, track, receipt=None, trace=None):
    arm=track['arm']
    stop=track['stop_after_call']
    folder=current/'raw'/arm
    old=archive/'raw'/arm
    receipt=receipt if receipt is not None else read(folder/'receipt.json')
    trace=trace if trace is not None else [r for _,r in stream(folder/'decision-events.jsonl.gz')]
    prior=read(old/'execution.json')
    assert receipt['arm']==arm and receipt['opening']==track['original_opening_receipt']==prior['opening']
    assert receipt['status']=='complete' and receipt['hooks_removed']
    assert receipt['runtime']['commit']==plan['original_execution_commit']
    assert receipt['input_files']==track['files'] and all(digest(archive/f)==v for f,v in track['files'].items())
    assert digest(folder/'decision-events.jsonl.gz')==receipt['decision_events_sha256']
    for k in ('advance_calls','actual_advances','game_commits','complete','successful_evidence'):
        assert receipt[k]==stop, (arm,k)
    assert all(receipt[k]==0 for k in ('failures','retries','game_state_rollbacks'))
    assert len(trace)==receipt['commands'][-1]['scoped_rows']
    assert [r['ordinal'] for r in trace]==list(range(1,len(trace)+1))
    assert {r['commit'] for r in trace}=={stop}
    for old_key in ('source','game','machine','native_sha256','python','backend','hash_seed'):
        assert prior['runtime'][old_key]==receipt['runtime'][old_key], (arm,old_key)
    rows=ordered_prefix(old/'events.jsonl.gz',stop)
    exact_bytes, canonical_bytes = sha256(),sha256()
    full_count=0
    assert list(rows)==list(range(1,stop+1)) and len(receipt['commands'])==stop
    for n,command in enumerate(receipt['commands'],1):
        previous=prior['commands'][n-1]
        assert all(command[k]==previous[k] for k in ('action','index','turn','state','rng')), (arm,n,'state')
        assert command['index']==n and command['scoped_rows']==(len(trace) if n==stop else 0)
        stats=command['ordered_events']
        member_bytes=sha256()
        for raw,event in rows[n]:
            data=canonical(event)
            member_bytes.update(data)
            canonical_bytes.update(data)
            exact_bytes.update(raw)
        assert (stats['sha256'],stats['events'],stats['kinds']) == (member_bytes.hexdigest(),len(rows[n]),
                dict(Counter(r['kind'] for _,r in rows[n]))),(arm,n,'ordered event stream')
        full_count+=len(rows[n])
    assert full_count==receipt['ordered_events'] and receipt['encoding_only_differences']==0
    assert (exact_bytes.hexdigest(),canonical_bytes.hexdigest())==(receipt['prefix_original_bytes_sha256'],
                                                                  receipt['prefix_canonical_sha256'])
    return receipt,trace


def mode_checks(data, original, prior):
    ledger=read_csv(data/'city-ledger.csv')
    by_city=defaultdict(list)
    for row in ledger:
        by_city[row['arm']+'/'+row['city']].append(row)
    for key,bals in original['cities'].items():
        verify_chain(by_city[key],bals,key)
    fufeng=by_city['N2-on/fufeng']
    removed= [r for r in fufeng if r['sequence']!='86004']
    negative=[expect_failure(lambda:verify_chain(removed,original['cities']['N2-on/fufeng'],'tamper'),
                             'one missing actual pickup breaks city stock continuity')]
    meals=read_csv(data/'city-meals.csv')
    short=lambda arm,city: [r for r in meals if r['arm']==arm and r['city']==city and int(r['missing'])]
    def quantities(arm,city):
        return [(int(r['commit']),int(r['missing']),int(r['active_losses']),int(r['reserve_losses'])) for r in short(arm,city)]
    fo,fn = (quantities(arm,'fufeng') for arm in ('N2-off','N2-on'))
    yo,yn = (quantities(arm,'yiyang') for arm in ('N2-off','N2-on'))
    jo,jn = (quantities(arm,'jiameng') for arm in ('N3-off','N3-on'))
    assert not fo and [n[1] for n in fn]==[1067,60,1035]
    assert not yo and yn==[(50,3,0,0)]
    assert sum(n[1] for n in jn)-sum(n[1] for n in jo)==50
    assert [sum(n[i] for n in jn)-sum(n[i] for n in jo) for i in (2,3)]==[40,87]
    first=original['anchors']['N3-on']
    assert (first['tick'],first['refill']['warehouse_before'],first['refill']['warehouse_after'],
            first['before_refill'],first['after_refill'],first['due'],first['paid'],first['after_meal'],
            first['base'],first['projected'],first['mandatory'],first['moved'])==(
            645,4251,0,0,4251,202,202,4049,2250000,2250000,2250000,0)
    assert first['units']*first['mandatory']-first['after_refill']*first['denominator']-first['credit']==294*5000000
    second=original['anchors']['N2-on']
    assert second['base']==second['projected']==second['mandatory'] and second['moved']>0
    assert (second['units']*second['mandatory']-second['credit']+second['denominator']-1)//second['denominator']==6969
    assert {n['unit'] for n in (first,second)}=={159,178}
    spans=read_csv(data/'stall-spans.csv')
    assert sorted(int(r['counted_days']) for r in spans if r['arm']=='N3-on')==[5,7,13,72]
    assert sorted(int(r['counted_days']) for r in spans if r['arm']=='N3-off')==[5,46]
    tasks= read_csv(data/'departure-tasks.csv')
    by_arm= defaultdict(list)
    for row in tasks:
        by_arm[row['arm']].append(row)
    receipts=[]
    for arm,rows in by_arm.items():
        original_events={r['sequence']:r for _,r in stream(prior/'raw'/arm/'events.jsonl.gz')}
        for row in rows:
            seq=int(row['sequence'])
            unit=int(row['unit'])
            book,load,depart=(original_events[i] for i in (seq-2,seq-1,seq))
            origin_book='depart' if row['creation']=='ai_sortie' else 'transfer'
            assert book['kind']=='book_spend' and book['action']==origin_book and book['owner']==row['owner']
            assert book['city']==load['city']==depart['source']==row['source']
            assert load['kind']=='warehouse_posting' and load['category']=='travel._queue_march' and load['delta']==-depart['bag']
            assert depart['unit_id']==unit and book['commit']==load['commit']==depart['commit']==int(row['commit'])
            receipts.append(dict(arm=arm,unit=unit,commit=int(row['commit']),source=row['source'],target=row['target'],
                             source_command=origin_book,book_sequence=seq-2,warehouse_sequence=seq-1,departure_sequence=seq))
    return negative, receipts


def historics(current, old, audit_source):
    raw=current/'summary/attempts/historical-ci'
    attempt_logs=[]
    for ident,sha_,job,result in [
        (46283836226,'8b51709d5285bb6117d7b919d25a7051179012d5',141411869810,'cancelled'),
        (46284022442,'e5c1c8c9fa9755fe9cc93ad7456076d54308379f',141412628943,'cancelled'),
        (46284522129,'3e57aa98dab33c849c4f3eeb796e055bf0e527e9',141414406072,'success'),
    ]:
        receipt=raw/f'old-{ident}.json'
        data=read(receipt)
        assert (data['databaseId'],data['headSha'],data['attempt'],data['conclusion'])==(ident,sha_,1,result)
        source=next(r for r in data['jobs'] if r['databaseId']==job)
        step=next(s for s in source['steps'] if s['name']=='Current campaign and source builds')
        receipt_info=dict(run=ident,head=sha_,overall=result,source_job=job,source_result=source['conclusion'],
                          failing_step=step if step['conclusion']=='failure' else None,metadata_sha256=digest(receipt),
                          job_conclusions=dict(Counter(j['conclusion'] for j in data['jobs'])),url=data['url'])
        if result=='cancelled':
            path=raw/f'old-{job}.log.gz'
            original_bytes=gzip.decompress(path.read_bytes())
            errors=[line for line in original_bytes.decode('utf8').splitlines() if 'ValueError: Ruler affiliation report is stale:' in line]
            assert len(errors)==1 and errors[0].endswith('/docs/ruler-affiliation-audit-20261027.json')
            assert source['conclusion']==step['conclusion']=='failure'
            receipt_info.update(actual_failure=errors[0],source_job_log_sha256=digest_bytes(original_bytes),
                                source_job_log_gzip_sha256=digest(path))
        else:
            assert source['conclusion']==step['conclusion']=='success'
        attempt_logs.append(receipt_info)
    diff=subprocess.check_output(['git','-C',str(audit_source),'diff','e5c1c8c9','3e57aa98','--name-only'],text=True).splitlines()
    assert diff==['docs/ruler-affiliation-audit-20261027.json']
    raw_old=old/'raw'
    def archive_rows(paths,count):
        return [dict(source=p.relative_to(old).as_posix(),sha256=digest(p),complete=count(p)) for p in sorted(paths)]
    def attempt_last(p):
        latest=re.search(r'^(190|219) (True|False) (\d+)$',p.read_text().splitlines()[-1])
        assert latest
        return int(latest[3])
    volumes={
        'official_natural':archive_rows(raw_old.glob('N*/execution.json'),lambda p:read(p)['complete']),
        'official_local':archive_rows([*raw_old.glob('190-*/execution.json'),*raw_old.glob('219-*/execution.json')],lambda p:read(p)['complete']),
        'initial_local_probe':archive_rows((raw_old/'attempts/initial-ration-probe').glob('*.log'),attempt_last),
        'city_purity':archive_rows(raw_old.glob('N*/city-purity.json'),lambda p:len(read(p)['commands'])),
        'fixed_command_performance':archive_rows((raw_old/'timing').glob('*/timing.json'),lambda p:len(read(p)['rows'])),
    }
    totals={k:sum(r['complete'] for r in rows) for k,rows in volumes.items()}
    assert list(totals.values())==[432,200,200,432,28]
    failed=sorted((old/'summary/attempts').glob('N*-city-purity.log'))
    assert len(failed)==6 and all('ModuleNotFoundError' in p.read_text() and 'complete' not in p.read_text() for p in failed)
    return dict(ci_runs=attempt_logs,baseline_fix=diff,minimum_advances=sum(totals.values()),subtotals=totals,
                original_slices=volumes,zero_advance_import_failures=archive_rows(failed,lambda _:0),
                scope='known complete original advancements only; compatibility fixtures and technical CI listed separately')


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('current',type=Path)
    p.add_argument('source_checkout',type=Path)
    args=p.parse_args()
    current,old=args.current,args.old
    data=current/'summary/data'
    checks=current/'summary/checks'
    plan=read(checks/'diagnosis-plan.json')
    assert digest(data/'original-analysis.json')==plan['original_analysis_sha256']
    analysis=read(data/'original-analysis.json')
    negative, origins=mode_checks(data,analysis,old)
    with (data/'departure-creation-receipts.csv').open('w',newline='') as output:
        writer=csv.DictWriter(output,fieldnames=list(origins[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(origins)
    replay=[]
    for track in plan['tracks']:
        receipt,trace=replay_checks(old,current,plan,track)
        if track['arm']=='N2-on':
            negative.append(expect_failure(lambda:replay_checks(old,current,plan,track,dict(receipt,arm='N3-on')),
                                            'wrong historical arm rejected'))
            bad=deepcopy(receipt)
            bad['commands'][-1]['ordered_events']['events']-=1
            negative.append(expect_failure(lambda:replay_checks(old,current,plan,track,bad),
                                            'missing original ordered event rejected'))
        for n in ('N2-on','N3-on'):
            if track['arm']!=n:
                continue
            keys = (87,100,111,151,175,176,178,216) if n=='N2-on' else (7,14,15,18,19,20,27,29,42)
            by_order={row['ordinal']:row for row in trace}
            evidence={k:by_order[k] for k in keys}
            if n=='N2-on':
                assert evidence[87]['result']['can_depart'] and evidence[111]['attack']<evidence[111]['prepare']
                assert evidence[178]['actual']=='zhangye' and evidence[216]['loaded']==2276
                assert not any(row['kind']=='actual_departure' and row['target']['id']=='nanan' for row in trace)
            else:
                assert evidence[18]['guards']==[359] and evidence[18]['result']==[]
                assert evidence[19]['total']==0 and evidence[20]['result'] is None
                assert not any(row['kind']=='actual_sortie_budget' and row['source']['id']=='lingling'
                               and row['target']['id']=='guiyang' for row in trace)
                assert evidence[27]['available']<evidence[27]['result']['required_grain'] and not evidence[42]['orders']
            (data/f'{n}-actual-decision-excerpts.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
        replay.append({key:receipt[key] for key in ('arm','advance_calls','complete','actual_advances','game_commits',
                      'game_state_rollbacks','successful_evidence','failures','retries','ordered_events',
                      'encoding_only_differences','hooks_removed','decision_events_sha256')})
    assert sum(r['advance_calls'] for r in replay)==48
    history=historics(current,old,args.source_checkout)
    (checks/'historical-execution-supplement.json').write_text(json.dumps(history,indent=2)+'\n')
    proof=dict(status='passed',read_only=True,settled_accounts=len(analysis['cities']),
               verified_creation_receipts=len(origins),new_historical_slices=replay,new_local_advancement_calls=0,
               prior_minimum_advancements=history['minimum_advances'],negative_cases=negative)
    (checks/'diagnosis-verification.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof,indent=2))


if __name__=='__main__':
    main()
