# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""Rigid 3-D butterfly: hinged fore and hind wings, fitted to the poses traced from
the reference so that it turns and flaps as one solid object."""
# SciPy solves for the camera-relative pose that best matches the traced points.
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import keyframes as kf
from wings import wing_grid

# Focal length of the perspective camera, in pixels.
FOCAL = 1400.0
FLAP_PERIOD = 30.0                      # frames per wing beat
# planforms in the wing plane: (forward, spanwise)
FORE = np.array([(.22,.20),(.44,.76),(.62,1.22),(.18,1.20),(-.24,.98),(-.24,.30)])
HIND = np.array([(.08,.34),(-.04,.92),(-.36,1.00),(-.68,.76),(-.70,.34),(-.32,.07)])
# points of one side matching the six traced outline points (head side to tail side)
MATCH = np.array([(.38,.55),(.60,1.20),(.12,1.10),(-.30,.90),(-.64,.56),(-.30,.07)])
FEELER = np.array([(.92,.26,.18),(.92,-.26,.18)])

# Both sides use the same flat shape; side is +1 or -1.
def hinge(pts, side, flap):
    """(forward, span) points -> 3-D, raised by the flap angle; tips curl with the beat."""
    x, s = pts[...,0], pts[...,1]
    a = flap + 0.22*s*np.cos(flap*2.0)
    return np.stack([x, side*s*np.cos(a), s*np.sin(a)], -1)

# A pose is x, y, size and a 3-D rotation; returns screen points and depth.
def project(P, pose):
    tx, ty, scale, rx, ry, rz = pose[:6]
    q = Rotation.from_rotvec((rx,ry,rz)).apply(P.reshape(-1,3))*scale
    k = FOCAL/np.maximum(FOCAL - q[:,2], 300.0)
    return (q[:,:2]*k[:,None] + (tx,ty)).reshape(P.shape[:-1]+(2,)), q[:,2].reshape(P.shape[:-1])

# Where the model puts the root, wing outline points and antenna tips.
def model_points(pose):
    flap = pose[6]
    pts = [np.zeros((1,3)), hinge(MATCH,1,flap), hinge(MATCH,-1,flap), FEELER]
    return project(np.vstack(pts), pose)[0]

# The traced data in the same order as model_points. first_is_left swaps the sides.
def _targets(keys, first_is_left):
    frames = np.array([k[0] for k in keys], float)
    data = np.stack([k[1] for k in keys])*2.0          # root, top6, bottom6, 2 antennae, 4 trail
    top, bot, ant = data[:,1:7], data[:,7:13], data[:,13:15]
    a, b = (top, bot) if first_is_left else (bot, top)
    return frames, np.concatenate([data[:,:1], a, b, ant], 1)

# The root and antennae count for more in the fit.
WEIGHT = np.r_[3.0, [1,1.4,1,1,1,1.2]*np.array(1), [1,1.4,1,1,1,1.2], 1.5, 1.5][:,None]

# Fit one shot: the pose is stored at knots about every 7 frames.
def _fit_shot(keys, step=7):
    best = None
    rng = np.random.default_rng(1)
    # Try both left/right assignments and keep the better one.
    for mirrored in (True, False):
        frames, tgt = _targets(keys, mirrored)
        knots = np.linspace(frames[0], frames[-1], max(3, int((frames[-1]-frames[0])/step)+1))
        size = np.linalg.norm(tgt - tgt[:,:1], axis=2).max(1)
        def expand(x):
            X = x[:-1].reshape(len(knots),6)
            pose = np.stack([np.interp(frames, knots, X[:,i]) for i in range(6)], 1)
            flap = 0.42 + 0.5*np.sin(2*np.pi*frames/FLAP_PERIOD + x[-1])
            return X, np.column_stack([pose, flap])
        # Errors to minimise: distance to the traced points, plus a smoothness penalty.
        def residual(x):
            X, poses = expand(x)
            r = [((model_points(p)-t)*WEIGHT/max(s,60)).ravel() for p,t,s in zip(poses,tgt,size)]
            d2 = np.diff(X, 2, axis=0)
            r.append((d2*np.array((.012,.012,.012,1.6,1.6,1.6))).ravel())
            return np.concatenate(r)
        # Starting pose for the solver.
        def guess(rv):
            rows = []
            for t in knots:
                i = np.argmin(abs(frames-t))
                rows.append([tgt[i,0,0], tgt[i,0,1], size[i]/1.3, *rv])
            return np.r_[np.ravel(rows), rng.uniform(0,6.28)]
        # Try several starting rotations so the solver does not settle on a bad one.
        trials = [guess(rv) for rv in Rotation.random(10, random_state=3).as_rotvec()]
        cost = [np.sum(residual(x)**2) for x in trials]
        scored = []
        for i in np.argsort(cost)[:5]:
            sol = least_squares(residual, trials[i], max_nfev=14, loss='soft_l1', f_scale=.15)
            scored.append(sol)
        sol = min(scored, key=lambda s: s.cost)
        if best is None or sol.cost < best[0].cost:
            best = (sol, knots, mirrored)
    sol = best[0]
    return best[1], sol.x[:-1].reshape(len(best[1]),6), sol.x[-1], sol.cost

# The fitted butterfly used by the three flight shots.
class Flight:
    def __init__(self):
        from scipy.interpolate import CubicSpline
        self.shots = []
        for keys in (kf.SHOT_A, kf.SHOT_B, kf.SHOT_C):
            knots, X, phase, cost = _fit_shot(keys)
            self.shots.append((CubicSpline(knots, X, bc_type='natural'), phase, keys[0][0], keys[-1][0]))

    # Pose plus wing angle at any frame, including fractions for motion blur.
    def state(self, f):
        sp, phase, lo, hi = self.shots[0 if f < 60.5 else (1 if f < 141.5 else 2)]
        flap = 0.42 + 0.5*np.sin(2*np.pi*f/FLAP_PERIOD + phase)
        return np.r_[sp(np.clip(f,lo,hi)), flap]

    def wings(self, f, t):
        """List of (depth, mesh, texture kind, light) sorted back to front."""
        pose = self.state(f); flap = pose[6]; out = []
        R = Rotation.from_rotvec(pose[3:6])
        # Light each side by how directly it faces the camera.
        for side in (1,-1):
            normal = R.apply((0, -side*np.sin(flap), np.cos(flap)))
            light = 0.62 + 0.5*abs(normal[2]) + 0.12*max(-normal[1],0)
            for kind, plan, lag in (('fore',FORE,0.0),('hind',HIND,-0.14)):
                flat = wing_grid(np.zeros(2), plan, t, 0.6, notch=0.04 if kind=='fore' else 0.0)
                P = hinge(flat, side, flap + lag*np.cos(2*np.pi*f/FLAP_PERIOD))
                mesh, depth = project(P, pose)
                out.append((depth.mean() - (1 if kind=='hind' else 0), mesh, kind, light))
        # Farthest wing is drawn first.
        return sorted(out, key=lambda w: w[0])

    # Screen positions of the head, tail, neck and antenna tips.
    def anchors(self, f):
        pose = self.state(f)
        body = np.array([(.34,0,0),(-.82,0,-.04),(.30,0,.02),(.92,.26,.18),(.92,-.26,.18)])
        p = project(body, pose)[0]
        return dict(head=p[0], tail=p[1], neck=p[2], antennae=p[3:5], scale=pose[2],
                    root=project(np.zeros((1,3)), pose)[0][0])
