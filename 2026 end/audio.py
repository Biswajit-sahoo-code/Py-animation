# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""Original soundtrack, synthesised from scratch with NumPy."""
import wave
import numpy as np
SR, DUR = 44100, 25.0
rng = np.random.default_rng(12)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def build(path):
    mix = np.zeros((int(SR*DUR) + SR*3, 2))
    def put(sig, at, gain=1.0, pan=0.0):
        i = int(at*SR); n = min(len(sig), len(mix) - i)
        mix[i:i+n, 0] += sig[:n]*gain*(1 - pan)/1.2
        mix[i:i+n, 1] += sig[:n]*gain*(1 + pan)/1.2
    def times(d): return np.arange(int(d*SR))/SR
    def piano(m, at, g=.16, d=2.6):
        t = times(d); f = hz(m)
        s = sum(a*np.sin(2*np.pi*f*k*(1 + .0004*k*k)*t)*np.exp(-t*(1.3 + .9*k)) for k, a in ((1, 1), (2, .45), (3, .2), (4, .09), (6, .04)))
        put(s*np.minimum(t/.006, 1)*np.minimum((d - t)/.1, 1), at, g, (m - 67)/60)
    def strings(notes, at, d, g=.05, swell=1.2):
        t = times(d); env = np.minimum(t/swell, 1)*np.minimum((d - t)/1.0, 1)
        for j, m in enumerate(notes):
            for det, pan in ((-.11, -.6), (.0, 0), (.12, .6)):
                ph = 2*np.pi*hz(m + det)*t + .25*np.sin(2*np.pi*(4.6 + j*.2)*t)
                s = sum(np.sin(ph*k)/k**1.5 for k in range(1, 6))
                put(s*env, at, g/len(notes)*1.6, pan)
    def hiss(d, lo, hi):
        n = int(d*SR); sp = np.fft.rfft(rng.standard_normal(n))
        f = np.fft.rfftfreq(n, 1/SR); sp *= (f > lo) & (f < hi)
        s = np.fft.irfft(sp, n); return s/(np.abs(s).max() + 1e-9)
    def paper(at, d=.4, g=.14):
        t = times(d); put(hiss(d, 900, 7000)*np.sin(np.pi*t/d)**2*(.6 + .4*np.sin(2*np.pi*23*t)), at, g, rng.uniform(-.3, .3))
    def bell(m, at, g=.1, d=3.0):
        t = times(d); put(sum(np.sin(2*np.pi*hz(m)*r*t)*np.exp(-t*(1 + r*.4))/r for r in (1, 2.76, 5.4)), at, g)

    # clock in the dark
    for k in range(7):
        t = times(.07); f = 2300 if k % 2 == 0 else 1750
        put(np.sin(2*np.pi*f*t)*np.exp(-t*90) + hiss(.07, 2000, 9000)*np.exp(-t*160)*.6, .02 + k*.5, .2 - k*.015)
    strings([38, 45], 0, 3.6, .05, 1.6)
    bell(86, .05, .08); bell(81, 2.15, .12); paper(2.4, .8, .22)
    # memories: soft piano (D minor, resolving nowhere yet)
    chords = [(50, [62, 65, 69]), (46, [62, 65, 70]), (53, [60, 65, 69]), (48, [60, 64, 67])]
    for k, (bass, ch) in enumerate(chords):
        at = 3.3 + k*1.25
        piano(bass, at, .14, 3); [piano(n, at + .22*(j+1), .1) for j, n in enumerate(ch)]
        piano(ch[-1] + [12, 7, 8, 9][k], at + .94, .12)
    strings([50, 57, 62], 5.0, 4.0, .04, 2)
    # goodbye: accelerating turns, falling line, then near silence
    for k, at in enumerate([9.0, 9.55, 10.03, 10.45, 10.82, 11.14, 11.43, 11.7]):
        paper(at, .42 - k*.02, .2); piano([77, 76, 74, 72, 70, 69, 67, 65][k], at, .1, 2)
    strings([46, 53, 58, 62], 8.3, 3.8, .09, 2.4)
    for k in range(14): paper(11.8 + k*.09 + rng.random()*.06, .3, .07)
    piano(50, 12.6, .15, 3.5); piano(69, 13.05, .12, 3); piano(64, 13.6, .09, 2)
    # pencil writing
    t = times(1.8); put(hiss(1.8, 2500, 9000)*(.35 + .65*np.abs(np.sin(2*np.pi*5.2*t)))*np.minimum(t/.05, 1)*np.minimum((1.8-t)/.1, 1), 15.0, .08, .2)
    # transformation: rising strings into D major
    strings([43, 55, 59, 62], 14.2, 2.4, .07, 1.5)
    strings([45, 57, 61, 64, 69], 16.0, 2.2, .11, 1.4)
    strings([38, 50, 62, 66, 69, 74], 17.6, 3.6, .17, 1.3)
    for k, m in enumerate([62, 66, 69, 74, 78, 81, 86, 90]):
        piano(m, 17.0 + k*.2, .08 + k*.006)
    for k in range(24): bell(86 + [0, 4, 7, 12][k % 4], 17.2 + k*.07 + rng.random()*.03, .018, 1.4)
    t = times(.5); put(np.sin(2*np.pi*70*t)*np.exp(-t*9), 20.22, .4)      # the book shuts
    paper(19.3, .9, .18)
    t = times(1.2); put(hiss(1.2, 500, 6000)*(t/1.2)**3, 20.2, .09)
    # resolution
    for at, bass, mel in ((21.45, 43, [67, 71, 74]), (22.15, 45, [69, 73, 76]), (22.95, 38, [66, 69, 74, 78])):
        piano(bass, at, .17, 3.8); [piano(n, at + .05*j, .12, 3.5) for j, n in enumerate(mel)]
    strings([50, 57, 62, 66, 69], 21.0, 4.0, .12, .8)
    bell(86, 22.95, .09); piano(86, 23.7, .08, 2.5)

    # hall reverb
    n = int(2.2*SR); tail = np.exp(-np.arange(n)/SR*3.0)
    size = 1 << int(np.ceil(np.log2(len(mix) + n)))
    for c in range(2):
        ir = rng.standard_normal(n)*tail; ir /= np.sqrt((ir**2).sum())
        wet = np.fft.irfft(np.fft.rfft(mix[:, c], size)*np.fft.rfft(ir, size), size)[:len(mix)]
        mix[:, c] += wet*.28
    out = mix[:int(SR*DUR)]
    fade = np.minimum(1, (DUR - np.arange(len(out))/SR)/.8)[:, None]
    out = np.tanh(out/np.abs(out).max()*1.3)*.9*fade
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out*32767).astype(np.int16).tobytes())
