# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""New Year 2027 'Wish Galaxy'.  Usage: python wish_galaxy.py out.mp4 [first last] | --stills t1,t2
Needs numpy, scipy, Pillow, opencv-python, ffmpeg, a bold serif font and Noto Color Emoji."""
import sys, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import PchipInterpolator

W, H, FPS, DUR, F = 1080, 1920, 30, 33.0, 1500.0
SERIF = "LiberationSerif-Bold.ttf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
cv2.setNumThreads(1)

GREEN, ORANGE, RED = (57,255,20), (255,135,0), (255,40,50)
BLUE, CYAN, YELLOW = (30,135,255), (0,245,255), (255,240,30)
PURPLE, WHITE = (185,70,255), (255,255,255)
COLORS = [GREEN, ORANGE, RED, BLUE, CYAN, YELLOW, PURPLE, WHITE]
CP = np.array([.15,.14,.13,.15,.14,.13,.12,.04])
PHRASES = ["Happy New Year!","Welcome 2027!","New Beginnings","New Dreams","Make It Count",
  "A Year of Possibilities","More Memories Ahead","Keep Shining","Dream Bigger","Cheers to 2027!",
  "Let Your Light Shine","Happiness & Success","Endless Possibilities","New Year, New Adventures",
  "Wishing You the Best","May Your Dreams Come True"]
EMOJIS = "🎉 🎊 🥳 🎆 🎇 ✨ 🥂 ❤ 🌟 🚀 🍀 🎈".split()

def mips(a):
    out = [a]
    while min(out[-1].shape[:2]) > 8:
        out.append(cv2.resize(out[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
    return out

def finish(rgb, alpha, size, glow=1.0):
    """premultiplied RGBA: solid core plus additive neon glow"""
    g = (.6*cv2.GaussianBlur(alpha,(0,0),size*.045) + .5*cv2.GaussianBlur(alpha,(0,0),size*.15))*glow
    rgb = np.asarray(rgb, np.float32); col = rgb
    core = rgb*alpha[...,None] if rgb.ndim == 3 else col*alpha[...,None]
    tint = cv2.GaussianBlur(core,(0,0),size*.1) if rgb.ndim == 3 else g[...,None]*col
    halo = tint*(glow*.8 if rgb.ndim == 3 else 1)*(1-alpha[...,None])
    return np.dstack([np.minimum(core+halo,255), alpha*255]).astype(np.uint8)

cache = {}
def text_sprite(s, col, size):
    k = (s,col,size)
    if k not in cache:
        font = ImageFont.truetype(SERIF, size)
        l,t,r,b = font.getbbox(s); pad = int(size*.45)
        im = Image.new("L",(r-l+2*pad, b-t+2*pad))
        ImageDraw.Draw(im).text((pad-l,pad-t), s, font=font, fill=255)
        a = np.asarray(im, np.float32)/255
        cache[k] = (mips(finish(col,a,size)), (r-l)/size, size)   # mip list, ink width in em, px per em
    return cache[k]

def emoji_sprite(e, glow):
    k = (e,glow)
    if k not in cache:
        font = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA",(230,230))
        ImageDraw.Draw(im).text((47,50), e, font=font, embedded_color=True)
        x = np.asarray(im, np.float32)
        cache[k] = (mips(finish(x[...,:3], x[...,3]/255, 109, glow)), 1.2, 109)
    return cache[k]

class Item:
    def __init__(s, sprite, pos, em, rot=(0,0,0), vel=(0,0,0), gain=1.0, hero=False):
        s.m, _, s.ppu = sprite
        s.pos, s.rot, s.vel = np.array(pos,float), np.array(rot,float), np.array(vel,float)
        h, w = s.m[0].shape[:2]
        s.hw, s.hh = w/s.ppu*em/2, h/s.ppu*em/2
        s.gain, s.hero, s.ph = gain, hero, rng.uniform(0,6.28)

def rmat(yaw, pitch, roll):
    cy,sy,cp,sp,cr,sr = np.cos(yaw),np.sin(yaw),np.cos(pitch),np.sin(pitch),np.cos(roll),np.sin(roll)
    return (np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]) @ np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])
            @ np.array([[cr,-sr,0],[sr,cr,0],[0,0,1]]))

rng = np.random.default_rng(2027)

# hero moments: (centre, lines, colour, em height)
HEROES = [((-1.5,-.8,22), ["HAPPY","NEW YEAR"], BLUE),
          ((2.6,1.2,48),  ["WELCOME","2027!"], ORANGE),
          ((-2.8,.6,74),  ["NEW","BEGINNINGS"], GREEN),
          ((2.4,-1.4,100),["DREAM","BIGGER"], RED),
          ((-2.0,1.0,126),["CHEERS","TO 2027!"], PURPLE)]
FINAL = np.array((0,0,158.))

items = []
for hp, lines, col in HEROES:
    sp = [text_sprite(l,col,260) for l in lines]
    em = 6.0/max(w for _,w,_ in sp)
    for i,s in enumerate(sp):
        items.append(Item(s, (hp[0], hp[1]+(i-.5)*em*1.05, hp[2]), em, hero=True))
for line, col, dy, width in [("HAPPY",YELLOW,-2.5,5.0),("NEW YEAR",YELLOW,-.6,6.3),("2027!",CYAN,1.9,5.4)]:
    s = text_sprite(line,col,300)
    items.append(Item(s,(0,dy,158), width/s[1], hero=True))

def blocked(p):
    for hp,_,_ in HEROES:
        if -14 < p[2]-hp[2] < 2 and abs(p[0]-hp[0]) < 3.8 and abs(p[1]-hp[1]) < 2.6: return True
    return -20 < p[2]-158 < 1.5 and abs(p[0]) < 4.2 and abs(p[1]) < 4.8

def dim(p):
    for c in [h[0] for h in HEROES]+[FINAL]:
        if 0 < p[2]-c[2] < 40 and abs(p[0]-c[0]) < 6 and abs(p[1]-c[1]) < 6: return .35
    return 1.0

def scatter(n, make, lo=(-14,-20,-6), hi=(14,20,215)):
    done = 0
    while done < n:
        p = rng.uniform(lo,hi)
        if blocked(p): continue
        items.append(make(p)); done += 1

def rand_text(p):
    col = COLORS[rng.choice(8,p=CP)]
    em = rng.choice([.2,.3,.45,.65], p=[.3,.35,.25,.1])
    wild = 1.0 if rng.random() < .15 else .25
    return Item(text_sprite(PHRASES[rng.integers(len(PHRASES))],col,80), p, em,
                rng.normal(0,[.3*wild,.15*wild,.12*wild]), rng.normal(0,[.12,.08,.2]), dim(p))
def rand_emoji(p):
    return Item(emoji_sprite(EMOJIS[rng.integers(len(EMOJIS))], .9 if rng.random()<.3 else 0.0), p,
                rng.uniform(.25,.6), (0,0,rng.normal(0,.35)), rng.normal(0,[.15,.12,.25]), dim(p)*.95)

scatter(1550, rand_text); scatter(200, rand_emoji)
# celebratory ring around the finale
for i in range(70):
    a = rng.uniform(0,6.28); r = rng.uniform(1,1.5)
    p = (np.cos(a)*4.0*r, np.sin(a)*5.6*r, 158+rng.uniform(.5,6))
    if abs(p[0]) < 3.7 and abs(p[1]) < 3.8: continue
    it = rand_emoji(p) if i%3==0 else rand_text(p); it.vel *= .3; it.gain = 1.0; items.append(it)

dust = rng.uniform((-18,-26,-10),(18,26,220),(5000,3))
dust_col = [COLORS[i] for i in rng.integers(0,8,5000)]
confetti = rng.uniform((-6,-10,145),(6,10,165),(450,3))

# camera: time, pivot x,y,z, distance, yaw, pitch, roll
K = [(0, 0,0,22, 40, 0,0,0), (2.2, -.4,-.3,22, 29, .42,.05,-.05),
     (4.4, -1.5,-.8,22, 11.5, .04,0,0), (6.2, -1.5,-.8,22, 8.8, -.05,0,.01),
     (8.0, .5,0,36, 13, -.65,.08,.09),
     (10.0, 2.6,1.2,48, 11, -.06,0,0), (11.6, 2.6,1.2,48, 8.6, .05,0,-.01),
     (13.4, 0,1,61, 13, .60,-.08,-.10),
     (15.4, -2.8,.6,74, 11, .06,0,0), (17.0, -2.8,.6,74, 8.6, -.04,0,.01),
     (18.6, 0,-.5,87, 12, -.55,-.05,.08),
     (20.4, 2.4,-1.4,100, 11, -.05,0,0), (22.0, 2.4,-1.4,100, 8.6, .05,0,-.01),
     (23.5, 0,0,113, 13, .65,.09,-.09),
     (25.0, -2,1,126, 11, .05,0,0), (26.5, -2,1,126, 8.8, -.05,0,.01),
     (28.0, -.5,0,143, 17, -.45,.05,.07),
     (30.2, 0,0,158, 13, .03,0,0), (33.0, 0,0,158, 11.6, -.06,0,0)]
K = np.array(K,float)
cam_f = PchipInterpolator(K[:,0], K[:,1:], axis=0)

def camera(t):
    x,y,z,d,yaw,pitch,roll = cam_f(t)
    R = rmat(yaw,pitch,roll)
    return np.array((x,y,z)) - R[:,2]*d, R

def draw(canvas, it, q, gain):
    """q: 4 projected corners"""
    x0,y0 = np.floor(q.min(0)).astype(int); x1,y1 = np.ceil(q.max(0)).astype(int)
    bx0,by0,bx1,by1 = max(x0,0),max(y0,0),min(x1,W),min(y1,H)
    if bx1-bx0 < 1 or by1-by0 < 1: return
    wpx = max(np.linalg.norm(q[1]-q[0]), 1)
    lvl = int(np.clip(np.floor(np.log2(it.m[0].shape[1]/wpx)), 0, len(it.m)-1))
    src = it.m[lvl]; h,w = src.shape[:2]
    M = cv2.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]), np.float32(q-(bx0,by0)))
    p = cv2.warpPerspective(src, M, (bx1-bx0,by1-by0), flags=cv2.INTER_LINEAR)
    g = int(gain*256)
    p = ((p.astype(np.uint16)*g) >> 8)
    roi = canvas[by0:by1, bx0:bx1]
    roi[:] = np.minimum(p[...,:3] + ((roi.astype(np.uint16)*(255-p[...,3:]))//255), 255)

def frame(t):
    C,R = camera(t)
    canvas = np.zeros((H,W,3), np.uint8)
    for pts, cols, big in ((dust,dust_col,False), (confetti,None,True)):
        if big and t < 28: continue
        pp = pts.copy()
        if big:
            pp[:,1] = (pp[:,1] + 10 + (t-28)*1.3) % 20 - 10
            pp[:,0] += .3*np.sin(t*2+pp[:,2])
        v = (pp-C) @ R
        for i in np.nonzero((v[:,2] > 2) & (v[:,2] < 55))[0]:
            sx,sy = W/2+F*v[i,0]/v[i,2], H/2+F*v[i,1]/v[i,2]
            if 0 <= sx < W and 0 <= sy < H:
                fade = max(0, 1-v[i,2]/55) * (min(1,(t-28)/1.5) if big else .8)
                col = COLORS[i%7] if big else cols[i]
                rad = min(7 if big else 3, (45 if big else 22)/v[i,2])
                cv2.circle(canvas, (int(sx*16),int(sy*16)), int(max(rad,.7)*16),
                           tuple(int(c*fade) for c in col), -1, cv2.LINE_AA, 4)
    vis = []
    for it in items:
        p = it.pos if it.hero else it.pos + it.vel*np.sin(t*.35+it.ph)*3
        z = (p-C) @ R[:,2]
        if 1.0 < z < (90 if it.hero else 62): vis.append((z,p,it))
    vis.sort(key=lambda v: -v[0])
    for z,p,it in vis:
        if it.hero:
            ry,rx,rz = .03*np.sin(t*.9+p[2]), 0, 0
        else:
            ry,rx,rz = it.rot + .08*np.sin(t*.7+it.ph)
        A = rmat(ry,rx,rz)
        ax, ay = A[:,0]*it.hw, A[:,1]*it.hh
        v = (np.array([p-ax-ay, p+ax-ay, p+ax+ay, p-ax+ay]) - C) @ R
        if v[:,2].min() < .5: continue
        q = v[:,:2]/v[:,2:]*F + (W/2,H/2)
        fade = min(1,(z-1)/(3.0 if it.hero else 2.0))
        if not it.hero:
            fade *= np.clip((62-z)/35, 0, 1)*it.gain
            if np.ptp(q[:,1]) < 3: continue
        else:
            fade *= np.clip((34-z)/14, 0, 1)
        if fade > .02: draw(canvas, it, q, min(fade,1))
    k = min(1, t/.8, (DUR-t)/.5)
    return canvas if k >= 1 else (canvas*max(k,0)).astype(np.uint8)

if __name__ == "__main__":
    if sys.argv[1] == "--stills":
        for i,t in enumerate(map(float, sys.argv[2].split(","))):
            Image.fromarray(frame(t)).save(f"still{i}.png")
        sys.exit()
    a,b = (int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv) > 3 else (0,int(DUR*FPS))
    ff = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}",
        "-r",str(FPS),"-i","-","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",sys.argv[1]],
        stdin=subprocess.PIPE)
    for n in range(a,b): ff.stdin.write(frame(n/FPS).tobytes())
    ff.stdin.close(); ff.wait()
