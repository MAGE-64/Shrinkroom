"""Preserve original private payload bytes as evidence, not as an emulated camera file.
Use only bounded, qualified local source streams. RAW originals remain authoritative.
"""
import collections, hashlib, json, os, subprocess, xml.etree.ElementTree as ET
from pathlib import Path
from vault import require, regular, syncdir

PICTURE_XOCN_XT='060e2b34010201060e060d0319014500'
SONY_META={'060e2b34020501010d01030104010100':'system','060e2b34024301010d01030104010201':'aux','060e2b34010201010d01030117010201':'anc'}

def _save(folder,name,source,records):
    folder=Path(folder);target=folder/(name+'.bin'); manifest=[]; digest=hashlib.sha256(); offset=0
    with source.open('rb') as f,target.open('xb') as out:
        for record in records:
            size=record['size']; loc=record['pos']
            require(0<size<=16*1024**2 and 0<=loc<=source.stat().st_size-size,'Private payload outside source')
            f.seek(loc);payload=f.read(size);require(len(payload)==size,'Private payload truncated')
            h=hashlib.sha256(payload).hexdigest();out.write(payload);digest.update(payload)
            manifest.append(dict(record,offset=offset,sha256=h));offset+=size
        out.flush();os.fsync(out.fileno())
    with target.open('rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest()==digest.hexdigest(),'Private sidecar readback mismatch')
    return dict(name=target.name,bytes=offset,sha256=digest.hexdigest(),packets=manifest)

def mov_private(api,source,folder,streams):
    source=Path(source);before=regular(source); result=[]
    for s in streams:
        tag=s.get('codec_tag_string','')
        if s.get('codec_type')!='data' or tag.lower() not in ('djmd','dbgi','ctmd','tmcd'):continue
        cmd=[api.FP,'-v','error','-fflags','+noparse+nofillin','-protocol_whitelist','file','-select_streams',str(s['index']),'-show_packets','-show_entries','packet=pos,size,pts,dts,duration','-of','json',str(source)]
        p=subprocess.run(cmd,env=api.ENV,capture_output=True,check=True,timeout=180)
        packets=json.loads(p.stdout)['packets'];require(packets,'Private track has no packets')
        if s.get('nb_frames') is not None:require(len(packets)==int(s['nb_frames']),'Private track packet count mismatch')
        rec=[dict(pos=int(x['pos']),size=int(x['size']),pts=x.get('pts'),dts=x.get('dts'),duration=x.get('duration')) for x in packets]
        result.append(dict(track=s['index'],tag=tag,timeBase=s.get('time_base'),**_save(folder,f'track-{s["index"]}-{tag.lower()}',source,rec)))
    require(regular(source)==before,'Source changed during private extraction')
    syncdir(folder);return result

def sony_xocn_xt(source,xml,folder=None):
    """Deliberately narrow: verified Sony VENICE 4K X-OCN XT 23.976 sample format only."""
    source=Path(source);xml=Path(xml);before=regular(source);regular(xml)
    require(xml.stat().st_size<1024*1024,'Unexpected XML size')
    raw=xml.read_bytes();require(b'<!DOCTYPE' not in raw.upper() and b'<!ENTITY' not in raw.upper(),'XML has DTD/entity')
    root=ET.fromstring(raw);nodes={n.tag.rsplit('}',1)[-1]:n.attrib for n in root.iter()}
    fmt=nodes['VideoFrame'];layout=nodes['VideoLayout'];frames=int(nodes['Duration']['value'])
    require(fmt.get('videoCodec')=='F55_X-OCN_XT_4096_2160' and fmt.get('formatFps')=='23.98p' and layout.get('pixel')=='4096' and layout.get('numOfVerticalLine')=='2160' and frames>0,'Unqualified Sony RAW structure')
    count=collections.Counter();metas=collections.defaultdict(list);offset=0;positions=[]
    with source.open('rb') as f:
        while offset+17<=before[2]:
            f.seek(offset);key=f.read(16);b=f.read(1);require(key.startswith(bytes.fromhex('060e2b34')) and len(b)==1,'Invalid MXF KLV key')
            n=b[0]
            if n&128:
                k=n&127;require(1<=k<=8,'Invalid KLV BER length');v=f.read(k);require(len(v)==k,'Truncated BER');n=int.from_bytes(v,'big')
            start=f.tell();require(start+n<=before[2],'Truncated KLV')
            key=key.hex();count[key]+=1
            if key==PICTURE_XOCN_XT:positions.append(offset)
            if key in SONY_META:metas[key].append(dict(pos=start,size=n,ordinal=len(metas[key])))
            offset=start+n
    require(offset==before[2] and count[PICTURE_XOCN_XT]==frames and all(count[k]==frames for k in SONY_META),'Sony KLV frame count mismatch')
    steps={b-a for a,b in zip(positions,positions[1:])};require(len(steps)<=1,'Variable X-OCN edit units not qualified')
    evidence=dict(format=fmt['videoCodec'],raster=[4096,2160],rate='24000/1001',frames=frames,editUnit=next(iter(steps),None),xmlSHA256=hashlib.sha256(raw).hexdigest())
    if folder is not None:
        evidence['tracks']=[dict(key=k,tag=SONY_META[k],**_save(folder,'klv-'+SONY_META[k],source,v)) for k,v in metas.items()]
        syncdir(folder)
    require(regular(source)==before,'Sony source changed');return evidence
