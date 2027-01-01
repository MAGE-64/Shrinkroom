"""Exact rational system pixel bridge retiming, matching FFmpeg fps filter nearest rounding.
No floating-point frame clock; user-confirmed retiming only on unprotected tracks.
"""
from fractions import Fraction as F
from bisect import bisect_right

def nearest(v):
    v=F(v)
    if v<0:return -nearest(-v)
    return (2*v.numerator+v.denominator)//(2*v.denominator)
def plan(ticks,target_fps=None,width=None,height=None):
    if not ticks or any(t['duration']<=0 or t['scale']<=0 for t in ticks):raise ValueError('invalid source timing')
    pts=[F(t['pts'],t['scale']) for t in ticks]
    if any(b<=a for a,b in zip(pts,pts[1:])):raise ValueError('nonmonotonic source PTS')
    if target_fps:
        rate=F(target_fps)
        if rate<=0 or max(rate.numerator,rate.denominator)>=2**31:raise ValueError('invalid target FPS')
        grid=[nearest(x*rate) for x in pts]
        end=nearest((pts[-1]+F(ticks[-1]['duration'],ticks[-1]['scale']))*rate)
        begin=grid[0]
        if end<=begin:raise ValueError('retiming no output frame')
        # Bounded expansion: no extreme rates beyond existing validated practical media limits.
        if end-begin>2_000_000 or end-begin>max(len(ticks)*16,10000):raise ValueError('retiming expansion exceeds bound')
        outs=[dict(pts=k*rate.denominator,duration=rate.denominator,scale=rate.numerator,sourceIndex=bisect_right(grid,k)-1) for k in range(begin,end)]
    else:
        outs=[dict(t,sourceIndex=i) for i,t in enumerate(ticks)]
    return dict(inputs=ticks,outputs=outs,width=width,height=height)
