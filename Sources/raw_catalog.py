"""Blackmagic Resolve 21.1 macOS video RAW catalog, not per-camera tested support.
Source: https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_21_Supported_Codec_List.pdf
Every attempted clip must be recognized by actual installed Resolve and pass job checks.
"""
import re,math
from fractions import Fraction
from pathlib import Path
from vault import require

CATALOG={
 'prores_raw':('mov',), 'arri_raw':('ari','arx','mxf'), 'arri_core':('mxf',),
 'blackmagic_raw':('braw',),'canon_raw':('crm','rmf','mov'),
 'cintel_raw':('cri',),'nikon_raw':('nev',),'panasonic_raw':('vrw',),
 'phantom_raw':('cine',),'red_raw':('r3d',),'sony_raw_xocn':('mxf',),
 'cinema_dng_sequence':('dng',),'action_cam_raw':('cdx',),
}
SINGLE=set(x for v in CATALOG.values() for x in v)-{'dng','cdx'}
RAW_MARKER=re.compile(r'raw|x[ -]?ocn|arricore|redcode|braw|cinema[ -]?dng',re.I)
COMPRESSED={'h264','hevc','mpeg2video','mpeg4','prores','dnxhd','av1','vp9','mjpeg'}
RATE_OPTIONS={'24000/1001':'23.976','24':'24','25':'25','30000/1001':'29.97','30':'30','48000/1001':'47.952','48':'48','50':'50','60000/1001':'59.94','60':'60','100':'100','120000/1001':'119.88','120':'120'}
GAMUT_ALIASES={'S-Gamut3.Cine':'Sony S-Gamut3.Cine','S-Gamut3':'Sony S-Gamut3','S-Gamut':'Sony S-Gamut','REDWideGamutRGB':'RED Wide Gamut RGB'}

def candidate(src,sd):
    ext=src.suffix.lower().lstrip('.')
    if ext not in SINGLE:return False
    if ext in ('mov','mxf'):
        videos=[s for s in (sd or {}).get('streams',[]) if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')]
        if any(s.get('codec_name','') in COMPRESSED for s in videos):return False
        if ext=='mov' and videos and not any(RAW_MARKER.search(str(s.get('codec_name',''))) or s.get('codec_tag_string','').lower() in ('aprn','aprh','craw') for s in videos):return False
    return True

def make_profile(src,sd,props):
    ext=src.suffix.lower().lstrip('.');require(candidate(src,sd),'Not a vendor-listed video RAW candidate')
    if ext in ('mov','mxf'):
        fmt=' '.join(str(props.get(k) or '') for k in ('Codec','Video Codec','Camera Format','Format'))
        source_codes=' '.join(str(s.get('codec_name',''))+' '+str(s.get('codec_tag_string','')) for s in (sd or {}).get('streams',[]) if s.get('codec_type')=='video')
        # A generic MXF container is not proof of RAW. The actual decoder needs a RAW marker.
        require(RAW_MARKER.search(fmt) or RAW_MARKER.search(source_codes) or re.search(r'\b(aprn|aprh|craw)\b',source_codes,re.I),'HOLD · ambiguous MOV/MXF RAW identity')
    res=re.fullmatch(r'\s*(\d+)\s*[xX×]\s*(\d+)\s*',str(props.get('Resolution') or ''))
    require(res,'Resolve did not identify source dimensions');w,h=map(int,res.groups());require(w>0 and h>0 and w%2==0 and h%2==0,'Unsupported output raster')
    frames=int(props.get('Frames') or 0);require(frames>1,'Single image/sequence not qualified as one video clip')
    fps=float(props.get('FPS') or 0);require(math.isfinite(fps),'Invalid source FPS')
    rates=[k for k in RATE_OPTIONS if abs(float(Fraction(k))-fps)<0.006]
    require(len(rates)==1,'Unknown or variable frame rate');r=rates[0]
    tc=str(props.get('Start TC') or '');require(re.fullmatch(r'\d{2}:\d{2}:\d{2}[:;]\d{2,3}',tc),'Source timecode unavailable')
    color=str(props.get('Input Color Space') or '').strip();gamma=str(props.get('Input Gamma') or '').strip()
    require(color and gamma and gamma.lower() not in ('unknown','auto','none','linear','rec.709','gamma 2.4','srgb'),'HOLD · source wide gamut/Log interpretation unclear')
    gamut=color.split('/')[0].strip();require(gamut.lower() not in ('unknown','auto','rec.709','srgb','none'),'HOLD · source wide gamut unknown')
    gamut=GAMUT_ALIASES.get(gamut,gamut)
    audio=props.get('Audio Ch');require(audio is not None,'Resolve audio channel count unknown')
    count=int(audio or 0);require(0<=count<=32,'Unsupported reported audio channel count')
    source_audio=[s for s in (sd or {}).get('streams',[]) if s.get('codec_type')=='audio']
    independent=bool(count==0 or source_audio and all(str(s.get('codec_name','')).startswith('pcm_s') for s in source_audio) and sum(int(s['channels']) for s in source_audio)==count)
    bits=int(props.get('Audio Bit Depth') or 24);require(bits in (16,24,32),'Unsupported audio precision')
    rate_text=str(props.get('Audio Sample Rate') or '48000');rate_num=re.search(r'\d+(?:\.\d+)?',rate_text);hz=int(float(rate_num[0])*(1000 if 'khz' in rate_text.lower() else 1)) if rate_num else 48000
    require(hz in (44100,48000,96000,192000),'Unsupported audio sample rate')
    return dict(kind='resolve_catalog',backend='resolve',width=w,height=h,frames=frames,rate=r,resolveFps=RATE_OPTIONS[r],timecode=tc,gamut=gamut,gamma=gamma,clipGamut=color.split('/')[0].strip(),sourceAudio=bool(count and independent),bridgeAudio=bool(count and not independent),audioChannels=count,audioBits=bits,audioRate=hz,formatTested=False,declaredBy='DaVinci Resolve 21.1 macOS vendor catalog')
