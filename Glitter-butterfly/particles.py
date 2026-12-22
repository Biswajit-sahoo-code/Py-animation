# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Deterministic additive particles: every frame is a pure function of time."""
# All particle positions are calculated from the time, so no state is carried between frames.
import numpy as np, cv2

W, H = 1280, 720

# Colours are written as RGB and stored as BGR floats for OpenCV.
def rgb(r,g,b): return np.array((b,g,r),np.float32)/255.0

# Deep blue, cyan, light blue, white, peach and violet.
PALETTE = np.stack([rgb(20,90,255), rgb(30,190,255), rgb(120,200,255), rgb(235,240,255), rgb(255,160,115), rgb(120,100,235)])

# Draw many dots at once. Dots are grouped by size, accumulated, then given a round shape.
def splat(img, pos, col, radius):
    """Additive soft dots. pos (N,2), col (N,3), radius (N,) in pixels."""
    if len(pos)==0: return
    radius = np.broadcast_to(radius, len(pos))
    buckets = (0.6, 1.1, 1.7, 2.5, 3.5, 5.0, 7.0)
    which = np.searchsorted(np.array(buckets[:-1])*1.2, radius)
    pad = 16
    for b, r in enumerate(buckets):
        m = which==b
        m &= (pos[:,0]>-pad+1)&(pos[:,0]<W+pad-10)&(pos[:,1]>-pad+1)&(pos[:,1]<H+pad-10)
        if not m.any(): continue
        k = int(np.ceil(r*1.6))
        yy,xx = np.mgrid[-k:k+1,-k:k+1]
        ker = np.clip((r+0.6-np.hypot(xx,yy)),0,1).astype(np.float32)
        p = pos[m]; c = col[m]
        base = np.floor(p).astype(int); frac = p-base
        bw, bh = W+2*pad, H+2*pad
        flat = np.zeros((bw*bh,3), np.float32)
        # Spread each dot over four pixels so that slow movement stays smooth.
        for dx,dy in ((0,0),(1,0),(0,1),(1,1)):
            wgt = (frac[:,0] if dx else 1-frac[:,0])*(frac[:,1] if dy else 1-frac[:,1])
            ix = np.clip(base[:,0]+dx+pad,0,bw-1); iy = np.clip(base[:,1]+dy+pad,0,bh-1)
            idx = iy*bw+ix
            for ch in range(3):
                flat[:,ch] += np.bincount(idx, c[:,ch]*wgt, bw*bh).astype(np.float32)
        buf = flat.reshape(bh,bw,3)
        if r > 0.6: buf = cv2.filter2D(buf,-1,ker)
        img += buf[pad:-pad,pad:-pad]

# Cache of bokeh sprites so each size is built only once.
_DISCS = {}
def disc(r, soft):
    """Bokeh sprite: translucent centre, brighter rim."""
    key = (r, soft)
    if key not in _DISCS:
        k = int(r*1.25)+2
        yy,xx = np.mgrid[-k:k+1,-k:k+1].astype(np.float32); d = np.hypot(xx,yy)/r
        body = np.clip((1.0-d)*r/(1.5+soft*r*0.25)+0.5,0,1)
        rim = np.exp(-((d-0.88)/0.09)**2)
        _DISCS[key] = (body*(0.62+0.18*d) + 0.4*rim*body).astype(np.float32)
    return _DISCS[key]

# Blend one out-of-focus disc; cover sets how much it hides what is behind.
def bokeh(img, x, y, r, color, alpha, soft=0.2, cover=0.45):
    r = int(round(r/2)*2) if r>12 else int(max(2,round(r)))
    s = disc(r, soft); k = s.shape[0]//2
    x, y = int(x), int(y)
    x0,y0,x1,y1 = max(x-k,0), max(y-k,0), min(x+k+1,W), min(y+k+1,H)
    if x1<=x0 or y1<=y0: return
    a = s[y0-y+k:y1-y+k, x0-x+k:x1-x+k][...,None]*alpha
    roi = img[y0:y1,x0:x1]
    roi *= 1 - a*cover
    roi += a*color

