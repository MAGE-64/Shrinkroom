"""Narrow Canon XFVC opaque-metadata-preserving rewrap; no generic UUID bypass."""
import hashlib,json,mmap,os,shutil,struct,signal,time,subprocess
from fractions import Fraction as F
from pathlib import Path
from vault import require,regular,stamp,syncdir,Vault
from sony_restore import boxes
import sony_native,sidecar
from runtime_paths import MP4BOX
UUID=bytes.fromhex('85c0b687820f11e08111f4ce462b6a48')
OFFSET=(b'stco',b'co64')
FTYP=bytes.fromhex('5846564300000001584656436d70343269736f32')
def guard(ok,msg):require(ok,'Canon HOLD · '+msg)
def children(d):return list(boxes(d))
def kinds(d):return [k for k,*_ in children(d)]
def items(d):
    a=children(d);guard(len({x[0] for x in a})==len(a),'duplicate box')
    return {k:bytes(d[s:e]) for k,s,b,e in a}
def payload(b):
    guard(len(b)>=8 and int.from_bytes(b[:4],'big')==len(b),'bounded ordinary box')
    return b[8:]
def atom(k,b):
    guard(len(b)+8<2**32,'metadata box overflow')
    return struct.pack('>I4s',len(b)+8,k)+b
def one(d,k):
    a=[(s,b,e) for x,s,b,e in children(d) if x==k];guard(len(a)==1,'single '+repr(k))
    s,b,e=a[0];return bytes(d[s:e])
def tracks(d):
    return [bytes(d[s:e]) for k,s,b,e in children(d) if k==b'trak']
def track_stbl(t):
    return payload(items(payload(items(payload(items(payload(t))[b'mdia']))[b'minf']))[b'stbl'])
def recognized(src,d):
    s=d.get('streams',[])
    return src.suffix.lower()=='.mp4' and d.get('format',{}).get('tags',{}).get('major_brand')=='XFVC' and len(s)>=3 and s[0].get('codec_name')=='h264' and [x.get('codec_tag_string') for x in s[-2:]]==['tmcd','cndm']
def metadata(d):
    top=children(d)
    guard([k for k,*_ in top]==[b'ftyp',b'moov',b'mdat'],'unqualified top-level layout')
    _,s,b,e=top[0];guard(bytes(d[b:e])==FTYP,'unqualified XFVC ftyp')
    _,s,b,e=top[1];guard(e-s<=8*1024**2,'movie metadata too large')
    m=bytes(d[b:e]);n=len(tracks(m))
    guard(n in (3,7) and kinds(m)==[b'uuid',b'udta',b'mvhd']+[b'trak']*n+[b'free'],'movie box order')
    u=one(m,b'uuid');guard(len(u)==65810 and payload(u)[:16]==UUID,'unqualified Canon private UUID')
    ud=payload(one(m,b'udta'));guard(kinds(ud)==[b'manu',b'modl',b'urat',b'free'] and b'Canon\x00' in payload(one(ud,b'manu')),'unqualified Canon udta')
    _,s,b,e=top[2];return m,(b,e)
def numeric_table(b,width):
    d=payload(b);guard(len(d)>=8 and d[:4]==bytes(4),'offset table version')
    n=int.from_bytes(d[4:8],'big');guard(0<n<=10_000_000 and len(d)==8+n*width,'offset table length')
    return [int.from_bytes(d[i:i+width],'big') for i in range(8,len(d),width)]
def offsets(st):
    k=[k for k in OFFSET if k in st];guard(len(k)==1,'chunk offset table')
    return numeric_table(st[k[0]],8 if k[0]==b'co64' else 4)
def co64(st):
    v=offsets(st);return atom(b'co64',bytes(4)+struct.pack('>I',len(v))+b''.join(struct.pack('>Q',x) for x in v))
