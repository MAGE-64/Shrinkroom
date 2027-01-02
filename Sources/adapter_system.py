import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
# Derived from verified 20261231 adapter. Accept only a bound v0.2.0 invocation.
import os,sys,stat,subprocess,re,json,time
from pathlib import Path
BACKEND=os.path.join(os.path.dirname(os.path.realpath(__file__)),"FFmpeg","ffmpeg")
PROBE=os.path.join(os.path.dirname(os.path.realpath(__file__)),"FFmpeg","ffprobe")
HELPER=os.path.join(os.path.dirname(os.path.realpath(__file__)),"SystemVideoEncode")
if sys.argv[1:]==["-version"]:raise SystemExit(subprocess.call([BACKEND,"-version"]))
cfg=json.loads(os.environ["ARCHIVE_OSV"])
SRC=cfg["source"]
SOURCE_ID=tuple(cfg["sid"])
DIR_ID=tuple(cfg["did"])
ROOT=cfg["cwd"]
FINAL="result"+os.path.splitext(SRC)[1]
PREFIX=".result.osv2mkv-encoded-"
rate=str(int(cfg["kbps"]))+"k"
if not os.path.isabs(SRC) or os.path.realpath(SRC)!=SRC or int(cfg["kbps"])<=0:raise SystemExit(64)
before=["-hide_banner","-nostdin","-stats","-n","-copyts","-start_at_zero","-i",SRC,"-map","0:0","-map","0:1","-map_metadata","-1","-map_chapters","-1","-an","-sn","-dn"]
software=["-c:v","libx265","-crf","20","-preset","medium"]
# With native decoder disabled, FFprobe omits pix_fmt and fixed upstream emits no -pix_fmt.
# Accept only this exact invocation, and independently verify SPS before any encode.
hardware=["-c:v","hevc_videotoolbox","-profile:v","main10","-pix_fmt","p010le","-allow_sw","0","-b:v:0",rate,"-b:v:1",rate]
after=["-bf","0","-fps_mode","passthrough","-video_track_timescale",str(int(cfg["scale"])),"-tag:v","hvc1","-movflags","+faststart","-f","mp4"]
env={"PATH":"/usr/bin:/bin:/usr/sbin:/sbin","LANG":"C","LC_ALL":"C"}
def fail(s):
 print("VT_ADAPTER_REJECT:",s,file=sys.stderr,flush=True);raise SystemExit(64)
