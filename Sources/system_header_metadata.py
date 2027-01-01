"""Read compressed H.264/HEVC metadata without decoding pixels.
Prototype: strict SPS/VUI extraction via the decoder-disabled FFmpeg trace_headers BSF.
Conflicting or unsupported metadata is never replaced by guessed fields.
"""
import re,subprocess
class HeaderHold(ValueError):pass
LINE=re.compile(r'\]\s+\d+\s+([A-Za-z0-9_]+)\s+[01]+\s+=\s+(-?\d+)\s*$',re.M)
PIX={(1,0):'yuv420p',(1,2):'yuv420p10le',(2,2):'yuv422p10le',(3,2):'yuv444p10le'}
PRIM={1:'bt709',4:'bt470m',5:'bt470bg',6:'smpte170m',7:'smpte240m',8:'film',9:'bt2020',10:'smpte428',11:'smpte431',12:'smpte432',22:'jedec-p22'}
TRC={1:'bt709',4:'gamma22',5:'gamma28',6:'smpte170m',7:'smpte240m',8:'linear',9:'log',10:'log_sqrt',11:'iec61966-2-4',12:'bt1361e',13:'iec61966-2-1',14:'bt2020-10',15:'bt2020-12',16:'smpte2084',17:'smpte428',18:'arib-std-b67'}
MATRIX={0:'gbr',1:'bt709',4:'fcc',5:'bt470bg',6:'smpte170m',7:'smpte240m',8:'ycgco',9:'bt2020nc',10:'bt2020c',11:'smpte2085',12:'chroma-derived-nc',13:'chroma-derived-c',14:'ictcp'}
SAR={1:"1:1",2:"12:11",3:"10:11",4:"16:11",5:"40:33",6:"24:11",7:"20:11",8:"32:11",9:"80:33",10:"18:11",11:"15:11",12:"64:33",13:"160:99",14:"4:3",15:"3:2",16:"2:1"}
H264_PROFILE={66:'Baseline',77:'Main',88:'Extended',100:'High',110:'High 10',122:'High 4:2:2',244:'High 4:4:4 Predictive'}
HEVC_PROFILE={1:'Main',2:'Main 10',3:'Main Still Picture',4:'Rext'}
def metadata(ff,env,path,stream):
 codec=stream.get('codec_name')
 if codec not in ('h264','hevc'):raise HeaderHold('unsupported header codec')
 proc=subprocess.run([str(ff),'-hide_banner','-nostdin','-v','info','-protocol_whitelist','file','-i',str(path),'-map','0:'+str(stream['index']),'-c:v','copy','-bsf:v','trace_headers','-frames:v','1','-f','null','-'],env=env,capture_output=True,timeout=45)
 if proc.returncode:raise HeaderHold('compressed header parse failed')
 vals={}
 for k,v in LINE.findall(proc.stderr.decode('utf-8','replace')):vals.setdefault(k,set()).add(int(v))
 def one(k,required=True):
  vs=vals.get(k,set())
  if len(vs)>1:raise HeaderHold('conflicting compressed headers: '+k)
  if not vs:
   if required:raise HeaderHold('missing compressed header: '+k)
   return None
  return next(iter(vs))
 if codec=='hevc':
  profile=one('general_profile_idc')
  if profile not in HEVC_PROFILE:raise HeaderHold('unqualified HEVC profile')
  chroma=one('chroma_format_idc');depth=one('bit_depth_luma_minus8')
  if depth!=one('bit_depth_chroma_minus8'):raise HeaderHold('mixed depth')
  out={'profile':HEVC_PROFILE[profile]}
  progressive=one('general_progressive_source_flag',False);interlaced=one('general_interlaced_source_flag',False)
  if progressive==1 and interlaced==0:out['field_order']='progressive'
 elif codec=='h264':
  profile=one('profile_idc')
  if profile not in H264_PROFILE:raise HeaderHold('unqualified H264 profile')
  out={'profile':stream.get('profile') or H264_PROFILE[profile]}
  if profile in (66,77,88):chroma=1;depth=0
  else:
   chroma=one('chroma_format_idc');depth=one('bit_depth_luma_minus8')
   if depth!=one('bit_depth_chroma_minus8'):raise HeaderHold('mixed depth')
  if one('frame_mbs_only_flag')==1:out['field_order']='progressive'
 if (chroma,depth) not in PIX:raise HeaderHold('unqualified chroma/depth')
 out['pix_fmt']=PIX[chroma,depth]
 if one('aspect_ratio_info_present_flag',False)==1:
  ratio=one('aspect_ratio_idc')
  if ratio==255:
   from fractions import Fraction
   q=Fraction(one('sar_width'),one('sar_height'));out['sample_aspect_ratio']=f'{q.numerator}:{q.denominator}'
  elif ratio in SAR:out['sample_aspect_ratio']=SAR[ratio]
  elif ratio!=0:raise HeaderHold('unqualified aspect ratio')
 for key,field,mapping in [('colour_primaries','color_primaries',PRIM),('transfer_characteristics','color_transfer',TRC),('matrix_coefficients','color_space',MATRIX)]:
  value=one(key,False)
  if value is not None and value!=2:
   if value not in mapping:raise HeaderHold('unknown declared color code')
   out[field]=mapping[value]
 rv=one('video_full_range_flag',False)
 if rv in (0,1):out['color_range']='pc' if rv else 'tv'
 for k,v in out.items():
  prior=stream.get(k)
  if prior not in (None,'unknown','unspecified','reserved','N/A') and prior!=v:raise HeaderHold('container/header conflict: '+k)
 return out

