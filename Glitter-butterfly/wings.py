# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Procedural wing textures (polar layout: u = angle round the wing, v = root->margin)
and a deforming triangle-mesh rasteriser."""
# NumPy does the maths, OpenCV does the image warping.
import numpy as np, cv2

# Texture size: width follows the angle round the wing, height runs root to margin.
TW, TH = 512, 320

# Smooth random noise, made by enlarging a tiny random grid.
def _noise(rng, scale_x, scale_y):
    small = rng.random((scale_y, scale_x), dtype=np.float32)
    return cv2.resize(small, (TW, TH), interpolation=cv2.INTER_CUBIC)

# Map v (0 at root, 1 at margin) onto a colour gradient.
def _ramp(v, stops):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(v, xs, [s[1][c] for s in stops]) for c in range(3)], -1).astype(np.float32)

def make_texture(seed, kind, front=False):
    """Returns (base, sheen): premultiplied BGRA float texture and an additive glint layer."""
    # Seeded generator: the same seed always paints the same wing.
    rng = np.random.default_rng(seed)
    u, v = np.meshgrid(np.linspace(0,1,TW,dtype=np.float32), np.linspace(0,1,TH,dtype=np.float32))
    # domain warp: makes every rib and band wander like real membrane
    wu = u + (_noise(rng,6,6)-.5)*.018 + (_noise(rng,18,14)-.5)*.004 + .022*np.sin(v*3.4)*(1-u)
    # Colours in RGB, from deep violet at the root to ice blue near the edge.
    stops = [(0,(22,20,62)),(.16,(32,62,150)),(.4,(48,128,215)),(.66,(96,186,246)),(.86,(138,200,245)),(1,(80,92,180))]
    if kind == 'lower':
        stops = [(0,(26,20,66)),(.2,(30,58,160)),(.5,(32,118,220)),(.78,(80,180,250)),(.9,(120,195,245)),(1,(70,70,165))]
    col = _ramp(v, stops)
    col += (_noise(rng,9,7)-.5)[...,None]*np.array((10,55,45),np.float32)      # iridescent patches
    # folded panels between the main ribs
    # Rib positions split the wing into panels.
    ribs = np.concatenate([[0], np.sort(np.linspace(.1,.92,9)+rng.uniform(-.028,.028,9)), [1]]).astype(np.float32)
    k = np.clip(np.searchsorted(ribs, wu)-1, 0, len(ribs)-2)
    frac = np.clip((wu-ribs[k])/(ribs[k+1]-ribs[k]), 0, 1)
    # Each panel is shaded from dark to light, which reads as a folded membrane.
    fold = 0.56 + 0.82*frac**1.6 + 0.2*np.exp(-((frac-.12)/.08)**2)
    col *= (1 + (fold-1)*np.clip(v*2.2,0,1))[...,None]
    # thin creases and soft ridged highlights running outwards
    crease = 1-np.abs(_noise(rng,11,70)*2-1)
    col += (crease**7*np.clip(v*1.6-.2,0,1))[...,None]*np.array((55,75,85),np.float32)
    streak = _noise(rng,5,120)
    col *= (0.84 + 0.32*streak)[...,None]
    # veins: tapering main ribs, two orders of forks and the closed central cell
    # Veins are thin dark lines; glint is the highlight running beside each one.
    veins = np.zeros_like(u); glint = np.zeros_like(u)
    width = 0.0085*(1.15-v)+0.0022
    for r in ribs[1:-1]:
        d = wu - r
        veins = np.maximum(veins, np.exp(-(d/width)**2)*np.clip((v-.04)*6,0,1))
        glint = np.maximum(glint, np.exp(-((d-width*1.7)/(width*.9))**2)*np.clip(v*1.4,0,1))
        for order in range(3):
            start = rng.uniform(.36,.8); sgn = rng.choice((-1,1))
            d2 = d - sgn*np.clip(v-start,0,1)*rng.uniform(.08,.2)
            veins = np.maximum(veins, (0.8-.18*order)*np.exp(-(d2/.0024)**2)*(v>start))
    # The closed cell near the middle of a butterfly wing.
    cell = np.exp(-((v - (.36+.07*np.sin(wu*9)))/.006)**2)*((wu>.25)&(wu<.62))
    veins = np.maximum(veins, cell*.8)
    col *= (1 - .7*veins)[...,None]
    col += (glint*.8)[...,None]*np.array((60,95,110),np.float32)
    # rows of overlapping scales and pigment grain
    # Fine detail: overlapping scale rows plus pigment grain.
    rows = np.sin(v*330 + (_noise(rng,40,30)-.5)*9)*np.sin(wu*520)
    col *= (1 + .11*rows*np.clip(v*2,0,1))[...,None]
    fine = rng.random((TH,TW)).astype(np.float32)
    col *= (1 + (fine-.5)*(.25+.45*v))[...,None]
    # warm trailing base
    # Amber patch near the trailing base (switched off for front=True).
    warm = np.clip((u-.62)/.2,0,1)*np.clip(1-np.abs(v-.6)/.5,0,1) if kind=='upper' else np.clip((u-.72)/.2,0,1)*np.clip(v*2,0,1)
    if front: warm = warm*0
    col = col*(1-warm[...,None]) + np.array((215,105,72),np.float32)*(warm*(.7+.6*streak))[...,None]
    # bronze-black leading edge with gold flecks
    # Dark front edge of the wing.
    dark = np.clip(1-np.abs(wu-.09)/(.085+.03*_noise(rng,6,20)),0,1)*np.clip(v*2.2-.35,0,1)
    dark = np.clip(dark*1.8,0,.9)
    col = col*(1-dark[...,None]) + np.array((38,20,34),np.float32)*dark[...,None]
    flecks = (_noise(rng,60,90)>.68)*dark
    col += flecks[...,None]*np.array((190,140,100),np.float32)
    # Bright rim along the very front edge.
    lead = np.exp(-((u-.018)/.016)**2)*np.clip(v*2.5,0,1)
    col += lead[...,None]*np.array((175,140,135),np.float32)*(.1+1.5*_noise(rng,6,60))[...,None]
    # margin: dusky band, pale spots, luminous fringe
    # Outer margin: dusky band, pale spots, then a glowing fringe.
    band = np.exp(-((v-.915)/.04)**2)
    col *= (1-.38*band)[...,None]
    spots = np.clip((np.sin(wu*150)-.72)*4,0,1)*np.exp(-((v-.915)/.014)**2)
    col += spots[...,None]*np.array((150,170,210),np.float32)
    col += np.exp(-((v-.968)/.016)**2)[...,None]*np.array((60,80,125),np.float32)
    spark = (rng.random((TH,TW)) > .991-.018*v**3).astype(np.float32)
    col += spark[...,None]*np.array((130,165,195),np.float32)
    # Alpha with a slightly ragged outline so the edge does not look like vector art.
    ragged = _noise(rng,110,9)
    alpha = np.clip((.985 - v + (ragged-.5)*.04)/.022, 0, 1)
    alpha *= np.clip(u/.01,0,1)*np.clip((1-u)/.035,0,1)
    alpha *= .97 - .2*np.clip((v-.8)*5,0,1)
    # Convert to premultiplied BGRA, the form used when compositing.
    bgr = np.clip(col[...,::-1],0,255)/255.0
    base = np.dstack([bgr*alpha[...,None], alpha]).astype(np.float32)
    # Separate glint layer that is faded in and out over time.
    g = np.clip(_noise(rng,6,14)*1.9-1.05,0,1)*(.35+crease**4)*np.clip(v*2-.4,0,1)*alpha
    sheen = np.dstack([g*.55, g*.42, g*.3, np.zeros_like(g)]).astype(np.float32)
    return base, sheen

# Catmull-Rom curve used for wing outlines and trail paths.
def _spline(P, n):
    """Catmull-Rom through P, sampled at n points."""
    P = np.vstack([2*P[0]-P[1], P, 2*P[-1]-P[-2]])
    s = np.linspace(0, len(P)-3, n); i = np.minimum(s.astype(int), len(P)-4); t = (s-i)[:,None]
    p0,p1,p2,p3 = P[i],P[i+1],P[i+2],P[i+3]
    return 0.5*(2*p1 + (p2-p0)*t + (2*p0-5*p1+4*p2-p3)*t*t + (3*p1-p0-3*p2+p3)*t**3)

# Build the mesh: lines from the root to the outline, divided into rings.
# notch cuts the dip between wing lobes; flutter sets the edge ripple.
def wing_grid(root, outline, t, flutter=1.0, nu=41, nv=9, notch=0.0):
    """Screen-space mesh, shape (nv, nu, 2), with membrane bend and ripple."""
    edge = _spline(outline, nu)
    v = np.linspace(0,1,nv)[:,None,None]; u = np.linspace(0,1,nu)[None,:,None]
    a = np.linspace(0,1,nu)
    lobe = 1 - notch*np.exp(-((a-.48)/.05)**2) + .009*np.abs(np.sin(a*np.pi*11)) - .005
    edge = root + (edge-root)*lobe[:,None]
    spoke = edge[None] - root[None,None]
    grid = root[None,None] + spoke*v
    normal = np.concatenate([-spoke[...,1:], spoke[...,:1]], -1)
    # Sideways offset: a gentle membrane bend plus travelling waves at the edge.
    ripple = 0.035*np.sin(np.pi*v) + flutter*v*v*(0.020*np.sin(u*9 - t*7.0) + 0.008*np.sin(u*23 - t*11.0))
    return grid + normal*ripple

# Convert wing coordinates (u, v) to screen positions, used to place glitter.
def map_points(grid, u, v):
    nv, nu, _ = grid.shape
    x = u*(nu-1); y = v*(nv-1)
    i = np.minimum(x.astype(int), nu-2); j = np.minimum(y.astype(int), nv-2)
    fx = (x-i)[:,None]; fy = (y-j)[:,None]
    return ((grid[j,i]*(1-fx)+grid[j,i+1]*fx)*(1-fy) + (grid[j+1,i]*(1-fx)+grid[j+1,i+1]*fx)*fy)

# Every mesh triangle gets its own affine warp of the texture.
def draw_wing(img, grid, tex, opacity=1.0, gain=1.0):
    """Warp tex over the mesh and alpha-composite onto the float BGR image."""
    H, W = img.shape[:2]
    # Work only inside the bounding box of the wing to save time.
    lo = np.floor(grid.reshape(-1,2).min(0)).astype(int)-1; hi = np.ceil(grid.reshape(-1,2).max(0)).astype(int)+2
    lo = np.maximum(lo,0); hi = np.minimum(hi,(W,H))
    if np.any(hi-lo < 2): return
    layer = np.zeros((hi[1]-lo[1], hi[0]-lo[0], 4), np.float32)
    nv, nu, _ = grid.shape
    su = np.linspace(0,TW-1,nu); sv = np.linspace(0,TH-1,nv)
    # Two triangles per mesh cell.
    for j in range(nv-1):
        for i in range(nu-1):
            for idx in (((j,i),(j,i+1),(j+1,i+1)), ((j,i),(j+1,i+1),(j+1,i))):
                dst = np.float32([grid[a,b] for a,b in idx]) - lo.astype(np.float32)
                src = np.float32([(su[b],sv[a]) for a,b in idx])
                x0,y0 = np.maximum(np.floor(dst.min(0)).astype(int),0)
                x1,y1 = np.minimum(np.ceil(dst.max(0)).astype(int)+1,(layer.shape[1],layer.shape[0]))
                if x1-x0 < 1 or y1-y0 < 1: continue
                local = dst - np.float32((x0,y0))
                e1, e2 = local[1]-local[0], local[2]-local[0]
                if abs(e1[0]*e2[1]-e1[1]*e2[0]) < 0.5: continue
                # Warp the texture patch and copy it through the triangle mask.
                M = cv2.getAffineTransform(src, local)
                patch = cv2.warpAffine(tex, M, (int(x1-x0),int(y1-y0)), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                mask = np.zeros((y1-y0,x1-x0), np.uint8)
                cv2.fillConvexPoly(mask, np.int32(np.round(local*16)), 255, cv2.LINE_8, 4)
                cv2.copyTo(patch, mask, layer[y0:y1,x0:x1])
    # Alpha-composite the finished wing over the frame.
    roi = img[lo[1]:hi[1], lo[0]:hi[0]]
    a = layer[...,3:]*opacity
    roi *= 1-a
    roi += layer[...,:3]*(opacity*gain)
