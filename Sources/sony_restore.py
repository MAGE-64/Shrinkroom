from vault import require
import pathlib as pl,struct,hashlib as H,mmap
P=pl.Path
def boxes(d,i=0,e=None):
 if e is None:e=len(d)
 while i<e:
  require(i+8<=e,'Sony HOLD · invalid metadata or offsets');z,k=struct.unpack_from('>I4s',d,i);h=8
  if z==1:z=struct.unpack_from('>Q',d,i+8)[0];h=16
  if z==0:z=e-i
  require(z>=h and i+z<=e,'Sony HOLD · invalid metadata or offsets');yield k,i,i+h,i+z;i+=z
 require(i==e,'Sony HOLD · invalid metadata or offsets')

def atoms(d):
 o={};H0=lambda a,b:H.sha256(d[a:b]).hexdigest()
 for k,a,b,c in boxes(d):
  if k in (b'ftyp',b'uuid',b'meta'):o['top/'+k.decode()]=H0(a,c)
  if k==b'moov':
   n=0
   for k2,a2,b2,c2 in boxes(d,b,c):
    if k2!=b'trak':continue
    n+=1
    for k3,a3,b3,c3 in boxes(d,b2,c2):
     if k3 in (b'edts',b'tref',b'tkhd',b'udta',b'meta'):o[f'track{n}/'+k3.decode()]=H0(a3,c3)
     if k3==b'mdia':
      for k4,a4,b4,c4 in boxes(d,b3,c3):
       if k4 in (b'mdhd',b'hdlr'):o[f'track{n}/'+k4.decode()]=H0(a4,c4)
       if k4==b'minf':
        for k5,a5,b5,c5 in boxes(d,b4,c4):
         if k5==b'stbl':
          for k6,a6,b6,c6 in boxes(d,b5,c5):
           if k6 in (b'stsd',b'stts',b'ctts',b'stsz',b'stss'):o[f'track{n}/'+k6.decode()]=H0(a6,c6)
 return o

def restore_meta(src,cand,out):
 sf=src.open("rb");cf=cand.open("rb");s=mmap.mmap(sf.fileno(),0,access=mmap.ACCESS_READ);c=mmap.mmap(cf.fileno(),0,access=mmap.ACCESS_READ);sm=[x for x in boxes(s) if x[0]==b'meta'];cm=[x for x in boxes(c) if x[0]==b'meta'];require(len(sm)==len(cm)==1,'Sony HOLD · invalid metadata or offsets');_,a,b,e=sm[0];_,x,y,z=cm[0];sc={v[0]:v for v in boxes(s,b+4,e)};cc={v[0]:v for v in boxes(c,y+4,z)};require(b'idat' in sc and b'xml ' in sc and all(s[sc[k][1]:sc[k][3]]==c[cc[k][1]:cc[k][3]] for k in (b'idat',b'xml ')),'Sony HOLD · invalid metadata or offsets');_,_,i,end=sc[b'iloc'];require(s[i]==1,'Sony HOLD · invalid metadata or offsets');i+=4;ofs,lng,base,idx=s[i]>>4,s[i]&15,s[i+1]>>4,s[i+1]&15;i+=2;require((ofs,lng,base,idx)==(4,4,0,0),'Sony HOLD · invalid metadata or offsets');cnt=struct.unpack_from('>H',s,i)[0];i+=2;require(0<cnt<=20,'Sony HOLD · invalid metadata or offsets')
 for _ in range(cnt):
  _,method,ref,ext=struct.unpack_from('>HHHH',s,i);i+=8;require(method==1 and ref==0 and 0<ext<=20,'Sony HOLD · invalid metadata or offsets')
  for k in range(ext):off,ln=struct.unpack_from('>II',s,i);i+=8;require(off+ln<=sc[b'idat'][3]-sc[b'idat'][2],'Sony HOLD · invalid metadata or offsets')
 require(i==end and 8<=z-x<=64*1024**2,'Sony HOLD · invalid metadata or offsets');free=struct.pack('>I4s',z-x,b'free')+bytes(z-x-8)
 require(not out.exists(),'Sony HOLD · invalid metadata or offsets')
 def copy_range(f,d,a,b):
  for i in range(a,b,8*1024*1024):f.write(d[i:min(b,i+8*1024*1024)])
 def mdats(d):
  res=[]
  for k,i,h,e in boxes(d):
   if k!=b'mdat':continue
   hh=H.sha256()
   for j in range(i,e,8*1024*1024):hh.update(d[j:min(e,j+8*1024*1024)])
   res.append((i,e,hh.hexdigest()))
  return res
 with out.open('xb') as f:
  from sony_guard import rebuild,segments,guard
  movie=rebuild(s,c)
  _,ma,mb,me=segments(c,b'moov')[0]
  guard(8<=me-ma<2**32 and z<=ma and len(segments(c,b'mdat'))==1 and me<=segments(c,b'mdat')[0][1],'unsafe reference offsets')
  copy_range(f,c,0,x);f.write(free);copy_range(f,c,z,ma)
  f.write(struct.pack('>I4s',me-ma,b'free'));f.seek(me)
  copy_range(f,c,me,len(c));f.write(movie);copy_range(f,s,a,e);f.flush()
 with out.open('rb') as f:
  blob=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
  require(mdats(blob)==mdats(c),'Sony HOLD · invalid metadata or offsets');sx,tx=atoms(s),atoms(blob);require(sx['top/meta']==tx['top/meta'],'Sony HOLD · invalid metadata or offsets');blob.close()
 s.close();c.close();sf.close();cf.close();return sx,tx