def prores422_metadata(ffprobe,env,path,stream):
 """Strict first-frame container and frame header proof for 422 ProRes only.
 No coefficients, entropy, motion or pixel decoding; other profiles stay HOLD.
 """
 import json,struct
 tags={'apco':'Proxy','apcs':'LT','apcn':'Standard','apch':'HQ'}
 tag=stream.get('codec_tag_string')
 if stream.get('codec_name')!='prores' or tag not in tags:raise HeaderHold('unqualified ProRes frame profile')
 a=subprocess.run([str(ffprobe),'-v','error','-protocol_whitelist','file','-select_streams',str(stream['index']),'-read_intervals','%+#1','-show_packets','-show_entries','packet=pos,size','-of','json',str(path)],env=env,capture_output=True,timeout=45)
 if a.returncode:raise HeaderHold('packet index failed')
 packets=json.loads(a.stdout).get('packets',[])
 if len(packets)!=1:raise HeaderHold('first frame not identified')
 pos,size=int(packets[0]['pos']),int(packets[0]['size'])
 if pos<0 or size<28:raise HeaderHold('invalid ProRes frame bounds')
 with open(path,'rb') as f:
  f.seek(pos);hdr=f.read(28)
 if len(hdr)!=28 or hdr[4:8]!=b'icpf' or int.from_bytes(hdr[:4],'big')!=size:raise HeaderHold('invalid ProRes frame header')
 h=hdr[8:];width,height=struct.unpack_from('>HH',h,8)
 if (width,height)!=(stream.get('width'),stream.get('height')) or h[12]>>6!=2 or (h[17]&15)!=0:raise HeaderHold('non-422 or alpha ProRes')
 if (h[12]>>2)&3:raise HeaderHold('interlaced ProRes')
 out={'profile':tags[tag],'pix_fmt':'yuv422p10le','field_order':'progressive','color_range':'tv'}
 for v,key,mapping in [(h[14],'color_primaries',PRIM),(h[15],'color_transfer',TRC),(h[16],'color_space',MATRIX)]:
  if v!=2:
   if v not in mapping:raise HeaderHold('unknown ProRes color code')
   out[key]=mapping[v]
 for k,v in out.items():
  if stream.get(k) not in (None,'unknown','unspecified','reserved','N/A',v):raise HeaderHold('ProRes box/header conflict '+k)
 return out
