"""Strict structural proof for the tested Sony XAVC / RTMD family only."""
from fractions import Fraction as F
import hashlib,mmap,struct
from vault import require
from sony_restore import boxes

def guard(ok,detail):
    require(ok,'Sony HOLD · '+detail)

def hevc_source(d):
    return (d['streams'][0].get('codec_name'),d['streams'][0].get('codec_tag_string'))==('hevc','hvc1')

def qualify(d,output=False):
    guard(len(d.get('streams',[]))==3,'track count')
    v,a,r=d['streams']
    native_hevc=not output and hevc_source(d)
    guard([s.get('codec_type') for s in (v,a,r)]==['video','audio','data'] and
          [s.get('id') for s in (v,a,r)]==['0x1','0x2','0x3'] and r.get('codec_tag_string')=='rtmd','track layout')
    guard((v.get('codec_name'),v.get('codec_tag_string'))==(('hevc','hvc1') if output or native_hevc else ('h264','avc1'))
          and v.get('pix_fmt')=='yuv422p10le' and v.get('field_order')=='progressive'
          and v.get('color_transfer') not in ('smpte2084','arib-std-b67')
          and not any(s.get('side_data_list') for s in (v,a,r)) and not d.get('chapters'),'unsupported video')
    if native_hevc:
        # Narrow native HEVC qualification: 4K50/59.94/100/119.88p, full-range Rext,
        # exact three-track Sony structure. Other native HEVC profiles stay HOLD.
        guard(v.get('profile')=='Rext' and v.get('color_range')=='pc' and
              (v.get('width'),v.get('height'))==(3840,2160) and
              (F(v.get('avg_frame_rate','0/1')),v.get('time_base')) in ((F(50),'1/50000'),(F(60000,1001),'1/60000'),(F(100),'1/100000'),(F(120000,1001),'1/120000')) and
              v.get('sample_aspect_ratio')=='1:1','unqualified native HEVC profile')
    guard((a.get('codec_name'),a.get('codec_tag_string'),a.get('sample_rate'),a.get('channels'))==
          ('pcm_s16be','twos','48000',2) and a.get('time_base')=='1/48000','untested audio')
    guard(int(v.get('nb_frames',0))>0 and r.get('nb_frames')==v['nb_frames'] and
          v['time_base']==r['time_base'] and v['duration_ts']==r['duration_ts'] and
          F(v['avg_frame_rate'])==F(v['r_frame_rate'])>0 and all(s.get('start_pts')==0 for s in (v,a,r))
          and r.get('tags',{}).get('timecode'),'timeline or timecode')

def segments(d,kind):
    return [x for x in boxes(d) if x[0]==kind]

def single(d,k):
    items=segments(d,k)
    guard(len(items)==1 and items[0][2]-items[0][1]==8,'missing or duplicate '+repr(k))
    _,a,b,e=items[0]
    return d[a:e]

def payload(d,k):return single(d,k)[8:]
def kinds(d,expected):
    guard([k.decode('ascii').rstrip() for k,*_ in boxes(d)]==expected.split(),'unqualified box layout '+expected)

def structure(path,output=False,native_hevc=False):
    with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as d:
        top=[k for k,a,b,e in boxes(d) if k!=b'free']
        guard(top==[b'ftyp',b'uuid',b'mdat',b'moov',b'meta'],'top-level shape')
        guard(all(e-a<=64*1024**2 for k,a,b,e in boxes(d) if k not in (b'mdat',b'free')),'oversized metadata')
        guard(payload(d,b'uuid')[:16].hex()=='50524f4621d24fcebb88695cfac9c740','PROF UUID')
        meta=payload(d,b'meta');kinds(meta[4:],'hdlr iinf iloc idat xml ')
        movie=payload(d,b'moov')
        kinds(movie,'mvhd trak trak trak uuid')
        track=[movie[b:e] for _,a,b,e in segments(movie,b'trak')]
        proof={}
        def record(name,raw):proof[name]=hashlib.sha256(raw).hexdigest()
        for i,part in enumerate([movie,*track]):
            uuid=single(part,b'uuid')
            guard(uuid[8:24].hex()=='55534d5421d24fcebb88695cfac9c740','USMT UUID')
            record('uuid-'+str(i),uuid)
            if not i:continue
            kinds(part,'tkhd tref edts mdia uuid' if i==3 else 'tkhd edts mdia uuid')
            if i==3:
                tref=payload(part,b'tref');kinds(tref,'cdsc')
                guard(payload(tref,b'cdsc')==struct.pack('>I',1),'RTMD reference')
            kinds(payload(part,b'edts'),'elst')
            mdia=payload(part,b'mdia');kinds(mdia,'mdhd hdlr minf')
            for k in (b'mdhd',b'hdlr'):record(str(i)+k.decode(),single(mdia,k))
            record(str(i)+'tkhd',single(part,b'tkhd'))
            mi=payload(mdia,b'minf');kinds(mi,['','vmhd','smhd','nmhd'][i]+' dinf stbl')
            di=payload(mi,b'dinf');kinds(di,'dref')
            guard(payload(di,b'dref')==bytes.fromhex('00000000000000010000000c75726c2000000001'),'external data reference')
            st=payload(mi,b'stbl')
            kinds(st,('stsd stts stss stsc stsz stco' if output else 'stsd stts ctts stsc stsz stco stss') if i==1 else 'stsd stts stsc stsz stco')
            desc=payload(st,b'stsd')
            guard(desc[:8]==bytes.fromhex('0000000000000001'),'sample descriptions')
            kinds(desc[8:],[ '', 'hvc1' if output or native_hevc else 'avc1','twos','rtmd'][i])
            if i==1:kinds(desc[94:],'hvcC fiel pasp btrt' if output else ('hvcC' if native_hevc else 'avcC'))
        return proof

def pack(k,data):return struct.pack('>I4s',8+len(data),k)+data

def rebuild(s,c):
    """Keep source track headers/private UUIDs. Preserve encoded edit and chunk offsets."""
    src=payload(s,b'moov');ref=payload(c,b'moov')
    guard(len(src)<=64*1024**2 and len(ref)<=64*1024**2,'movie size')
    kinds(ref,'mvhd iods trak trak trak uuid')
    tracks=[]
    for (_,_,a,b),(_,_,x,y) in zip(segments(src,b'trak'),segments(ref,b'trak')):
        old=src[a:b];new=ref[x:y]
        if tracks:
            tracks.append(pack(b'trak',new));continue
        kinds(new,'tkhd edts mdia')
        om=payload(old,b'mdia');nm=payload(new,b'mdia')
        guard(payload(old,b'tkhd')[12:]==payload(new,b'tkhd')[12:] and
              payload(om,b'mdhd')[12:]==payload(nm,b'mdhd')[12:],'track header timing')
        md=single(om,b'mdhd')+single(om,b'hdlr')+single(nm,b'minf')
        tracks.append(pack(b'trak',single(old,b'tkhd')+single(new,b'edts')+pack(b'mdia',md)+single(old,b'uuid')))
    return pack(b'moov',single(src,b'mvhd')+b''.join(tracks)+single(src,b'uuid'))
