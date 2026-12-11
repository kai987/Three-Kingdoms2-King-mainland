"""One failed committed payment inside a detached candidate, followed by a normal turn."""
import gc
import json
import sysconfig
from unittest.mock import patch
from remake import transport_candidates as candidates

def integrity(runtime):
    before=runtime.session.export_save()
    rev=runtime.session.revision
    body=json.dumps(dict(kind='observe_turn',payload={},revision=rev))
    original=candidates.commit
    committed=[]
    def interrupted(*args):
        answer=original(*args)
        committed.append(True)
        raise RuntimeError('architecture diagnostic interrupt after payment')
    with patch.object(candidates,'commit',interrupted):
        failed=runtime.dispatch_shared_bytes('/api/command','POST',body,'')
    assert failed['status']==500 and committed==[True]
    assert before==runtime.session.export_save() and rev==runtime.session.revision
    result=runtime.dispatch_shared_bytes('/api/command','POST',body,'')
    assert result['status']==200 and runtime.session.revision==rev+1
    after=runtime.session.export_save()
    return dict(rolled_back=True,recovered_save=after['checksum'],rng=after['state']['rng'],
                tracked_objects=len(gc.get_objects()),pymalloc=sysconfig.get_config_var('WITH_PYMALLOC'),
                gil_disabled=sysconfig.get_config_var('Py_GIL_DISABLED'),compiler=sysconfig.get_config_var('CC'),
                configure_flags=sysconfig.get_config_var('CONFIG_ARGS'))
