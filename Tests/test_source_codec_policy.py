import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Sources'))
from source_codec_policy import effective_preset,cli_target
class CodecPolicyTests(unittest.TestCase):
    def test_exception(self):
        for policy in ('preserve','hevc'):
            for codec in ('h264','hevc'):
                for pixel in ('','yuv422p10le'):
                    before=dict(codec=codec,pixel=pixel,mode='ABR',rate=50,speed=False)
                    result,receipt=effective_preset('h264','yuv422p10le',policy,before)
                    self.assertEqual((result['codec'],result['pixel']),('hevc','yuv422p10le'))
                    self.assertEqual(receipt['codecOverride'],policy=='preserve')
                    self.assertEqual(before['codec'],codec)
                    self.assertEqual(before['pixel'],pixel)
                    self.assertEqual(cli_target('h264','yuv422p10le',policy),('hevc','yuv422p10le'))
    def test_reject(self):
        with self.assertRaises(ValueError):effective_preset('h264','yuv422p10le','h264',dict(codec='h264',pixel=''))
        with self.assertRaises(ValueError):cli_target('h264','yuv422p10le','h264')
        for pixel in ('yuv420p','yuv420p10le','yuv444p10le','yuv422p'):
            with self.assertRaises(ValueError):effective_preset('h264','yuv422p10le','preserve',dict(codec='hevc',pixel=pixel))
    def test_unchanged(self):
        for codec,pixel in [('h264','yuv420p'),('h264','yuv420p10le'),('h264','yuv422p'),('h264',''),('hevc','yuv422p10le'),('prores','yuv422p10le')]:
            for policy in ('preserve','h264','hevc'):
                target=codec if policy=='preserve' else policy
                p=dict(codec=target,pixel='')
                self.assertEqual(effective_preset(codec,pixel,policy,p),(p,None))
        p=dict(codec='hevc',pixel='')
        self.assertEqual(effective_preset('h264','yuv422p10le','preserve',p,ordinary=False),(p,None))
        with self.assertRaises(ValueError):effective_preset('h264','yuv420p','preserve',dict(codec='hevc',pixel=''))
if __name__=='__main__':unittest.main()
