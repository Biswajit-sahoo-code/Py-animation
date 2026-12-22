# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Scene composition and the reference timeline (30 fps, 438 frames)."""
# Puts every layer together for a given frame number.
import numpy as np, cv2
import keyframes as kf
from butterfly3d import Flight
from wings import make_texture, wing_grid, draw_wing, map_points
from particles import W, H, rgb, splat, bokeh, Trail, Ambient, Burst, PALETTE

# Timeline length of the original reference.
FPS, TOTAL = 30, 438

# Holds everything that is built once and reused for every frame.
class Renderer:
    def __init__(self):
        # One thread per process; main.py already runs several processes.
        cv2.setNumThreads(1)
        self.tex_up = make_texture(3,'upper'); self.tex_low = make_texture(8,'lower'); self.fly = Flight()
        self.front_up = make_texture(3,'upper',True); self.front_low = make_texture(8,'lower',True)
        self.trail = Trail(); self.ambient = Ambient(); self.burst = Burst()
        # Fixed random points on the wings, reused for glitter and the particle butterfly.
        g = np.random.default_rng(77)
        n = 40000
        self.u = g.random(n); self.v = np.sqrt(g.random(n))*0.995
        self.wing_id = g.choice(4, n, p=(.3,.3,.2,.2))
        self.jit = g.normal(0,1,(n,2)); self.seed = g.uniform(0,6.28,n)
        self.lum = g.random(n)
        # Masks for the darkened corners and the central background glow.
        yy,xx = np.mgrid[0:H,0:W].astype(np.float32)
        d = np.hypot((xx-640)/760, (yy-360)/460)
        self.vignette = np.clip(1.12-0.45*d*d,0,1)[...,None]
        self.radial = np.exp(-(d*1.9)**2)[...,None].astype(np.float32)

    @staticmethod
    # Texture plus its pulsing glint layer.
    def lit(tex, t, phase=0.0):
        base, sheen = tex
        return cv2.addWeighted(base, 1.0, sheen, float(.5+.5*np.sin(t*4.2+phase)), 0.0)

    # ---------- butterfly parts ----------
    # Twinkling dots that move with the wing.
    def glitter(self, img, grid, mask_slice, t, amount, size):
        u, v = self.u[mask_slice], self.v[mask_slice]
        pos = map_points(grid, u, v) + self.jit[mask_slice]*1.5
        tw = np.clip(np.sin(self.seed[mask_slice]*7 + t*3.5),0,1)**4
        edge = (v>0.9) | (u<0.05)
        amp = (tw*0.8 + edge*self.lum[mask_slice]*0.45)*amount
        col = np.where(edge[:,None], rgb(235,225,255), rgb(130,215,255))
        splat(img, pos, (col*amp[:,None]).astype(np.float32), size)

    # Curved antenna with a soft tip and glittering beads.
    def antenna(self, img, head, tip, bow, width, alpha):
        mid = (head+tip)/2; d = tip-head
        mid = mid + np.array((-d[1],d[0]))*bow
        s = np.linspace(0,1,28)[:,None]
        pts = (1-s)**2*head + 2*(1-s)*s*mid + s**2*tip
        layer = np.zeros((H,W,3),np.float32)
        cv2.polylines(layer,[np.int32(pts*4)],False,tuple(float(c*alpha) for c in rgb(120,160,255)),max(1,int(width)),cv2.LINE_AA,2)
        cv2.circle(layer,tuple(np.int32(tip*4)),int(width*5),tuple(float(c*alpha) for c in rgb(230,235,255)),-1,cv2.LINE_AA,2)
        img += layer
        k = np.linspace(0,1,110)[:,None]                # beaded, glittering shaft
        beads = (1-k)**2*head + 2*(1-k)*k*mid + k**2*tip + self.jit[200:310]*(0.5+width*0.4)
        splat(img, beads, (rgb(200,215,255)*(self.lum[200:310,None]*0.8*alpha)).astype(np.float32), 0.6+0.2*width)

    # Head, thorax and segmented abdomen made of ellipses, then sparkle.
    def body(self, img, head, tail, width, alpha, t):
        axis = tail-head; L = np.linalg.norm(axis)+1e-6; a = axis/L; n = np.array((-a[1],a[0]))
        ang = np.degrees(np.arctan2(a[1],a[0]))
        segs = [(0.04,.08,.75,rgb(120,180,225)),(.24,.17,1.05,rgb(170,120,110)),(.45,.13,.8,rgb(215,125,65))]
        segs += [(.56+.075*i,.055,.74-.085*i,rgb(95,90,140)) for i in range(6)]
        for s,half,wd,col in segs:
            c = head+axis*s
            cv2.ellipse(img,tuple(np.int32(c*4)),(int(half*L*4),int(width*wd*4)),ang,0,360,
                        tuple(float(x*alpha) for x in col),-1,cv2.LINE_AA,2)
        s = self.u[:520]; side = self.jit[:520,0]*0.55*width*(1-0.6*s)
        pos = head + axis*s[:,None] + n*side[:,None]
        warm = np.where((self.lum[:520]>0.45)[:,None], rgb(255,185,110), rgb(215,225,255))
        amp = (0.2+0.45*np.sin(self.seed[:520]+t*5)**2)*alpha
        splat(img, pos, (warm*amp[:,None]).astype(np.float32), 1.1)

    # ---------- flight shots ----------
    # Draw order: trail, glow, wings, glitter, sparks, body, antennae.
    def flight(self, img, f, t):
        A = self.fly.anchors(f)
        trail = kf.flight_pose(f)['trail'].copy()
        trail += A['root'] - trail[0]                       # trail leaves from the body
        span = A['scale']*1.5
        scale = float(np.clip(span/430, 0.3, 1.1))
        wild = 1.0 if 61<=f<=141 else 0.35
        self.trail.draw(img, trail, max(scale,0.55), t, wild, 1.45 if 76<=f<=141 else 1.0)
        wings = self.fly.wings(f, t)
        # Soft blue glow behind the wings.
        halo = np.zeros((H,W,3),np.float32)
        for _,mesh,_,_ in wings:
            cv2.fillPoly(halo,[np.int32(np.vstack([A['root'],mesh[-1]]))],tuple(float(c) for c in rgb(35,100,235)))
        img += cv2.resize(cv2.GaussianBlur(cv2.resize(halo,(320,180)),(0,0),7),(W,H))*0.32
        tex = {'fore': self.lit(self.front_up, t), 'hind': self.lit(self.tex_up, t, 1.7)}
        gain = 0.98 if 61<=f<=141 else 0.84
        # Average three moments in time to get motion blur.
        acc = None; offsets = (-0.2, 0.0, 0.2)             # shutter motion blur
        for o in offsets:
            layer = img.copy()
            for _,mesh,kind,light in self.fly.wings(f+o, t+o/FPS):
                draw_wing(layer, mesh, tex[kind], 0.93, gain*light)
            acc = layer if acc is None else acc+layer
        img[:] = acc/len(offsets)
        for i,(_,mesh,_,_) in enumerate(wings):
            self.glitter(img, mesh, slice(i*1300,(i+1)*1300), t, 0.95, 0.6)
        for k,(_,mesh,kind,_) in enumerate(wings):          # gold glints on the leading edges
            if kind != 'fore': continue
            a = 20000+k*700; u = 0.015+0.07*self.u[a:a+700]**2; v = 0.25+0.73*self.v[a:a+700]
            pos = map_points(mesh, u, v) + self.jit[a:a+700]*1.6*scale
            amp = self.lum[a:a+700]**2*(0.5+0.5*np.sin(self.seed[a:a+700]+t*5))
            col = np.where((self.lum[a:a+700]>0.8)[:,None], rgb(245,235,255), rgb(255,185,125))
            splat(img, pos, (col*amp[:,None]).astype(np.float32), 1.1)
        # out-of-focus sparks drifting below the wake
        for i in range(70):
            s = (self.u[i]+t*(0.25+0.3*self.lum[i]))%1.0
            p = A['root'] + (trail[-1]-A['root'])*s + np.array((self.jit[i,0]*40, 60+self.jit[i,1]*55))*(0.4+s)*scale
            a = float(np.clip(s*6,0,1)*(1-s))*0.8
            bokeh(img, p[0], p[1], (2+5*self.v[i]**3)*scale, PALETTE[(1,2,2,3,4,0)[i%6]], a, 0.2, 0.2)
        unit = max(scale,0.45)
        self.body(img, A['head'], A['tail'], 8*unit, 0.85, t)
        for i,tip in enumerate(A['antennae']):
            self.antenna(img, A['neck'], tip, 0.12 if i==0 else -0.1, 2.3*max(scale,0.7), 0.75)

    # ---------- front view ----------
    # Four meshes for the front view; the left side mirrors the right.
    def front_grids(self, zoom, t, flap):
        C = kf.FRONT_CENTER; origin = np.array((642.0,372.0))
        out = []
        for base, root0, tex in ((kf.FRONT_UP,(8,-4),0),(kf.FRONT_LOW,(6,14),1)):
            for side in (1,-1):
                pts = base-C
                pts = pts*np.array((side*flap,1.0))
                root = np.array((side*root0[0], root0[1]),float)
                g = wing_grid(root*zoom+origin, pts*zoom+origin, t + (0 if side>0 else 0.15), 0.55, notch=0.04 if tex==0 else 0.0)
                out.append((g,tex))
        return out  # up-right, up-left, low-right, low-left

    # solid = textured butterfly, dots = particle butterfly (both 0 to 1).
    def front(self, img, f, t, zoom, solid, dots):
        flap = 1.0 + 0.028*np.sin(t*3.3) - 0.02*np.sin(t*1.7)
        grids = self.front_grids(zoom, t, flap)
        o = np.array((642.0,372.0))
        def S(x,y): return o + (np.array((x*2.0,y*2.0))-kf.FRONT_CENTER)*zoom
        # Textured version.
        if solid > 0:
            halo = np.zeros((H,W,3),np.float32)
            for g,_ in grids:
                cv2.fillPoly(halo,[np.int32(np.clip(np.vstack([g[0,0],g[-1]]),-4000,5000))],tuple(float(c) for c in rgb(25,80,210)))
            img += cv2.resize(cv2.GaussianBlur(cv2.resize(halo,(320,180)),(0,0),7),(W,H))*0.2*solid
            # amber under-wings
            layer = np.zeros((H,W,3),np.float32)
            for side in (1,-1):
                for pts,col,a in ((((320,205),(321+side*24,238),(321+side*52,297),(321+side*36,300),(321+side*8,252)),rgb(175,80,45),1),
                                  (((320,212),(321+side*20,240),(321+side*42,286),(321+side*9,244)),rgb(255,190,110),1)):
                    cv2.fillPoly(layer,[np.int32(np.array([S(*p) for p in pts])*4)],tuple(float(c*a) for c in col),cv2.LINE_AA,2)
            layer = cv2.GaussianBlur(layer,(0,0),3*max(zoom,1))
            if not hasattr(self,'grain'):
                self.grain = (0.45+1.1*np.random.default_rng(9).random((H//2,W//2)).astype(np.float32))
                self.grain = cv2.resize(self.grain,(W,H))[...,None]
            layer *= self.grain
            for idx in (2,3,0,1):
                g, tx = grids[idx]
                draw_wing(img, g, self.lit(self.front_up if tx==0 else self.front_low, t, idx*1.3), solid*0.95, 0.92)
            img *= 1 - np.minimum(layer.max(2,keepdims=True),1)*0.5*solid
            img += layer*0.7*solid
            for k,idx in enumerate((0,1,2,3)):
                self.glitter(img, grids[idx][0], slice(k*1700,(k+1)*1700), t, 0.85*solid, 0.6)
            # scales shedding from the margins
            for idx in range(4):
                a = 12000+idx*900; uu = self.u[a:a+900]
                vv = 0.96+0.04*self.v[a:a+900]
                out = np.abs(self.jit[a:a+900,:1])*9*zoom
                base = map_points(grids[idx][0], uu, vv)
                away = base-o; away /= np.linalg.norm(away,axis=1,keepdims=True)+1e-6
                pos = base + away*out + self.jit[a:a+900]*2.5
                amp = self.lum[a:a+900]**3*solid*(0.7+0.3*np.sin(self.seed[a:a+900]+t*8))
                splat(img, pos, (rgb(190,215,255)*amp[:,None]).astype(np.float32), 1.1)
            # bright scale streaks along the upper leading edges
            for idx in (0,1):
                u = self.jit[9000:10400,0]**2*0.012 + 0.015
                v = 0.2+0.8*self.v[9000:10400]
                pos = map_points(grids[idx][0], np.clip(u,0,1), v) + self.jit[9000:10400]*5*zoom*(v[:,None]**2)
                splat(img, pos, np.tile(rgb(240,220,240),(1400,1))*(self.lum[9000:10400,None]*0.55*solid).astype(np.float32), 1.1)
        # Particle version, coloured by sampling the wing textures.
        if dots > 0:
            n = 34000
            u, v, wid = self.u[:n], self.v[:n], self.wing_id[:n]
            pos = np.zeros((n,2)); col = np.zeros((n,3),np.float32)
            for k in range(4):
                m = wid==k; g, tx = grids[k]
                pos[m] = map_points(g, u[m], v[m])
                tex = (self.front_up if tx==0 else self.front_low)[0]
                col[m] = tex[(v[m]*(tex.shape[0]-1)).astype(int), (u[m]*(tex.shape[1]-1)).astype(int), :3]
            loose = np.clip(zoom-1,0,2.5)
            pos += self.jit[:n]*(2.0 + (v**6*16)[:,None]*np.ones((1,2)) + loose*6*np.ones((n,1)))
            col = col*np.array((1.2,1.0,0.6),np.float32)*(0.5+0.75*self.lum[:n,None]**2)
            white = (v>0.9)&(self.lum[:n]>0.75)|(u<0.03)&(v>0.4)&(wid<2)&(self.lum[:n]>0.4)
            col[white] = rgb(225,225,255)*0.55
            splat(img, pos, (col*dots).astype(np.float32), np.clip((0.8+self.lum[:n]*1.3)*zoom**0.9,0.6,7))
        if dots > 0:          # amber sparks of the under-wings
            m = 2400; s = self.u[34000:34000+m]; side = np.where(self.lum[34000:34000+m]>0.5,1,-1)
            x = 321 + side*(8+s*36) + self.jit[34000:34000+m,0]*s*7
            y = 212 + s*85 + self.jit[34000:34000+m,1]*4
            pos = o + (np.stack([x*2,y*2],1)-kf.FRONT_CENTER)*zoom
            splat(img, pos, np.tile(rgb(215,90,45),(m,1))*np.float32(dots*0.9), min(1.2*zoom,5))
        width = 9.5*zoom
        self.body(img, S(321,166), S(321,287), width, min(1.0,solid+dots), t)
        for side in (1,-1):
            self.antenna(img, S(321+side*3,170), S(321+side*41,43), side*0.07, 2*min(zoom,2), 0.55*min(1,solid+dots*0.5))

    # ---------- timeline ----------
    # Timeline: decides which scene each frame number belongs to.
    def compose(self, f):
        t = f/FPS
        img = np.zeros((H,W,3),np.float32)
        img += rgb(4,2,7)
        # Blank frames where the reference showed a title card.
        if 3 <= f <= 11:                      # reference shows its title card here
            return img
        # Flight shots.
        if f < 3 or 12 <= f <= 197:
            ff = 193 if f < 3 else f
            self.flight(img, ff, ff/FPS)
        elif 198 <= f <= 203 or 350 <= f <= 355:   # dip to black
            self.front(img, 300, t, 1.0, 1.0, 0.0)
            return img*0.035 + rgb(3,1,4)
        else:
            # Burst, reveal and front view (this sequence happens twice).
            first = f < 350
            img += self.radial*rgb(13,19,52)
            start = 204 if first else 356
            age = f-start
            zoom = kf.curve(kf.ZOOM1 if first else kf.ZOOM2, f)
            a, b = (216,232) if first else (368,384)     # dots appear
            c, d = (256,268) if first else (408,417)     # dots solidify
            dots = np.clip((f-a)/(b-a),0,1)*(1-np.clip((f-c)/(d-c),0,1))
            solid = float(np.clip((f-c)/(d-c),0,1))
            if age >= (b-start):
                amb = float(np.clip((f-c)/30,0,1)) if first else (1.0 if f>=420 else 0.12)
                discs = float(np.clip((f-290)/15,0,0.75)) if first else (0.75 if f>=420 else 0.0)
                self.ambient.draw(img, t, amb, discs)
            if dots > 0 or solid > 0:
                self.front(img, f, t, zoom, solid, float(dots))
            if age < 34:
                fade = float(np.clip(1-(age-18)/14,0,1))*min(1.0, 0.75+age*0.1)
                self.burst.draw(img, age, fade)
                flash = np.exp(-((age-18)/7.0)**2)
                img += rgb(175,115,130)*float(flash*0.12)*(0.35+self.radial)
            # horizontal smear while the dots lock into a solid wing
            if c+4 <= f <= d+2 and f < 420:
                img = cv2.blur(img,(15,1))*0.6 + img*0.4
        return img

    # Final pass: bloom, haze, soft edges, highlight roll-off and vignette.
    def render(self, f):
        img = self.compose(f)
        small = cv2.resize(img,(320,180),interpolation=cv2.INTER_AREA)
        bright = np.maximum(small-0.3,0)
        glow = cv2.GaussianBlur(small,(0,0),2.2)*0.10 + cv2.GaussianBlur(bright,(0,0),5)*0.6 + cv2.GaussianBlur(bright,(0,0),16)*0.4
        img = img + cv2.resize(glow,(W,H))
        img = img*0.86 + cv2.GaussianBlur(img,(0,0),1.6)*0.14
        # depth of field: soften the outer frame
        soft = cv2.GaussianBlur(img,(0,0),2.4)
        d = 1-self.vignette
        img += (soft-img)*np.clip(d*2.2,0,0.8)
        img = np.where(img>0.78, 0.78+0.22*np.tanh((img-0.78)/0.45), img)*(0.35+0.65*self.vignette)
        return (np.clip(img,0,1)*255+0.5).astype(np.uint8)
