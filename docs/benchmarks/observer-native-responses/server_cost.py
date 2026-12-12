"""Diagnostic only. Measure serialization inside a real loopback command for each checkout."""
import gzip
import http.client
import importlib.util
import json
from pathlib import Path
import sys
from threading import Thread
from time import perf_counter_ns
from unittest.mock import patch

sys.path.insert(0,'source')
from remake.session import CampaignSession
from remake.view_transport import ViewTransport

spec=importlib.util.spec_from_file_location('local_game','game/serve.py')
http_game=importlib.util.module_from_spec(spec)
spec.loader.exec_module(http_game)
root=Path('game/data')
paths=[root/p for p in json.loads((root/'campaigns/index.json').read_text())['catalogs']]
session=CampaignSession(paths,record_journal=False)
save=json.loads(Path(sys.argv[1]).read_bytes())
compact=sys.argv[2]=='B'
handler=http_game.make_handler(session,{},'default-src self',{})
rows=[]


def timed(fn,label):
    def measured(*args,**kw):
        start=perf_counter_ns()
        result=fn(*args,**kw)
        times[label]=(perf_counter_ns()-start)/1e6
        return result
    return measured


def encode(*args,**kw):
    data=args[0]
    if isinstance(data,dict) and ('transport' in data or 'catalog' in data and 'revision' in data):
        return timed(dumps,'json_ms')(*args,**kw)
    return dumps(*args,**kw)


def post(endpoint,payload,known):
    conn=http.client.HTTPConnection('127.0.0.1',server.server_address[1],timeout=60)
    headers={'Content-Type':'application/json','Accept-Encoding':'gzip'}
    if compact:
        headers['X-TK2-Observer-View']=known
    body=dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
    conn.request('POST','/api/'+endpoint,body,headers)
    response=conn.getresponse()
    assert response.status==200 and response.getheader('Content-Encoding')=='gzip'
    raw=response.read()
    conn.close()
    reply=json.loads(gzip.decompress(raw))
    assert ('transport' in reply)==compact
    return reply,len(raw)


dumps=json.dumps
with http_game.GameHTTPServer(('127.0.0.1',0),handler) as server:
    thread=Thread(target=server.serve_forever)
    thread.start()
    try:
        for i in range(3):
            opening,_=post('load',dict(save=save,revision=session.revision),'scenarios-v1||')
            known=''
            if compact:
                known='scenarios-v1|{catalog_token}:{quote_token}|{scenarios_token}'.format(**opening)
            times={'pack_ms':0}
            with (patch.object(json,'dumps',encode),
                  patch.object(gzip,'compress',timed(gzip.compress,'gzip_ms')),
                  patch.object(ViewTransport,'pack',timed(ViewTransport.pack,'pack_ms'))):
                packet,size=post('command',dict(kind='observe_turn',payload={},revision=session.revision),known)
            after=session.export_save()
            rows.append(dict(**times,encoded=size,save=after['checksum'],rng=after['state']['rng']))
    finally:
        server.shutdown()
        thread.join()
print(json.dumps(rows,indent=2))
