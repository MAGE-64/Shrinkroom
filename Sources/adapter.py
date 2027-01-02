import sys
sys.dont_write_bytecode = True  # runtime bundle stays immutable
# Derived from verified 20261231 adapter. Accept only a bound v0.2.0 invocation.
import os,sys,stat,subprocess,re,json,time
BACKEND=os.path.join(os.path.dirname(os.path.realpath(__file__)),"FFmpeg","ffmpeg")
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
software=["-c:v","libx265","-crf","20","-preset","medium","-pix_fmt","yuv420p10le"]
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
v=before.copy();v[7]="/dev/fd/"+str(fd)
cmd=[BACKEND]+v+hardware+after+["-progress","pipe:1",stpath]
print("VT_ADAPTER_EXACT_HARDWARE_NO_FALLBACK",flush=True)
print("ACTIVE_VIDEO",*hardware,*after,flush=True)
try:
 rc=subprocess.call(cmd,pass_fds=(fd,),env=env)
 if rc:fail("hardware encoder failed; retained private scratch")
 if ident(os.fstat(fd))!=SOURCE_ID or ident(os.stat(SRC,dir_fd=dfd,follow_symlinks=False))!=SOURCE_ID:fail("source changed")
 if (os.stat(ROOT).st_dev,os.stat(ROOT).st_ino)!=DIR_ID:fail("directory changed")
 s=os.stat("video.mp4",dir_fd=sd,follow_symlinks=False)
 if not stat.S_ISREG(s.st_mode) or s.st_size<=0 or s.st_nlink!=1:fail("invalid stage output")
 ofd=os.open("video.mp4",os.O_RDONLY|os.O_NOFOLLOW,dir_fd=sd);os.fsync(ofd);os.close(ofd)
 if not absent(FINAL,dfd):fail("final appeared")
 os.link("video.mp4",dest,src_dir_fd=sd,dst_dir_fd=dfd,follow_symlinks=False)
 os.unlink("video.mp4",dir_fd=sd);os.close(sd);os.rmdir(stage,dir_fd=dfd)
 print("VT_ADAPTER_ATOMIC_TEMP_PUBLISHED",s.st_size,flush=True)
finally:
 os.close(fd);os.close(dfd)
