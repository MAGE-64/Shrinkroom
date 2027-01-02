"""Constrained Sony XAVC RTMD workflow based on locally validated archive pipeline."""
import hashlib,os,signal,subprocess,shutil,time,struct,json,re
from pathlib import Path
from fractions import Fraction as F
from vault import require,regular,stamp,syncdir,Vault
import sidecar,sony_guard
from sony_restore import restore_meta,atoms,boxes
import mmap
from runtime_paths import MP4BOX
MP4BOX=str(MP4BOX)

def recognized(src,d):
    if src.suffix.lower()!='.mp4' or d['format'].get('tags',{}).get('major_brand')!='XAVC':return False
    s=d['streams']
    return len(s)==3 and [x.get('id') for x in s]==['0x1','0x2','0x3'] and s[0].get('codec_name') in ('h264','hevc') and s[1].get('codec_type')=='audio' and s[2].get('codec_tag_string')=='rtmd'

def run(api,cmd,folder,name):
    with (folder/name).open('x') as log:
        log.write(repr(cmd)+'\n');log.flush()
        with subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=api.ENV,start_new_session=True) as proc:
            api.running=proc
            try:require(proc.wait()==0,'Sony stage failed: '+name)
            finally:api.running=None

def run_video(api,cmd,folder,seconds,fps,strict_frames=None,label="Sony"):
    begin=time.monotonic()
    with (folder/(label.lower()+'-encode.log')).open('x') as log:
        log.write(repr(cmd)+'\n');log.flush()
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=api.ENV,cwd=folder,text=True,errors='replace',start_new_session=True) as proc:
            api.running=proc;frames=0;decode_proof=None;encode_proof=None
            try:
                for line in proc.stdout:
                    log.write(line)
                    if line.startswith('SYSTEM_VT_HARDWARE_DECODE_PASS '):
                        m=re.fullmatch(r'SYSTEM_VT_HARDWARE_DECODE_PASS compressed=(\d+) decoded=(\d+) no_fallback=true',line.strip())
                        if m:decode_proof=[int(m.group(1)),int(m.group(2))]
                    if line.startswith('SYSTEM_VT_HARDWARE_PASS '):
                        m=re.match(r'SYSTEM_VT_HARDWARE_PASS read=(\d+) encoded=(\d+) ',line)
                        if m:encode_proof=[int(m.group(1)),int(m.group(2))]
                    if line.startswith('frame=') and line.split('=',1)[1].strip().isdigit():frames=int(line.split('=',1)[1])
                    if line.startswith('out_time_us=') and line.split('=',1)[1].strip().isdigit():
                        sec=max(int(line.split('=',1)[1])/1e6,frames/float(fps));api.send(stage='encode',progress=min(.89,sec/max(.01,seconds)*.89),speed=sec/max(.01,time.monotonic()-begin));log.flush()
                require(proc.wait()==0,label+' hardware encoder failed')
                if strict_frames is not None:
                    require(decode_proof==encode_proof==[strict_frames,strict_frames],label+' HOLD · actual strict hardware decoder/encoder proof missing')
                    return {'decodedFrames':decode_proof[1],'encodedFrames':encode_proof[1],'hardwareDecoder':True,'hardwareEncoder':True,'noFallback':True}
                return None
            finally:api.running=None

def top_proof(p):
    out=[]
    with p.open('rb') as f:
        with mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as d:
            for k,a,b,e in boxes(d):
                require(k in (b'ftyp',b'uuid',b'meta',b'free',b'wide',b'moov',b'mdat',b'skip'),'Unrecognized Sony top-level box '+repr(k))
                if k in (b'ftyp',b'uuid',b'meta'):out.append((k.decode(),hashlib.sha256(d[a:e]).hexdigest()))
    return sorted(out)

