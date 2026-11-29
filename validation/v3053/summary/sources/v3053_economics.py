"""Recompute the five-layer V3053 comparison without running the game."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from v3051_verify import save
from v3052_economics import NEGATIVE, TIMELY, SMALL, pares
from v305_verify import check, csv_file, read_json, read_save, sha, verify_run

LAYERS = ('B0','V305','V3051','V3052','V3053')
REPORT = NEGATIVE+TIMELY+(SMALL,'city_food_required','city_food_paid','march_food_required',
    'march_food_paid','final_population','final_active_troops','final_grain','final_gold','ai_sorties',
    'battles','convoy_departures','convoy_food_required','convoy_food_paid','convoy_food_missing',
    'convoy_hunger_days','requested_grain','matured_orders','road_orders','road_handoffs','road_receipt_grain')
ENGINES = {'B0':'57939de908562d7a0f6e3ae06f24100642755dc9',
    'V305':'57939de908562d7a0f6e3ae06f24100642755dc9',
    'V3051':'5bc22e3ad09f4c058ec4fb5bde16d24f2aa587cc',
    'V3052':'9b8237bd9d4a892cb4368712c7c99911362e59a7'}


def input_paths(layer,historical,new):
    if layer in ('B0','V305'):
        return historical/'references/v305/raw/matrix'
    if layer=='V3051':
        return historical/'references/v3051/raw/matrix'
    if layer=='V3052':
        return historical/'matrix'
    return new/'matrix'


def score_version(meta):
    return meta['initial_versions'].get('route_safety_rules_version',0)


def build(historical,new,protocol,output):
    rows,index,requests,receipts,road_orders,road_receipts,road_returns=[],[],[],[],[],[],[]
    grouped=defaultdict(dict)
    for layer in LAYERS:
        source=input_paths(layer,historical,new)
        for item in protocol['cases']:
            arm=item['group']
            if (layer=='B0') != (arm=='B0'):
                continue
            ident=item['id']
            directory=source/ident
            meta=read_json(directory/'identity.json')
            check(all(item[k]==meta['case'][k] for k in ('id','group','scenario','seed','strategy','turns')),
                  (layer,item,meta['case']))
            efile=directory/'execution.json'
            source_log=read_json(efile) if efile.is_file() else {}
            details_execution=meta['source']
            version=details_execution['source']
            if layer=='V3052':
                expected=protocol['history_sources'][ident]
                for field,name in (('opening','opening.save.json.gz'),('events','events.jsonl.gz'),
                                   ('identity','identity.json'),('commands','command-hashes.json')):
                    check(sha(directory/name)==expected[field],(ident,field))
            if layer=='V3053':
                check(details_execution==source_log['source'] and score_version(meta)==3053,ident)
            else:
                check(version==ENGINES[layer],(layer,version))
            score,evidence=verify_run(source,meta)
            openings,_,catalog=read_save(directory/'opening.save.json.gz',item)
            commands=read_json(directory/'command-hashes.json') if (directory/'command-hashes.json').is_file() else None
            if commands:
                check(len(commands)==score['completed_turns']<=score['turns'],ident)
            key=(score['scenario'],score['seed'],score['strategy'])
            grouped[key][layer,arm]=dict(layer=layer,**score)
            rows.append(grouped[key][layer,arm])
            index.append(dict(layer=layer, case=ident, engine=ENGINES.get(layer,version), recorded_source=details_execution,
                goal_turns=score['turns'],completed_turns=score['completed_turns'], outcome=score['outcome'],
                catalogue=catalog, path=directory.relative_to(new if layer=='V3053' else historical).as_posix(),
                runtime_rules=meta.get('initial_versions') or {k:v for k,v in openings['extension'].items() if k.endswith('_version') or k.endswith('_mode')},
                source_ledger_sha256=sha(directory/'events.jsonl.gz'),
                opening_sha256=sha(directory/'opening.save.json.gz'), terminal_sha256=sha(directory/'terminal.save.json.gz'),
                opening_domain_hash=meta['opening'],closing_domain_hash=meta['closing'],
                opening_rng=openings['rng'],closing_rng=meta['rng'],
                command_hashes=sha(directory/'command-hashes.json') if commands else None))
            if layer=='V3053':
                for name,collection in (('requests',requests),('receipts',receipts),('road_orders',road_orders),
                                        ('road_handoffs',road_receipts),('road_returns',road_returns)):
                    collection.extend(dict(run=ident,**record) for record in evidence[name])
    check(len(rows)==45 and len(grouped)==5 and all(len(runs)==9 for runs in grouped.values()),len(rows))
    matrix,pairs=[],[]
    for (scenario,seed,strategy), runs in sorted(grouped.items()):
        for arm in ('B1','B2'):
            source=[runs[(layer,'B0' if layer=='B0' else arm)] for layer in LAYERS]
            for prior in source[:-1]:
                pairs.extend(pares(prior,source[-1]))
            for name in REPORT:
                values={layer:row.get(name) for layer,row in zip(LAYERS,source,strict=True)}
                matrix.append(dict(scenario=scenario,seed=seed,strategy=strategy,group=arm,metric=name,**values))
        pairs.extend(pares(runs['V3053','B1'],runs['V3053','B2']))
    output.mkdir(parents=True,exist_ok=True)
    csv_file(output/'scenario-scores.csv',rows)
    csv_file(output/'five-layer-reference.csv',matrix)
    csv_file(output/'pairwise.csv',pairs)
    csv_file(output/'balance-alerts.csv',[row for row in pairs if row['alert']],
             headers=('scenario','seed','strategy','old','new','metric','before','after'))
    csv_file(output/'military-grain-request-ledger.csv',requests,headers=('run','episode'))
    csv_file(output/'military-grain-receipt-ledger.csv',receipts,headers=('run','episode'))
    csv_file(output/'road-orders.csv',road_orders,headers=('run','mission'))
    csv_file(output/'road-handoffs.csv',road_receipts,headers=('run','mission'))
    csv_file(output/'road-returns.csv',road_returns,headers=('run','mission'))
    save(output/'simulation-manifest.json',index)


def main():
    cli=ArgumentParser(description=__doc__)
    for name in ('historical','fresh','protocol','output'):
        cli.add_argument(name,type=Path)
    args=cli.parse_args()
    build(args.historical,args.fresh,read_json(args.protocol),args.output)


if __name__=='__main__':
    main()