def ident(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def absent(name,fd):
 try:os.stat(name,dir_fd=fd,follow_symlinks=False)
 except FileNotFoundError:return True
 return False
args=sys.argv[1:]
if args==["-version"]:raise SystemExit(subprocess.call([BACKEND]+args,env=env))
if len(args)!=len(before+software+after)+1 or args[:-1]!=before+software+after:fail("exact invocation required")
dest=args[-1]
if not re.fullmatch(re.escape(PREFIX)+str(os.getppid())+r"-[0-9]{16,20}\.mp4",dest):fail("unexpected temp filename or parent")
if os.getcwd()!=ROOT:fail("wrong working directory")
dfd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
if (os.fstat(dfd).st_dev,os.fstat(dfd).st_ino)!=DIR_ID:fail("directory identity")
fd=os.open(SRC,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=dfd)
if not stat.S_ISREG(os.fstat(fd).st_mode) or ident(os.fstat(fd))!=SOURCE_ID:fail("source identity")
if not absent(dest,dfd) or not absent(FINAL,dfd):fail("output exists")
# Unique private scratch child; only exact adapter-owned output can be linked.
stage=".vt-private-"+str(os.getpid())+"-"+str(time.time_ns())
os.mkdir(stage,0o700,dir_fd=dfd)
sd=os.open(stage,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=dfd)
stpath=os.path.join(ROOT,stage,"video.mp4")
def call(cmd):
 os.lseek(fd,0,os.SEEK_SET)
 rc=subprocess.call(cmd,pass_fds=(fd,),env=env)
 if rc:fail("system decode/VT/mux failed; retained private scratch")
def packet_table(path,lane):
 os.lseek(fd,0,os.SEEK_SET)
 cmd=[PROBE,"-v","error","-select_streams","v:"+str(lane),"-show_packets","-show_streams","-show_data_hash","SHA256","-show_entries","packet=pts,dts,duration,size,data_hash:stream=time_base","-of","json",path]
 p=subprocess.run(cmd,pass_fds=(fd,),env=env,capture_output=True)
 if p.returncode:fail("packet table failed")
 x=json.loads(p.stdout)
 if len(x["streams"])!=1 or x["streams"][0]["time_base"]!="1/"+str(cfg["scale"]):fail("timebase mismatch")
 return x["packets"]
srcfd="/dev/fd/"+str(fd)
stroot=Path(ROOT)/stage
video_input=str(stroot/"compressed-video.mov")
print("VT_ADAPTER_EXACT_SYSTEM_DECODE_HARDWARE_NO_FALLBACK",flush=True)
try:
 call([BACKEND,"-v","error","-nostdin","-n","-copyts","-i",srcfd,"-map","0:v:0","-map","0:v:1","-c","copy","-tag:v:0","hvc1","-tag:v:1","hvc1","-video_track_timescale",str(cfg["scale"]),"-map_metadata","-1","-map_chapters","-1",video_input])
 original=[]
 for i in (0,1):
  h=subprocess.run([BACKEND,"-hide_banner","-v","info","-i",video_input,"-map","0:v:"+str(i),"-c","copy","-bsf:v","trace_headers","-frames:v","1","-f","null","-"],env=env,capture_output=True)
  text=h.stderr.decode(errors="replace")
  def values(key):return set(re.findall(r"\]\s+\d+\s+"+re.escape(key)+r"\s+[01]+\s+=\s+(\d+)\s*$",text,re.M))
  if h.returncode or values("chroma_format_idc")!={"1"} or values("bit_depth_luma_minus8")!={"2"} or values("bit_depth_chroma_minus8")!={"2"} or values("general_profile_idc")!={"2"}:fail("source Main10 4:2:0 SPS not proven")
  orig=packet_table(srcfd,i)
  if not orig or orig!=packet_table(video_input,i):fail("compressed staging packet mismatch")
  original.append(orig)
  ticks=[dict(pts=int(x["pts"]),duration=int(x["duration"]),scale=int(cfg["scale"])) for x in sorted(orig,key=lambda x:int(x["pts"]))]
  tp=stroot/("ticks-"+str(i)+".json")
  with tp.open("x") as f:json.dump(ticks,f)
  call([HELPER,video_input,str(i),"p010","hevc",str(int(cfg["kbps"])*1000),str(stroot/("lens-"+str(i)+".mov")),str(tp)])
  print("system_lens_complete="+str(i),flush=True)
 call([BACKEND,"-v","error","-nostdin","-n","-copyts","-i",str(stroot/"lens-0.mov"),"-i",str(stroot/"lens-1.mov"),"-map","0:v:0","-map","1:v:0","-c","copy","-tag:v:0","hvc1","-tag:v:1","hvc1","-video_track_timescale",str(cfg["scale"]),"-movflags","+faststart","-f","mp4",stpath])
 for i in (0,1):
  axis=lambda x:[(q["pts"],q["dts"],q["duration"]) for q in x]
  if axis(original[i])!=axis(packet_table(stpath,i)):fail("encoded lens PTS/DTS/duration mismatch")
 if ident(os.fstat(fd))!=SOURCE_ID or ident(os.stat(SRC,dir_fd=dfd,follow_symlinks=False))!=SOURCE_ID:fail("source changed")
 if (os.stat(ROOT).st_dev,os.stat(ROOT).st_ino)!=DIR_ID:fail("directory changed")
 s=os.stat("video.mp4",dir_fd=sd,follow_symlinks=False)
 if not stat.S_ISREG(s.st_mode) or s.st_size<=0 or s.st_nlink!=1:fail("invalid stage output")
 ofd=os.open("video.mp4",os.O_RDONLY|os.O_NOFOLLOW,dir_fd=sd);os.fsync(ofd);os.close(ofd)
 if not absent(FINAL,dfd):fail("final appeared")
 os.link("video.mp4",dest,src_dir_fd=sd,dst_dir_fd=dfd,follow_symlinks=False)
 os.close(sd) # Development: retain all scratch evidence until separately accepted.
 print("VT_ADAPTER_ATOMIC_TEMP_PUBLISHED",s.st_size,flush=True)
finally:
 os.close(fd);os.close(dfd)
