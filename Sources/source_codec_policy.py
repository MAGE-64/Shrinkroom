"""Narrow ordinary-input codec rule; all other policies retain prior behavior."""
from vault import require
REQUIRED_PIXEL = 'yuv422p10le'
REASON = 'AVC_422_10_REQUIRES_HEVC'
MESSAGE = 'H.264 10-bit 4:2:2 → HEVC 10-bit 4:2:2 · 保留位深与色度 / Preserve bit depth and chroma'
CONFLICT = 'HOLD · 强制 H.264 与保留 10-bit 4:2:2 冲突，请选保持或 HEVC / Forced H.264 conflicts with 10-bit 4:2:2; select Preserve or HEVC'
PIXEL_CONFLICT = 'HOLD · 输出必须保持 10-bit 4:2:2，不允许降低位深或色度 / Output must remain 10-bit 4:2:2'
def requires_hevc(codec, pixel):
    return codec == 'h264' and pixel == REQUIRED_PIXEL

def effective_preset(codec, pixel, policy, preset, ordinary=True):
    require(policy in ('preserve','h264','hevc'),'Invalid queue codec policy')
    c=dict(preset)
    if not ordinary or codec not in ('h264','hevc'):
        return c,None
    if not requires_hevc(codec,pixel):
        target=codec if policy=='preserve' else policy
        require(c.get('codec')==target,'编码器不符合队列编码策略 / Codec must match queue codec policy')
        return c,None
    require(policy!='h264', CONFLICT)
    require(c.get('pixel') in (None,'',REQUIRED_PIXEL), PIXEL_CONFLICT)
    require(c.get('codec') in ('h264','hevc'),'HOLD · Unsupported codec override / 不支持的编码覆盖')
    saved=c['codec']
    if saved=='h264':
        c.update(codec='hevc',mode='ABR',proresProfile=None,speed=False)
    c['pixel']=REQUIRED_PIXEL
    return c,dict(sourceCodec=codec,sourcePixel=pixel,requestedPolicy=policy,storedPresetCodec=saved,effectiveCodec='hevc',effectivePixel=REQUIRED_PIXEL,codecOverride=policy=='preserve',reason=REASON,message=MESSAGE)

def cli_target(codec,pixel,policy,ordinary=True):
    if ordinary and requires_hevc(codec,pixel):
        require(policy!='h264',CONFLICT)
        return 'hevc',REQUIRED_PIXEL
    return (codec if policy=='preserve' and codec in ('h264','hevc') else (policy if policy!='preserve' else 'hevc')),''