def chunk_extents(st,extent):
    off=offsets(st);d=payload(st[b'stsc']);guard(len(d)>=8 and d[:4]==bytes(4),'stsc version');n=int.from_bytes(d[4:8],'big')
    guard(0<n<=len(off) and len(d)==8+12*n,'stsc length')
    rows=[struct.unpack_from('>III',d,x) for x in range(8,len(d),12)]
    guard(rows[0][0]==1 and all(0<c<=len(off) and count>0 and desc==1 for c,count,desc in rows) and all(a[0]<b[0] for a,b in zip(rows,rows[1:])),'stsc map')
    z=payload(st[b'stsz']);guard(len(z)>=12 and z[:4]==bytes(4),'stsz version')
    default,count=struct.unpack_from('>II',z,4);guard(0<count<=100_000_000 and len(z)==12+(0 if default else count*4),'stsz count')
    j=0;i=0;result=[]
    for chunk,start in enumerate(off,1):
        if j+1<len(rows) and rows[j+1][0]==chunk:j+=1
        k=rows[j][1];guard(i+k<=count,'chunk sample count')
        size=k*default if default else sum(struct.unpack_from('>I',z,12+4*t)[0] for t in range(i,i+k))
        guard(size>0 and extent[0]<=start<start+size<=extent[1],'chunk outside mdat')
        result.append((start,start+size));i+=k
    guard(i==count,'unmapped samples')
    if b'stss' in st:
        sync=numeric_table(st[b'stss'],4);guard(sync==sorted(set(sync)) and all(1<=i<=count for i in sync),'sync sample range')
    return result
def validate_chunks(m,extent):
    spans=[]
    for t in tracks(m):spans.extend(chunk_extents(items(track_stbl(t)),extent))
    spans.sort();guard(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),'overlapping media chunks')
def source_structure(src):
    with src.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as d:
        m,extent=metadata(d);ts=tracks(m);n=len(ts)
        for i,t in enumerate(ts):
            a=items(payload(t));last=i==n-1;tc=i==n-2
            guard(list(a)==([b'tkhd',b'edts',b'tref',b'mdia'] if last else [b'tkhd',b'mdia'] if tc else [b'tkhd',b'edts',b'mdia']),'track layout')
            if last:guard(payload(a[b'tref'])==bytes.fromhex('0000000c6364736300000001'),'cndm reference')
            if b'edts' in a:guard(kinds(payload(a[b'edts']))==[b'elst'],'edit list')
            md=items(payload(a[b'mdia']));guard(list(md)==[b'mdhd',b'hdlr',b'minf'],'media layout')
            guard(payload(md[b'hdlr'])[8:12]==(b'vide' if i==0 else b'tmcd' if tc else b'meta' if last else b'soun'),'track handler')
            mi=items(payload(md[b'minf']));guard(list(mi)==[b'vmhd' if i==0 else b'nmhd' if tc or last else b'smhd',b'dinf',b'stbl'],'media info layout')
            guard(payload(one(payload(mi[b'dinf']),b'dref'))==bytes.fromhex('00000000000000010000000c75726c2000000001'),'external data reference')
            st=items(payload(mi[b'stbl']));normal=[b'stsd',b'stts',b'stsc',b'stsz',b'co64']
            long=[b'stsd',b'stts',b'stss',b'ctts',b'stsc',b'stsz',b'co64',b'sdtp']
            guard(list(st)==normal or (i==0 and list(st)==long),'sample table shape')
            desc=payload(st[b'stsd']);guard(desc[:8]==bytes.fromhex('0000000000000001') and kinds(desc[8:])==[b'avc1' if i==0 else b'tmcd' if tc else b'cndm' if last else b'ipcm'],'sample description')
        validate_chunks(m,extent)
        return {'uuid':hashlib.sha256(one(m,b'uuid')).hexdigest(),'udta':hashlib.sha256(one(m,b'udta')).hexdigest(),'mvhd':hashlib.sha256(one(m,b'mvhd')).hexdigest(),'tracks':n}