def pcm_proof(api,path,stream):
    formats={'pcm_s16be':'s16be','pcm_s24be':'s24be','pcm_s16le':'s16le','pcm_s24le':'s24le'}
    fmt=formats[stream['codec_name']]
    p=subprocess.Popen([api.FF,'-v','error','-nostdin','-protocol_whitelist','file','-i',str(path),'-map','0:a:0','-c:a','copy','-f',fmt,'pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=api.ENV,start_new_session=True)
    api.running=p
    try:
        h=hashlib.sha256();n=0
        for block in iter(lambda:p.stdout.read(1024*1024),b''):h.update(block);n+=len(block)
        require(p.wait()==0,'PCM byte scan failed')
    finally:api.running=None
    rows=json.loads(api.run([api.FP,'-v','error','-protocol_whitelist','file','-select_streams','a:0','-show_packets','-show_entries','packet=pts,dts,duration','-of','json',str(path)]))['packets']
    require(rows,'Empty PCM timeline');tb=F(stream['time_base']);start=int(rows[0]['pts']);end=start
    for row in rows:
        require(int(row['pts'])==int(row['dts'])==end and int(row['duration'])>0,'PCM timeline discontinuity');end+=int(row['duration'])
    require(n==int(stream['nb_frames'])*4 and start==0 and end==int(stream['duration_ts']),'PCM sample count mismatch')
    return [n,h.hexdigest(),str(start*tb),str(end*tb)]

def encode(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,policy_receipt=None):
    v,au,rt=d['streams'];pixel=c['pixel'] or v['pix_fmt'];fps=F(v['avg_frame_rate']);policy=q.get('codecPolicy','preserve')
    sony_guard.qualify(d)
    from source_codec_policy import requires_hevc
    eligible=requires_hevc(v.get('codec_name'),v.get('pix_fmt'))
    native_hevc=sony_guard.hevc_source(d)
    if native_hevc:
        require(policy in ('preserve','hevc') and c['codec']=='hevc' and pixel=='yuv422p10le',
                'Sony HOLD · 原生 HEVC 10-bit 4:2:2 必须保持 HEVC/位深/色度 / Native HEVC 10-bit 4:2:2 requires HEVC and exact chroma/depth')
        policy_receipt=dict(sourceCodec='hevc',sourcePixel=pixel,requestedPolicy=policy,storedPresetCodec=c['codec'],
            effectiveCodec='hevc',effectivePixel=pixel,codecOverride=False,reason='SONY_NATIVE_HEVC_42210_PRESERVE',
            message='Sony HEVC 10-bit 4:2:2 · 保持原生 HEVC / Preserve native HEVC')
    else:
        require((policy=='hevc' or (policy=='preserve' and eligible and policy_receipt is not None)) and c['codec']=='hevc','Sony HOLD · 10-bit 4:2:2 requires HEVC / 请使用 HEVC，成品仅导出')
    require(not eligible or pixel=='yuv422p10le','Sony HOLD · 10-bit 4:2:2 must be preserved')
    proof=sony_guard.structure(src,native_hevc=native_hevc)
    require(Path(MP4BOX).is_file(),'Sony metadata workflow requires GPAC MP4Box')
    require(recognized(src,d) and all(not c[k] for k in ('size','fps')) and c['container'] in ('','mp4') and pixel==v['pix_fmt'] and c['codec'] in ('hevc','h264'),'Sony RTMD: preserve geometry, FPS, bit depth, chroma and MP4')
    require(v.get('field_order','progressive') in ('unknown','progressive') and not v.get('side_data_list') and not d.get('chapters'),'Unsupported Sony track/source structure')
    require(au.get('codec_name') in ('pcm_s16be','pcm_s24be','pcm_s16le','pcm_s24le','aac'),'Unsupported Sony audio')
    require(F(v['time_base']).numerator==1,'Unsupported Sony time base')
    before=top_proof(src);require(any(k=='uuid' for k,h in before) and any(k=='meta' for k,h in before),'Sony private metadata shape not qualified')
    out=api.local(q['output']);require(out.is_dir(),'Choose an output directory')
    # Four intermediate copies and final candidate: capacity guard before encoding.
    target=max(old[2],int(float(d['format']['duration'])*float(c['rate'])*125000))
    require(shutil.disk_usage(out).free>old[2]*3+target*4+128*1024**2,'Insufficient space for Sony rewrap')
    folder=out/('Archive-'+time.strftime('%Y%m%d-%H%M%S')+'-'+os.urandom(5).hex());folder.mkdir(mode=0o700)
    if policy_receipt:
        with (folder/'codec-policy.json').open('x') as f:json.dump(policy_receipt,f,ensure_ascii=False)
    api.send(stage='prepare',folder=str(folder));api.trial(folder,c['codec'],pixel,c,'%dx%d'%(v['width'],v['height']),str(fps),'mp4')
    enc=folder/'encoded-video.MP4';nv=folder/'nonvideo.MP4';mid=folder/'candidate-no-ref.MP4';ref=folder/'candidate-ref.MP4';dst=folder/src.name
    args=[api.FF,'-hide_banner','-nostdin','-v','warning','-n','-progress','pipe:1','-protocol_whitelist','file','-i',str(src),'-map','0:v:0','-an','-sn','-dn','-map_metadata','-1','-map_chapters','-1',*api.codecargs(c['codec'],pixel,c),'-video_track_timescale',str(F(v['time_base']).denominator),'-write_tmcd','0','-brand','XAVC','-fps_mode','passthrough']
    for key,opt in [('color_range','-color_range'),('color_space','-colorspace'),('color_primaries','-color_primaries'),('color_transfer','-color_trc')]:
        value=v.get(key);args += [opt,value if value not in (None,'unknown','reserved') else '2'] if key!='color_range' else ([opt,value] if value in ('tv','pc') else [])
    if c['codec']=='h264' and v.get('color_range') in ('tv','pc'):args+=['-bsf:v','h264_metadata=video_full_range_flag='+('1' if v['color_range']=='pc' else '0')]
    args=api.system_command(src,v,c,folder,enc,old,sony=True,strict_hevc=native_hevc);api.send(stage='encode',progress=0,speed=0);hardware_proof=run_video(api,args,folder,float(d['format']['duration']),fps,int(v['nb_frames']) if native_hevc else None)
    api.send(stage='verify',progress=.9);run(api,[MP4BOX,'-keep-utc','-rem','1','-out',str(nv),str(src)],folder,'sony-rem.log');run(api,[MP4BOX,'-keep-utc','-add',str(enc)+'#video:ID=1:tkidx=1','-out',str(mid),str(nv)],folder,'sony-add.log');run(api,[MP4BOX,'-keep-utc','-ref','3:cdsc:1','-out',str(ref),str(mid)],folder,'sony-ref.log')
    return finalize(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,ref,dst,before,proof,policy_receipt,hardware_proof)

def sampled_native_quality(api,src,dst,v,old,binding,folder):
    """Three equal-PTS full-range 42210 samples, independent system decoder.
    Generated sample rasters are temporary, never source media or unique evidence."""
    w,h,n=int(v['width']),int(v['height']),int(v['nb_frames'])
    ids=sorted({0,(n-1)//2,n-1})
    size=w*h*4*len(ids)
    require(w>0 and h>0 and w%2==0 and w*h<=40_000_000 and shutil.disk_usage(folder).free>2*size+128*1024**2,'Sony HOLD · quality sample space/raster')
    qa=folder/'sony-quality';qa.mkdir(mode=0o700)
    a,b=qa/'source.yuv',qa/'candidate.yuv';helper=Path(__file__).with_name('RawArchiveFrameProbe')
    timing=json.loads((folder/'system-timing.json').read_text())['inputs']
    require(len(timing)==n,'Sony HOLD · sample timing manifest count')
    seek=[dict(index=i,**{k:timing[i][k] for k in ('pts','duration','scale')}) for i in ids]
    seekpath=qa/'seek-points.json'
    with seekpath.open('x') as f:json.dump(seek,f)
    def frames(path,output,log):
        q=subprocess.run([str(helper),str(path),str(output),','.join(map(str,ids)),'full',str(seekpath)],env=api.ENV,capture_output=True,text=True,timeout=300,check=True)
        (qa/log).write_text(q.stdout)
        require('RAW_QA_FRAME_PASS' in q.stdout and 'QA_EXACT_SEEK_PASS' in q.stdout and output.stat().st_size==size,'Sony HOLD · sample extraction mismatch')
        records=[(int(i),F(int(t),int(scale))) for i,t,scale in re.findall(r'^QA_PTS (\d+) (-?\d+) (\d+)$',q.stdout,re.M)]
        require([i for i,_ in records]==ids,'Sony HOLD · sample PTS missing')
        return records
    first=frames(src,a,'source-pts.log');second=frames(dst,b,'candidate-pts.log')
    require(first==second,'Sony HOLD · sampled frames not aligned')
    cmd=[api.FF,'-hide_banner','-v','error','-nostdin','-f','rawvideo','-pixel_format','yuv422p10le','-video_size',f'{w}x{h}','-framerate','1','-i',str(a),'-f','rawvideo','-pixel_format','yuv422p10le','-video_size',f'{w}x{h}','-framerate','1','-i',str(b)]
    for filt in ('psnr','ssim'):
        subprocess.run([*cmd,'-lavfi',filt+'=stats_file='+filt+'.log','-f','null','-'],env=api.ENV,cwd=qa,capture_output=True,timeout=180,check=True)
    def rows(name):
        return [{k:(float(val) if val!='inf' else 999.) for k,val in re.findall(r'(\w+):([0-9.]+|inf)',line)} for line in (qa/name).read_text().splitlines()]
    ps,ss=rows('psnr.log'),rows('ssim.log')
    require(len(ps)==len(ss)==len(ids),'Sony HOLD · sampled metrics incomplete')
    require(all(x.get('psnr_y',0)>=35 and x.get('psnr_u',0)>=32 and x.get('psnr_v',0)>=32 for x in ps) and all(x.get('All',0)>=0.95 for x in ss),'Sony HOLD · sampled quality below gate (Y35/U32/V32, SSIM0.95)')
    require(regular(src)==old[:4] and regular(dst)==binding,'Sony HOLD · source or output changed during sample QA')
    proof=dict(status='PASS',method='Independent system exact-PTS seek, full-range 10-bit 4:2:2; three sample frames, no whole-clip QA decode',frameIndices=ids,pts=[str(x[1]) for x in first],psnr=ps,ssim=ss,thresholds={'Y':35,'U':32,'V':32,'SSIM':0.95})
    with (qa/'quality.json').open('x') as out:json.dump(proof,out,ensure_ascii=False);out.flush();os.fsync(out.fileno())
    # Only own generated rasters after retained metrics and verified source/target.
    a.unlink();b.unlink();syncdir(qa)
    return proof

def finalize(api,base,q,src,d,old,c,xmlBefore,cpfBefore,started,ref,dst,before,proof,policy_receipt=None,hardware_proof=None):
    folder=dst.parent;v,au,rt=d['streams'];pixel=v['pix_fmt'];fps=F(v['avg_frame_rate'])
    sa,ta=restore_meta(src,ref,dst);require(top_proof(dst)==before,'Sony top metadata mismatch');diff=[k for k in set(sa)|set(ta) if sa.get(k)!=ta.get(k) and k.startswith(('track2/','track3/','top/'))];require(not diff,'Sony private/nonvideo atoms changed: '+repr(diff))
    result=api.info(dst);require(recognized(dst,result),'Sony output track structure mismatch');vv,aa,rr=result['streams']
    binding=regular(dst)
    sony_guard.qualify(result,True)
    require(sony_guard.structure(dst,True)==proof,'Sony nested UUID or header mismatch')
    api.checked_tags(v,vv);api.checked_tags(d['format'],result['format'])
    require(vv['codec_name']==c['codec'] and vv['pix_fmt']==pixel and (vv['width'],vv['height'])==(v['width'],v['height']) and F(vv['avg_frame_rate'])==fps,'Sony video spec mismatch')
    norm=lambda val:None if val in (None,'unknown','unspecified','N/A') else val
    for key in ('color_range','color_space','color_primaries','color_transfer','field_order','sample_aspect_ratio','time_base','nb_frames','start_pts'):
        require(norm(v.get(key))==norm(vv.get(key)),'Sony field mismatch: '+key)
    for a,b in [(au,aa),(rt,rr)]:
        for key in ('codec_name','codec_tag_string','time_base','sample_rate','channels','channel_layout','nb_frames','start_pts','extradata_hash'):
            require(a.get(key)==b.get(key),'Sony nonvideo field changed: '+key)
        api.checked_tags(a,b)
    x=api.packets(src,d,False,False);y=api.packets(dst,result,False,False);require(x[0]==y[0] and x[2]==y[2],'Sony video or RTMD timeline changed')
    require(x[0][0]==x[2][0]==int(v['nb_frames']),'Sony frame count mismatch')
    pcm=None
    if au['codec_name'].startswith('pcm_'):
        pcm=pcm_proof(api,src,au);require(pcm==pcm_proof(api,dst,aa),'Sony PCM bytes or timeline changed')
    else:require(x[1]==y[1],'Sony compressed audio packets changed')
    xml=sidecar.export_xml(src,dst,xmlBefore);cpf=sidecar.export_cpf(src,dst,cpfBefore);native_hevc=sony_guard.hevc_source(d)
    require((regular(src)==old[:4] if native_hevc else stamp(src)==old),'Sony original changed')
    if native_hevc:require(hardware_proof and hardware_proof.get('noFallback') is True,'Sony HOLD · missing current native hardware proof')
    quality=sampled_native_quality(api,src,dst,v,old,binding,folder) if native_hevc else None
    verified=dict(exportOnly=True,sonyNativeHardwareDecode=bool(hardware_proof and hardware_proof.get('hardwareDecoder')),sonyHardwareProof=hardware_proof,sonySampledQuality=quality,sonyHeaders=proof,packets=x,camd=[],sonyPrivate=before,sonyPCM=pcm,output=api.describe(dst,result),xml=xml,cpf=cpf,encodingAndMuxSeconds=time.monotonic()-started,throughVerificationSeconds=time.monotonic()-started)
    verified['output']['protection']='Sony XAVC · 仅导出 / Export only'
    if policy_receipt:verified['codecPolicyReceipt']=policy_receipt
    with dst.open('rb') as f:os.fsync(f.fileno())
    q["_volume"].check()
    syncdir(folder);signal.signal(signal.SIGTERM,signal.SIG_IGN);j=Vault(base).register(src,dst,old,verified,c['name'],binding,q.get('queueName'))
    api.send(stage='verify',progress=1);return j
