"""Opt-in, read-only checks. No automatic approval or transaction."""
import json,subprocess as sp
from pathlib import Path
from vault import Vault,stamp,local,require,regular
import sidecar,sony_guard,sony_native

def inspect(api,base,q):
    decode=q.get('decode') is True
    metadata=q.get('metadata') is True
    require(decode or metadata,'Select at least one check')
    vault=Vault(base)
    journal=local(vault.path(q['id']));regular(journal)
    j=json.loads(journal.read_text())
    require(j['id']==q['id'] and j['state'] in ('sealed','restored','ready','retired'),'Check transaction state')
    p=local(j['candidate']);require(stamp(p)==j['new'],'成品已变化 / Candidate changed')
    d=api.info(p);proof=j['verified'];osv=p.suffix.lower()=='.osv'
    report=dict(decode=False,metadata=False)
    if decode:
        videos=api.maintracks(d)
        require(len(videos)==(2 if osv else 1),'Unexpected video track count')
        cmd=[api.FF,'-hide_banner','-nostdin','-v','error','-xerror','-err_detect','explode','-protocol_whitelist','file','-i',str(p)]
        for v in videos:cmd.extend(['-map','0:'+str(v['index'])])
        cmd+=['-map','0:a?','-fps_mode','passthrough','-f','null','-']
        with sp.Popen(cmd,env=api.ENV,stdout=sp.DEVNULL,stderr=sp.PIPE,start_new_session=True) as proc:
            api.running=proc
            try:
                _,err=proc.communicate()
                require(proc.returncode==0 and not err.strip(),'Decode failed '+err[-400:].decode(errors='replace'))
            finally:api.running=None
        report.update(decode=True,videoTracks=len(videos))
    if metadata:
        require(j['state']!='retired','原片已清退，无法比对 / Original unavailable')
        src=local(j['backup'] if j['state']=='sealed' else j['source'])
        require(stamp(src)==j['old'],'原片已变化 / Original changed')
        sidecar.check(j,'review')
        try:sd=api.info(src)
        except Exception:
            require(proof.get('rawAuto') and proof.get('rawAutoProfile',{}).get('kind')=='resolve_catalog','Source probe failed');sd={'streams':[],'format':{}}
        if proof.get('rawAuto'):
            import raw_auto
            raw_auto.review(api,src,p,sd,d,proof)
            require(regular(src)==j['old'][:4] and regular(p)==j['new'][:4] and json.loads(journal.read_text())==j,'RAW product changed')
            report.update(metadata=True,rawBridge=True,tracks=len(proof['sourcePCM'])+1)
            return report
        if proof.get('rawBridge'):
            import raw_bridge
            raw_bridge.review(api,src,p,sd,d,proof)
            require(regular(src)==j['old'][:4] and regular(p)==j['new'][:4] and json.loads(journal.read_text())==j,'RAW product changed')
            report.update(metadata=True,rawBridge=True,tracks=len(proof['sourcePCM'])+1)
            return report
        require(len(sd['streams'])==len(d['streams']),'Track count')
        a=api.packets(src,sd,osv,proof.get('retimed',False))
        b=api.packets(p,d,osv,proof.get('retimed',False))
        require(a==proof['packets'],'Source proof mismatch')
        if proof.get('sonyPrivate'):
            sony_guard.qualify(sd);sony_guard.qualify(d,True)
            require(sony_guard.structure(src)==sony_guard.structure(p,True)==proof.get('sonyHeaders'),'Sony header mismatch')
            require(sony_native.top_proof(src)==sony_native.top_proof(p),'Sony private mismatch')
            require(sony_native.pcm_proof(api,src,sd['streams'][1])==sony_native.pcm_proof(api,p,d['streams'][1])==proof['sonyPCM'],'PCM mismatch')
            b[1]=a[1]
        else:
            if osv:require(api.container(src,True)==api.container(p,True),'OSV camd mismatch')
            else:api.container(src,False);api.container(p,False)
        require(a==b,'Packet or timeline mismatch')
        api.checked_tags(sd['format'],d['format'])
        for old,new in zip(sd['streams'],d['streams']):api.checked_tags(old,new)
        require(regular(src)==j['old'][:4],'Source moved')
        report.update(metadata=True,tracks=len(a),retimed=bool(proof.get('retimed')))
    require(regular(p)==j['new'][:4] and json.loads(journal.read_text())==j,'Product changed during inspection')
    return report