def qualify(src,d):
    guard(recognized(src,d),'unqualified Canon source')
    s=d['streams'];v=s[0];n=len(s);fps=F(v.get('avg_frame_rate','0/1'))
    guard(n in (3,7) and [x.get('id') for x in s]==[hex(i+1) for i in range(n)] and
          (v.get('codec_tag_string'),v.get('pix_fmt'),v.get('field_order'),v.get('color_range'),v.get('color_space'))==('avc1','yuv422p10le','progressive','pc','bt709') and
          v.get('profile') in ('High 4:2:2','High 4:2:2 Intra') and (v.get('width'),v.get('height'))==(1920,1080) and
          (fps,v.get('time_base'))==((F(240000,1001),'1/240000') if n==7 else (F(30000,1001),'1/30000')) and F(v['r_frame_rate'])==fps and
          v.get('color_transfer') not in ('smpte2084','arib-std-b67') and not d.get('chapters') and not any(x.get('side_data_list') for x in s),'unqualified Canon 42210/timing profile')
    guard(int(v.get('nb_frames',0))>0 and all(x.get('start_pts')==0 for x in s),'source frame/time origin')
    for x in s[1:-2]:
        guard((x.get('codec_name'),x.get('codec_tag_string'),x.get('sample_rate'),x.get('channels'),x.get('bits_per_sample'),x.get('time_base'))==('pcm_s24be','ipcm','48000',1,24,'1/48000'),'unqualified Canon PCM')
    for x in s[-2:]:guard(x.get('codec_type')=='data' and x.get('time_base')==v['time_base'] and x.get('nb_frames')==v['nb_frames'] and x.get('duration_ts')==v['duration_ts'],'private/data timeline')
    guard(s[-2].get('tags',{}).get('timecode'),'missing timecode')
    return source_structure(src)
def reconcile_nonvideo(src,can,level):
    a=items(payload(src));b=items(payload(can))
    if level==b'stbl':
        ignore={*OFFSET,b'stsc'}
        guard(b'stsc' in a and b'stsc' in b and set(a)-ignore==set(b)-ignore,'nonvideo table shape')
        for k,x in a.items():
            if k not in ignore and k!=b'stsd':guard(x==b[k],'nonvideo sample table changed '+repr(k))
        return atom(level,b''.join(b[b'stsc'] if k==b'stsc' else co64(b) if k in OFFSET else x for k,x in a.items()))
    nested={b'trak':b'mdia',b'mdia':b'minf',b'minf':b'stbl'}[level]
    guard(nested in a and nested in b and set(b)<=set(a) and set(a)-set(b)<=({b'tref'} if level==b'trak' else set()),'nonvideo hierarchy changed')
    return atom(level,b''.join(reconcile_nonvideo(x,b[k],nested) if k==nested else x for k,x in a.items()))
def restore_movie(src,mid,dst):
    with src.open('rb') as sf,mid.open('rb') as cf,mmap.mmap(sf.fileno(),0,access=mmap.ACCESS_READ) as s,mmap.mmap(cf.fileno(),0,access=mmap.ACCESS_READ) as c:
        sm,_=metadata(s);top=children(c)
        mo=[x for x in top if x[0]==b'moov'];md=[x for x in top if x[0]==b'mdat']
        guard(len(mo)==len(md)==1 and all(k in (b'ftyp',b'moov',b'mdat',b'free',b'wide') for k,*_ in top),'candidate top layout')
        _,ms,mb,me=mo[0];_,ds,db,de=md[0];guard(me-ms<=8*1024**2,'candidate moov size');cm=bytes(c[mb:me])
        st,ct=tracks(sm),tracks(cm);guard(len(st)==len(ct),'candidate track count');validate_chunks(cm,(db,de))
        a,b=items(payload(st[0])),items(payload(ct[0]));guard(set(a)==set(b)=={b'tkhd',b'edts',b'mdia'},'video track shape')
        am,bm=items(payload(a[b'mdia'])),items(payload(b[b'mdia']));guard(set(am)==set(bm)=={b'mdhd',b'hdlr',b'minf'},'video media shape')
        ami,bmi=items(payload(am[b'minf'])),items(payload(bm[b'minf']));guard(set(ami)==set(bmi)=={b'vmhd',b'dinf',b'stbl'},'video info shape')
        newst=items(payload(bmi[b'stbl']));guard(kinds(payload(newst[b'stsd'])[8:])==[b'hvc1'],'candidate HEVC description')
        vtst=atom(b'stbl',b''.join(co64(newst) if k in OFFSET else x for k,x in newst.items()))
        minf=atom(b'minf',ami[b'vmhd']+ami[b'dinf']+vtst)
        # The original creation/modification dates and language are part of
        # the Canon source header. Restore mdhd only after exact v0 timing
        # fields match the generated track; otherwise hold (never guess).
        smd=payload(am[b'mdhd']);cmd=payload(bm[b'mdhd'])
        guard(len(smd)==len(cmd)==24 and smd[:4]==cmd[:4]==bytes(4) and smd[12:20]==cmd[12:20],'video mdhd timing incompatible')
        mdia=atom(b'mdia',am[b'mdhd']+am[b'hdlr']+minf)
        vt=atom(b'trak',a[b'tkhd']+b[b'edts']+mdia)
        ts=[vt]+[reconcile_nonvideo(x,y,b'trak') for x,y in zip(st[1:],ct[1:])]
        parts=[];i=0
        for k,a,b,e in children(sm):
            if k==b'trak':parts.append(ts[i]);i+=1
            elif k!=b'free':parts.append(sm[a:e])
        rem=me-ms-8-sum(map(len,parts));guard(rem>=8,'insufficient fixed-size movie padding')
        out=atom(b'moov',b''.join(parts)+atom(b'free',bytes(rem-8)));guard(len(out)==me-ms,'movie size changed')
        # Keep exact GPAC media location, never shift or guess any chunk offset.
        srcft=one(s,b'ftyp');cft=one(c,b'ftyp');guard(srcft==cft,'candidate XFVC ftyp differs')
        with dst.open('xb') as f:
            for i in range(0,ms,8*1024**2):f.write(c[i:min(ms,i+8*1024**2)])
            f.write(out)
            for i in range(me,len(c),8*1024**2):f.write(c[i:min(len(c),i+8*1024**2)])
            f.flush();os.fsync(f.fileno())
        guard(dst.stat().st_size==len(c),'candidate physical layout changed')
        def digest(d,a,b):
            h=hashlib.sha256()
            for i in range(a,b,8*1024**2):h.update(d[i:min(b,i+8*1024**2)])
            return h.hexdigest()
        with dst.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as o:
            ot=children(o);guard([(k,a,b,e) for k,a,b,e in ot]==top,'output top layout changed')
            guard(digest(o,db,de)==digest(c,db,de),'GPAC mdat altered')
            om=bytes(o[mb:me]);guard(om==payload(out),'written movie mismatch')
            for k in (b'uuid',b'udta',b'mvhd'):guard(one(om,k)==one(sm,k),'private/movie box changed')
            validate_chunks(om,(db,de))
        return dict(metadataAndMedia='PASS',mdatSHA256=digest(c,db,de),sourceMovieSHA256=hashlib.sha256(sm).hexdigest(),finalMovieSHA256=hashlib.sha256(out).hexdigest())
