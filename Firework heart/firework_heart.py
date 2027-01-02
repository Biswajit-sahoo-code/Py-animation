"""
Firework Heart - by Neutron.py
  pip install numpy opencv-python
  python firework_heart.py          -> saves firework_heart.mp4 (720x1280)
  python firework_heart.py --live   -> plays in a window (Esc to quit)
Optional: ffmpeg on PATH gives a smaller, phone-friendly H.264 file.
"""
import math, os, random, shutil, subprocess, sys
import cv2
import numpy as np

W, H, FPS, SECONDS = 720, 1280, 30, 18
CX, CY, SCALE = W / 2, H / 2 - 20, 13.0      # heart centre and size
LAP = 3.6                                    # seconds for one trip round the heart
SPARKS_PER_FRAME = 8
random.seed(7)


def heart(t, k=1.0):
    """Classic parametric heart, in screen coordinates."""
    x = 16 * math.sin(t) ** 3
    y = 13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)
    return np.array([CX + x * SCALE * k, CY - y * SCALE * k])


def colour(t):
    """Pink -> white -> lavender blue, going round the heart (BGR)."""
    stops = [(0.00, (235, 200, 255)), (0.25, (245, 240, 255)), (0.50, (255, 225, 225)),
             (0.65, (255, 150, 140)), (0.82, (215, 130, 255)), (1.00, (235, 200, 255))]
    u = (t / math.tau) % 1
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if u <= b:
            f = (u - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * f for i in range(3))
    return stops[-1][1]


class Spark:
    """A bead that shoots off the heart, trailing a thin line back to its origin."""
    def __init__(self, t):
        self.start = heart(t)
        d = heart(t + 0.01) - heart(t - 0.01)
        tangent = d / (np.linalg.norm(d) + 1e-9)
        out = self.start - (CX, CY)
        out /= np.linalg.norm(out) + 1e-9
        inward = random.random() < 0.12          # a few short inner ticks
        if inward:
            v = -out * random.uniform(20, 55)
        else:                                    # fan: backwards along path + outwards
            v = out * random.uniform(110, 420) - tangent * random.uniform(0, 260)
        self.v = v
        self.life = random.uniform(0.5, 0.9) if inward else random.uniform(3.8, 5.2)
        self.age = 0.0
        self.size = random.choice([2, 3, 3, 4, 7, 8])
        self.col = colour(t)

    def pos(self, age):
        return self.start + self.v * (1 - math.exp(-0.9 * max(age, 0))) / 1.0

    def draw(self, img):
        fade = min(1.0, (1 - self.age / self.life) * 2.5)
        col = tuple(c * fade for c in self.col)
        tip = self.pos(self.age)
        tail = self.pos((self.age - 2.6) * 0.9)   # tail lets go after a moment
        line(img, tail, tip, tuple(c * 0.75 for c in col))
        if self.age < 2.2:                         # young: round glowing bead
            dot(img, tip, self.size * (1 - self.age * 0.2), col)
        else:                                      # old: tiny twinkling star
            r = 2 + 3 * abs(math.sin(self.age * 9 + self.size))
            for a in (0, math.pi / 3, 2 * math.pi / 3):
                off = np.array([math.cos(a), math.sin(a)]) * r
                line(img, tip - off, tip + off, col)


def fx(p):                      # sub-pixel coordinates for smooth anti-aliasing
    return (int(p[0] * 16), int(p[1] * 16))

def line(img, a, b, col, width=1):
    cv2.line(img, fx(a), fx(b), col, width, cv2.LINE_AA, 4)

def dot(img, p, r, col):
    cv2.circle(img, fx(p), int(max(r, 0.8) * 16), col, -1, cv2.LINE_AA, 4)


def ember_heart(img, upto, now, beat):
    """The burnt-in outline: once the comet passes a point, it stays lit."""
    start = math.pi * 1.6
    for i in range(240):
        t = start + i / 240 * math.tau
        if t > upto:
            break
        p = heart(t, beat)
        tw = 0.75 + 0.25 * math.sin(now * 5 + i * 1.7)
        col = tuple(c * tw for c in colour(t))
        line(img, p, heart(t + math.tau / 240, beat), col, 2)
        if i % 3 == 0:
            dot(img, p, 2.5 + 1.5 * tw, col)


def frames():
    sparks = []
    stars = [(random.randrange(W), random.randrange(H), random.random() * 6) for _ in range(140)]
    rings = [(1.18, 3.4), (0.70, 4.6), (1.00, 6.0)]   # (scale, time it appears)
    prev_t = math.pi * 1.6                            # start upper-left
    for n in range(FPS * SECONDS):
        now = n / FPS
        img = np.zeros((H, W, 3), np.uint8)
        img[:] = (12, 3, 4)
        for x, y, ph in stars:
            b = 60 + 70 * abs(math.sin(now * 1.3 + ph))
            dot(img, (x, y), 1, (b, b, b))

        beat = 1 + 0.025 * max(0, math.sin(now * math.tau * 1.2)) ** 6
        for k, born in rings:
            a = min(1.0, max(0.0, now - born))
            if a:
                pts = np.array([fx(heart(i / 200 * math.tau, k * beat)) for i in range(200)])
                cv2.polylines(img, [pts], True, (190*a, 180*a, 200*a), 1, cv2.LINE_AA, 4)

        head = math.pi * 1.6 + now / LAP * math.tau
        ramp = min(1.0, now / 0.8)
        for i in range(int(SPARKS_PER_FRAME * ramp) or 1):
            sparks.append(Spark(prev_t + (head - prev_t) * i / SPARKS_PER_FRAME))
        prev_t = head

        for s in sparks:
            s.age += 1 / FPS
        sparks = [s for s in sparks if s.age < s.life]
        for s in sparks:
            s.draw(img)

        ember_heart(img, head, now, beat)

        for i in range(45):                           # bright comet head
            t = head - i * 0.012
            jitter = np.array([random.uniform(-2, 2), random.uniform(-2, 2)])
            dot(img, heart(t) + jitter, 6 * (1 - i / 55), colour(t))

        small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 3), (W, H))
        img = cv2.addWeighted(img, 1.0, glow, 0.9, 0)
        cv2.putText(img, "@neutron.py", (W//2 - 75, H - 70), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, (150, 130, 150), 1, cv2.LINE_AA)
        yield img


def main():
    if "--live" in sys.argv:
        for img in frames():
            cv2.imshow("Firework Heart", cv2.resize(img, (450, 800)))
            if cv2.waitKey(1000 // FPS) == 27:
                break
        cv2.destroyAllWindows()
        return
    out = "firework_heart.mp4"
    tmp = "_raw.mp4" if shutil.which("ffmpeg") else out
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for img in frames():
        vw.write(img)
    vw.release()
    if tmp != out:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-c:v", "libx264",
                        "-crf", "20", "-pix_fmt", "yuv420p", out], check=True)
        os.remove(tmp)
    print("Saved", out)


if __name__ == "__main__":
    main()
