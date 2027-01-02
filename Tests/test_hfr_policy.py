"""Synthetic exact-tuple source admission and bitrate preset checks."""
import sys,pathlib,unittest,copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Sources'))
import sony_guard
def fixture(rate,tb):
 v=dict(codec_type='video',id='0x1',codec_name='hevc',codec_tag_string='hvc1',pix_fmt='yuv422p10le',field_order='progressive',document='fixture',profile='Rext',color_range='pc',width=3840,height=2160,avg_frame_rate=rate,r_frame_rate=rate,time_base=tb,sample_aspect_ratio='1:1',nb_frames='240',duration_ts=240000,start_pts=0)
 a=dict(codec_type='audio',id='0x2',codec_name='pcm_s16be',codec_tag_string='twos',sample_rate='48000',channels=2,time_base='1/48000',start_pts=0)
 r=dict(codec_type='data',id='0x3',codec_tag_string='rtmd',nb_frames=v['nb_frames'],duration_ts=v['duration_ts'],time_base=tb,start_pts=0,tags={'timecode':'00:00:00:084'})
 return {'streams':[v,a,r]}
class HFR(unittest.TestCase):
 def test_exact_profiles(self):
  for rate,tb in [('50/1','1/50000'),('60000/1001','1/60000'),('100/1','1/100000'),('120000/1001','1/120000')]:
   sony_guard.qualify(fixture(rate,tb))
  for rate,tb in [('120/1','1/120000'),('100/1','1/120000'),('11988/100','1/120000'),('240/1','1/240000')]:
   with self.assertRaises(ValueError):sony_guard.qualify(fixture(rate,tb))
 def test_safety_gates(self):
  for k,v in [('pix_fmt','yuv420p10le'),('color_range','tv'),('width',1920),('profile','Main 10'),('r_frame_rate','120/1')]:
   d=fixture('120000/1001','1/120000');d['streams'][0][k]=v
   with self.assertRaises(ValueError):sony_guard.qualify(d)
if __name__=='__main__':unittest.main()