def pcm(api,p,s):
    i=s['index'];fmt='s24be';h=hashlib.sha256();n=0
    with subprocess.Popen([api.FF,'-v','error','-nostdin','-protocol_whitelist','file','-i',str(p),'-map','0:'+str(i),'-c:a','copy','-f',fmt,'pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=api.ENV,start_new_session=True) as proc:
        api.running=proc
        try:
            for block in iter(lambda:proc.stdout.read(1024**2),b''):h.update(block);n+=len(block)
            guard(proc.wait()==0,'PCM byte scan failed')
        finally:api.running=None
    rows=json.loads(api.run([api.FP,'-v','error','-select_streams',str(i),'-show_packets','-show_entries','packet=pts,dts,duration,size','-of','json',str(p)]))['packets'];end=0
    for r in rows:
        dur=int(r['duration']);guard(int(r['pts'])==int(r['dts'])==end and dur>0 and int(r['size'])==dur*3,'PCM sample timeline');end+=dur
    guard(n==end*3==int(s['nb_frames'])*3 and end==int(s['duration_ts']),'PCM sample total')
    return [n,h.hexdigest(),end]
def video_packet_proof(api,p):
    q=json.loads(api.run([api.FP,'-v','error','-select_streams','v:0','-show_packets','-show_data_hash','sha256','-show_entries','packet=pts,dts,duration,size,data_hash','-of','json',str(p)]))['packets']
    guard(q and all('data_hash' in x for x in q),'video packet proof')
    return hashlib.sha256(json.dumps(q,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def encode(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,policy_receipt=None):
    proof=qualify(src,d);v=d['streams'][0];fps=F(v['avg_frame_rate'])
    guard(c['codec']=='hevc' and (c['pixel'] or v['pix_fmt'])=='yuv422p10le' and not c['size'] and not c['fps'] and c['container'] in ('','mp4'),'preserve HEVC 42210 geometry/timeline/MP4')
    out=api.local(q['output']);guard(out.is_dir(),'choose output directory')
    target=max(old[2],int(float(d['format']['duration'])*float(c['rate'])*125000))
    guard(shutil.disk_usage(out).free>old[2]*3+target*4+128*1024**2,'insufficient rewrap space')
    folder=out/('Archive-'+time.strftime('%Y%m%d-%H%M%S')+'-'+os.urandom(5).hex());folder.mkdir(mode=0o700)
    api.send(stage='prepare',folder=str(folder));api.trial(folder,'hevc','yuv422p10le',c,'%dx%d'%(v['width'],v['height']),str(fps),'mp4')
    enc=folder/'encoded-video.MP4';nv=folder/'nonvideo.MP4';mid=folder/'candidate-no-ref.MP4';dst=folder/src.name
    args=api.system_command(src,v,c,folder,enc,old,strict_avc=True,video_only=True)
    hw=sony_native.run_video(api,args,folder,float(d['format']['duration']),fps,int(v['nb_frames']),label='Canon')
    api.send(stage='verify',progress=.90)
    sony_native.run(api,[str(MP4BOX),'-keep-utc','-rem','1','-out',str(nv),str(src)],folder,'canon-rem.log')
    sony_native.run(api,[str(MP4BOX),'-keep-utc','-add',str(enc)+'#video:ID=1:tkidx=1','-out',str(mid),str(nv)],folder,'canon-add.log')
    return finalize(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,folder,enc,mid,dst,proof,hw,policy_receipt)
def finalize(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,folder,enc,mid,dst,proof,hw,policy_receipt=None):
    v=d['streams'][0]
    guard(hw and hw.get('noFallback') is True and hw.get('decodedFrames')==hw.get('encodedFrames')==int(v['nb_frames']),'current hardware proof missing')
    rewrap=restore_movie(src,mid,dst);result=api.info(dst);w=result['streams'][0];binding=regular(dst)
    guard(len(d['streams'])==len(result['streams']) and w.get('codec_name')=='hevc' and w.get('codec_tag_string')=='hvc1','output tracks or codec')
    for k in ('width','height','pix_fmt','avg_frame_rate','r_frame_rate','time_base','start_pts','duration_ts','nb_frames','color_range','color_space','color_primaries','color_transfer','field_order','sample_aspect_ratio'):
        guard(v.get(k)==w.get(k),'video field '+k)
    api.checked_tags(d['format'],result['format']);api.checked_tags(v,w)
    xp=api.packets(src,d,False,False);yp=api.packets(dst,result,False,False);guard(xp[0]==yp[0] and xp[-2:]==yp[-2:],'video/data packet or timing mismatch')
    audio=[]
    for i,(a,b) in enumerate(zip(d['streams'][1:],result['streams'][1:]),1):
        for k in ('codec_type','codec_name','codec_tag_string','id','time_base','start_pts','duration_ts','nb_frames','sample_rate','channels','channel_layout','bits_per_sample','extradata_hash'):
            guard(a.get(k)==b.get(k),'nonvideo track '+str(i)+' '+k)
        api.checked_tags(a,b)
        if a['codec_type']=='audio':
            x=pcm(api,src,a);guard(x==pcm(api,dst,b),'PCM byte/timeline mismatch');audio.append({'track':i,'proof':x})
    guard(video_packet_proof(api,enc)==video_packet_proof(api,dst),'encoded video packets changed during rewrap')
    xml=sidecar.export_xml(src,dst,xmlBefore);cpf=sidecar.export_cpf(src,dst,cpfBefore)
    quality=sony_native.sampled_native_quality(api,src,dst,v,old,binding,folder)
    guard(stamp(src)==old,'source changed')
    verified=dict(exportOnly=True,canonHardwareProof=hw,canonSampledQuality=quality,canonPrivate=proof,canonRewrap=rewrap,canonPCM=audio,packets=xp,camd=[],xml=xml,cpf=cpf,output=api.describe(dst,result),throughVerificationSeconds=time.monotonic()-started)
    verified['output']['protection']='Canon XFVC · 仅独立导出 / Export only'
    if policy_receipt:verified['codecPolicyReceipt']=policy_receipt
    q['_volume'].check();syncdir(folder);signal.signal(signal.SIGTERM,signal.SIG_IGN)
    j=Vault(base).register(src,dst,old,verified,c['name'],binding,q.get('queueName'));api.send(stage='verify',progress=1);return j