class Trail:
    """Ribbons and dust streaming backwards along the flight curve."""
    # Random properties of each spark: phase, speed, lane, brightness, size and colour.
    def __init__(self, n=30000, seed=5):
        g = np.random.default_rng(seed)
        self.phase = g.random(n); self.speed = g.uniform(.18,.55,n)
        self.lane = g.choice(6, n, p=(.24,.11,.11,.09,.09,.36))
        self.off = g.normal(0,1,n); self.seed = g.uniform(0,6.28,n)
        self.bright = g.random(n)**2.2
        self.size = g.choice((0.6,1.1,1.7,2.5), n, p=(.6,.27,.1,.03))
        self.col = PALETTE[g.choice(6, n, p=(.38,.20,.14,.09,.11,.08))]

    # ctrl: path points from the body backwards. wild: amount of turbulence.
    def draw(self, img, ctrl, scale, t, wild, fade=1.0):
        from wings import _spline
        path = _spline(ctrl, 64)
        # Position and sideways direction at distance s along the path (0 = body).
        def at(s):
            x = s*63; i = np.minimum(x.astype(int),62); f = (x-i)[:,None]
            p = path[i]*(1-f)+path[i+1]*f; d = path[i+1]-path[i]
            d /= np.linalg.norm(d,axis=1,keepdims=True)+1e-6
            return p, np.stack([-d[:,1],d[:,0]],1)
        # Each spark loops from the body to the end of the trail.
        s = (self.phase + t*self.speed) % 1.0
        p, nrm = at(s)
        lanes = np.array((0.0, 58.0, -52.0, 105.0, -100.0, 0.0))
        spread = np.array((10.0, 17.0, 16.0, 24.0, 24.0, 85.0))
        grow = 0.25 + 1.1*s
        wave = np.sin(s*17 - t*6 + self.lane*1.9) + 0.55*np.sin(s*41 - t*11 + self.lane)
        off = (lanes[self.lane]*np.clip(s*1.8,0,1) + self.off*spread[self.lane]*grow + wave*(4+wild*16)*s)*scale
        pos = p + nrm*off[:,None]
        pos += np.stack([np.sin(self.seed+t*3+s*9), np.cos(self.seed*1.7+t*2.3+s*7)],1)*(9*scale*s)[:,None]
        twinkle = 0.75 + 0.25*np.sin(self.seed*5 + t*6)
        amp = self.bright*twinkle*np.clip(s*7,0.15,1)*(1-s)**0.5*fade
        # The dust cloud.
        splat(img, pos, self.col*(amp*1.55)[:,None], self.size*np.clip(scale,0.6,1.3))
        # curling smoke filaments wound around the flight path
        # Spiralling filaments.
        cs = np.linspace(0,1,120); c, cn = at(cs)
        curls = np.zeros((H,W,3), np.float32)
        for k in range(7):
            turn = cs*(9+k*1.7) - t*(3.2+k*0.3) + k*2.1
            off = (np.sin(turn)*(16+95*cs) + (k-3)*17*cs)*scale
            line = c + cn*off[:,None]
            tint = (rgb(40,120,255), rgb(150,120,240), rgb(70,185,255), rgb(200,140,190))[k%4]
            for i in range(119):
                a = float(np.clip(cs[i]*5,0,1)*(1-cs[i])**0.8*fade*(0.55+0.45*np.sin(turn[i]*0.7+k)))
                cv2.line(curls, tuple(np.int32(line[i]*4)), tuple(np.int32(line[i+1]*4)),
                         tuple(float(v*a) for v in tint), max(1,int((2+7*cs[i])*scale)), cv2.LINE_8, 2)
        curls = cv2.GaussianBlur(curls,(0,0),2.4)
        # continuous glowing streams
        # Bright core stream and the thinner side streams.
        layer = np.zeros((H,W,3), np.float32)
        ss = np.linspace(0,1,90)
        q, qn = at(ss)
        for lane,(off_l, width, strength) in enumerate(((0,13,0.85),(58,11,.6),(-52,11,.55),(105,7,.36),(-100,6,.3))):
            w = 0.5*np.sin(ss*63 - t*14 + lane*3) + np.sin(ss*17 - t*6 + lane*1.9) + 0.55*np.sin(ss*41 - t*11 + lane)
            line = q + qn*(((off_l*np.clip(ss*1.8,0,1)) + w*(3+wild*14)*ss)*scale)[:,None]
            tint = rgb(190,170,255) if lane==0 else rgb(35,105,255)
            for i in range(89):
                k = (1-ss[i])**0.65*np.clip(0.55+ss[i]*3,0,1)*strength*fade
                cv2.line(layer, tuple(np.int32(line[i]*4)), tuple(np.int32(line[i+1]*4)),
                         tuple(float(c*k) for c in tint), max(1,int(width*scale*(1-0.6*ss[i]))), cv2.LINE_8, 2)
        # Noise fields are built on first use.
        if not hasattr(self,'field'):
            g = np.random.default_rng(3)
            def tile(n, s):
                a = g.random((n,n)).astype(np.float32)
                a = np.tile(a,(3,3))
                return cv2.resize(a,(3*s,3*s),interpolation=cv2.INTER_CUBIC)[s:2*s,s:2*s]
            self.field = (tile(16,1024), tile(16,1024), tile(256,1024))
            yy,xx = np.mgrid[0:H,0:W].astype(np.float32); self.xy = (xx,yy)
        # Scrolling noise bends the streams into moving smoke.
        nx, ny, grain = self.field; xx,yy = self.xy
        def scroll(a, dx, dy):
            return np.roll(a, (int(dy)%1024, int(dx)%1024), (0,1))[:H, :1024]
        def wide(a): return cv2.copyMakeBorder(a,0,0,0,W-1024,cv2.BORDER_WRAP)
        amp = (26+30*wild)*scale
        mx = xx + (wide(scroll(nx, t*90, t*25))-.5)*amp
        my = yy + (wide(scroll(ny, t*70,-t*40))-.5)*amp
        smoke = cv2.remap(layer+curls*0.7, mx, my, cv2.INTER_LINEAR)
        tex = wide(scroll(grain, t*140, t*30))[...,None]*1.3+0.35
        img += cv2.GaussianBlur(smoke,(0,0),1.1)*0.75*tex + cv2.GaussianBlur(layer,(0,0),1.5)*0.3
        img += cv2.resize(cv2.GaussianBlur(cv2.resize(smoke,(W//4,H//4)),(0,0),3),(W,H))*0.9

class Ambient:
    """Floating dust and drifting bokeh around the front-facing butterfly."""
    # Dust motes plus 75 drifting bokeh discs.
    def __init__(self, seed=11):
        g = np.random.default_rng(seed)
        n = 8000
        self.p = g.random((n,2))*(W,H); self.v = g.normal(0,1,(n,2))*(11,7)+(0,-9)
        self.b = g.random(n)**3; self.seed = g.uniform(0,6.28,n)
        self.size = g.choice((0.6,1.1,1.7,2.5), n, p=(.7,.2,.08,.02))
        self.col = PALETTE[g.choice(6,n,p=(.3,.28,.18,.16,.06,.02))]
        m = 75
        self.bp = g.random((m,2))*(W,H); self.bv = g.normal(0,1,(m,2))*(25,18)+(0,-14)
        self.br = 3+g.random(m)**3*20; self.br[:2] = (48,30)
        self.bc = PALETTE[g.choice(6,m,p=(.3,.24,.08,.1,.24,.04))]; self.bs = g.uniform(0,6.28,m)

    # amount controls the dust, discs controls the bokeh.
    def draw(self, img, t, amount, discs):
        pos = (self.p + self.v*t + np.stack([np.sin(self.seed+t),np.cos(self.seed+t*1.3)],1)*7) % (W,H)
        amp = self.b*(0.6+0.4*np.sin(self.seed*3+t*7))*amount
        splat(img, pos, self.col*(amp*2.4)[:,None], self.size)
        if discs <= 0: return
        for i in range(len(self.br)):
            x,y = (self.bp[i] + self.bv[i]*t) % (W+100, H+100) - 50
            a = discs*(0.5+0.4*np.sin(self.bs[i]+t*2.2))
            bokeh(img, x, y, self.br[i], self.bc[i], max(a,0), 0.15, 0.3)

class Burst:
    """3-D particle cloud rushing toward the camera (perspective projected)."""
    # Particles get 3-D positions; the first "core" ones form the glowing central column.
    def __init__(self, seed=23):
        g = np.random.default_rng(seed)
        n = 26000; core = 2200
        xyz = np.stack([g.normal(-90,520,n), g.normal(40,300,n), g.uniform(.55,4.2,n)],1)
        xyz[:core,0] = g.normal(0,55,core); xyz[:core,1] = g.uniform(-260,420,core)
        xyz[:core,2] = g.uniform(1.3,2.4,core)
        self.xyz = xyz
        ci = g.choice(6,n,p=(.40,.33,.06,.02,.15,.04)); ci[:core] = g.choice((4,4,3,2),core)
        self.col = PALETTE[ci]; self.b = g.uniform(.3,1,n); self.sz = g.uniform(1.6,4.6,n)
        m = 190
        self.bx = np.stack([g.normal(0,560,m), g.normal(40,330,m), g.uniform(.7,3.6,m)],1)
        self.bc = PALETTE[g.choice(6,m,p=(.22,.22,.04,.01,.46,.05))]
        self.br = g.uniform(10,44,m); self.ba = g.uniform(.45,.9,m)

    def draw(self, img, age, fade):
        """age: frames since the burst appeared (0..28)."""
        # The camera accelerates forward through the cloud.
        travel = 0.011*age + 0.00048*age*age
        z = self.xyz[:,2]-travel
        m = z>0.22
        # Perspective: nearer particles spread out and grow.
        persp = 1.35/z[m]
        pos = self.xyz[m,:2]*persp[:,None] + (640,380)
        twinkle = self.b[m]*(0.8+0.2*np.sin(age*0.9+self.sz[m]*9))
        splat(img, pos, self.col[m]*(twinkle*fade*0.75)[:,None], np.minimum(self.sz[m]*persp*0.8, 7.0))
        # large soft foreground discs and haze at the peak of the explosion
        # Extra haze and soft discs at the height of the explosion.
        peak = float(np.exp(-((age-17)/6.5)**2))*fade
        if peak > 0.03:
            g = np.random.default_rng(91)
            for i in range(70):
                p = g.normal(0,1,2)*(330,210); r = g.uniform(18,105)
                x,y = p*(0.7+age*0.022) + (640,340)
                bokeh(img, x, y, r, PALETTE[g.choice((1,4,4,4,5,0))], peak*g.uniform(.2,.5), 0.1, 0.6)
            img += rgb(185,120,135)*(peak*0.2)
        # Large discs are drawn far to near.
        bz = self.bx[:,2]-travel*1.25
        for i in np.argsort(-bz):
            if bz[i] < 0.2: continue
            p = 1.35/bz[i]
            x,y = self.bx[i,:2]*p + (640,380)
            r = min(self.br[i]*p, 190)
            a = self.ba[i]*fade*np.clip((bz[i]-0.2)*2.5,0,1)
            bokeh(img, x, y, r, self.bc[i], a*(0.8 if r<60 else 0.45), 0.1, 0.8)
