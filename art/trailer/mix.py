# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "scipy", "soundfile", "pillow", "opencv-python-headless"]
# ///
"""Mixes the trailer's sound (ElevenLabs voices, music and impacts, plus the game's own sound) and joins it to the pictures.

  uv run art/trailer/mix.py draft
  uv run art/trailer/mix.py

Needs build/trailer/vo (voice.py), build/trailer/music (music.py), build/trailer/sfx (sfx.py) and the cut from edit.py."""
import os, re, subprocess, sys

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit

T, ROOT, B, DROP = edit.T, edit.ROOT, edit.B, edit.DROP
R = 48000
N = int((edit.END + .3) * R)
rng = np.random.default_rng(3)
time = np.arange(N) / R


def db(x): return 10 ** (x / 20)


def load(f, *filters):
    args = ['-af', ','.join(filters)] if filters else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, *args, '-ar', str(R), '-ac', '2', '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def cut(a, start, stop): return a[int(start * R):int(stop * R)]


def add(bus, a, t, gain=1, fade_in=.004, fade_out=.02):
    i = int(t * R)
    if i < 0: a, i = a[-i:], 0
    a = a[:max(0, N - i)].copy()
    n = len(a)
    if n < 10: return
    f, e = min(n // 2, int(fade_in * R)), min(n // 2, int(fade_out * R))
    a[:f] *= np.linspace(0, 1, f)[:, None]
    a[n - e:] *= np.linspace(1, 0, e)[:, None]
    bus[i:i + n] += a * gain


def loud(a):
    """How loud the loud parts are."""
    return np.percentile(np.sqrt(np.convolve((a ** 2).mean(1), np.ones(4800) / 4800, 'same')), 90) + 1e-6


def curve(points): return db(np.interp(time, [p[0] for p in points], [p[1] for p in points]))[:, None]


# ---------------- music: three takes of the same cue, cut together on the bar ----------------
# Every take is 117.45 bpm with the same shape: a quiet intro, drums from about 16 s, a breakdown from about 66 s.
t3, t4, t5 = (load(f'{T}/music/{k}.mp3') for k in (3, 4, 5))
bar4 = lambda k: 1.927 + edit.BAR * k   # take 4's bars
bar5 = lambda k: 1.393 + edit.BAR * k   # take 5's bars
music = np.zeros((N, 2), np.float32)
# wonder, until the record scratch
add(music, cut(t3, 0, 12.1), 0, fade_out=.06)
# the job: take 4's intro, lined up so that its drums come in on the drop
lag = DROP - bar4(7)
add(music, cut(t4, 15.4 - lag, bar4(21)), 15.4, fade_in=1.2, fade_out=.03)
# night: take 4's breakdown
add(music, cut(t4, bar4(31), bar4(38)), B(14), fade_in=.03, fade_out=.05)
# the party: four loud bars of take 5 into the title
add(music, cut(t5, bar5(28), bar5(32)), B(21), fade_in=.01, fade_out=.04)
# under the title and the price: take 5's breakdown, fading out before the tag
add(music, cut(t5, bar5(33), bar5(37)), B(25), db(-2), fade_in=.01, fade_out=1.6)
music *= curve([(0, -1), (12, -1), (15.4, -6), (24, -3), (28.9, -2), (DROP, 0), (57.5, 0), (B(14), -3), (B(21), 0), (99, 0)])

# ---------------- voices ----------------
voice = np.zeros((N, 2), np.float32)
room = rng.standard_normal((int(.9 * R), 2)) * np.exp(-np.arange(int(.9 * R)) / R * 6.5)[:, None]
room = sosfilt(butter(2, [300, 5200], 'band', fs=R, output='sos'), room, axis=0)
room /= np.sqrt((room ** 2).sum(0))
BROADCAST = ['highpass=f=62', 'equalizer=f=125:t=q:w=1:g=2.5', 'equalizer=f=320:t=q:w=1.2:g=-2', 'equalizer=f=3600:t=q:w=1:g=2.5',
             'acompressor=threshold=-22dB:ratio=3.2:attack=6:release=110:makeup=3']


def say(line, t, gain=0, wet=.1):
    v = load(f'{T}/vo/{line}.wav', *BROADCAST)
    v = v * (.2 / loud(v))
    add(voice, v, t, db(gain))
    add(voice, fftconvolve(v, room, axes=0)[:len(v) + R].astype(np.float32), t + .02, db(gain) * wet, fade_out=.4)


say('01', .8, 0, wet=.2)
say('02', 6.8, 0, wet=.18)
say('03', 12.5, .5, wet=.08)
say('04', 15.5, -.5)
say('05', 22.0, 0, wet=.12)
say('06', 29.1, 2.5, wet=.16)
say('12', 33.2, -.5)
say('07', 39.0, 2, wet=.14)
say('08', 46.3, 1.5, wet=.12)
say('09', 51.6, 1.5, wet=.12)
say('10', 57.9, 0, wet=.2)
say('11', 65.5, -1, wet=.1)
say('13', 72.1, 2, wet=.18)
say('14', 80.2, 4, wet=.3)
say('15', 82.55, 2, wet=.16)
say('16', 89.1, 0, wet=.06)

# ---------------- the game, from the list of sounds it made while it was filmed ----------------
game = np.zeros((N, 2), np.float32)
sounds = {}


def sound(name):
    if name not in sounds:
        f = f'{ROOT}/game/Assets/Resources/Audio/{name}.wav'
        sounds[name] = load(f) if os.path.exists(f) else np.zeros((10, 2), np.float32)
    return sounds[name]


def pitched(a, p): return a if abs(p - 1) < .01 else a[np.arange(0, len(a) - 1, p).astype(int)]


LOUD = dict(A_space=.3, B_descend=.5, Z_title=.4, Y_party=.6, X_clean=.4, U_confetti=.9, I_fire=1.3)
for (t, clip, skip, _), (after, *_) in zip(edit.CUTS, edit.CUTS[1:]):
    if not clip or not os.path.exists(f'{edit.SRC}/{clip}.txt'): continue
    gain, loops = LOUD.get(clip, 1), {}
    for line in open(f'{edit.SRC}/{clip}.txt'):
        at, name, v, p = line.split()
        at, v, p = float(at) - skip, float(v), float(p)
        if name[0] == '~': loops.setdefault(name[1:], []).append((at, v, p))
        elif -.3 < at < after - t - .02: add(game, pitched(sound(name), p), t + at, v * gain * .8, fade_out=.05)
    for name, marks in loops.items():
        n = int((after - t) * R)
        a = sound(name)
        if len(a) < 100: continue
        a = pitched(a, np.mean([m[2] for m in marks]))
        a = np.tile(a, (n // len(a) + 1, 1))[:n] * np.interp(np.arange(n) / R, [m[0] for m in marks], [m[1] for m in marks])[:, None].astype(np.float32)
        add(game, a, t, gain * .8, fade_in=.03, fade_out=.05)

# ---------------- impacts, whooshes and sparkles (ElevenLabs) ----------------
fx = np.zeros((N, 2), np.float32)


def sfx(name):
    if name not in sounds:
        a = load(f'{T}/sfx/{name}.mp3')
        sounds[name] = a * (.9 / np.abs(a).max())
    return sounds[name]


def hit(name, t, gain, start=0, stop=99, fade=.06, speed=1):
    a = sfx(name)
    if start == 0: a = a[max(0, np.argmax(np.abs(a).max(1) > .06) - 200):]  # so that it lands on time
    add(fx, pitched(cut(a, start, stop), speed), t, gain, fade_out=fade)


def lands(name, t, gain):
    """Peaks at this moment instead of starting there."""
    a = sfx(name)
    peak = int(np.argmax(np.convolve(np.abs(a).max(1), np.ones(2400) / 2400, 'same')))
    add(fx, a[:peak + int(.08 * R)], t - peak / R, gain, fade_in=.3, fade_out=.08)


hit('sparkle', .4, .25, fade=1)
hit('whoosh', 6.15, .22)
hit('sparkle', 9.6, .2, fade=1)
lands('scratch', 12.12, .7)
hit('hit', 15.3, .2)
hit('pop', 25.3, .12, 0, .5)
lands('riser', DROP, .5)
hit('boom', DROP, .9, fade=1.2)
hit('hit', DROP, .75)
for t in (30.14, 31.22): hit('hit', t, .6)
hit('boom', 31.72, .55, fade=1)
for t in (38.8, 40.75, 42.55): hit('whoosh', t, .3, speed=1.2)
for t in (40.95, 42.75): hit('hit', t, .45)
hit('whoosh', 46.0, .22)
hit('sparkle', 47.2, .25)
hit('sparkle', 48.05, .25)
hit('whoosh', 51.2, .2)
hit('sparkle', 54.6, .35, fade=.8)
hit('boom', B(14), .35, fade=1.5)
hit('whoosh', 60.5, .2)
hit('pop', 62.95, .35)
hit('fireworks', 65.6, .4, fade=1.2)
lands('riser', B(21), .55)
hit('boom', B(21), .8, fade=1.2)
hit('hit', B(21), .6)
hit('fireworks', 76.0, .45, fade=1)
hit('crowd', 77.4, .5, fade=2)
hit('title', B(25), 1.0, fade=2)
hit('boom', B(25), .6, fade=1.2)
hit('sparkle', 82.55, .3)
hit('sparkle', 89.6, .3, fade=1)

# ---------------- everything makes room for the voices ----------------
envelope = np.convolve(np.abs(voice).max(1), np.ones(int(.09 * R)) / int(.09 * R), 'same')
smooth = np.hanning(int(.16 * R))
talk = np.convolve(np.clip(envelope / .045, 0, 1), smooth / smooth.sum(), 'same')[:, None]
music *= db(-9 * talk)
game *= db(-8 * talk)
fx *= db(-9 * talk)
rest = music * .72 + game * .55 + fx * .4
out = voice + rest
out *= np.clip((edit.END - time) / .5, 0, 1)[:, None]
for name, bus in (('voice', voice), ('music', music), ('game', game), ('fx', fx)):
    print(f'{name:6}', ' '.join(f'{20 * np.log10(np.sqrt((bus[int(x * R):int((x + 4) * R)] ** 2).mean()) + 1e-6):4.0f}' for x in range(0, 92, 4)))
speaking = envelope > .03
for x in range(0, 92, 4):  # how far the voice stands above everything else, in dB
    a, b = int(x * R), int((x + 4) * R)
    if speaking[a:b].sum() > .4 * R: over = 20 * np.log10(np.sqrt((voice[a:b][speaking[a:b]] ** 2).mean() / ((rest[a:b][speaking[a:b]] ** 2).mean() + 1e-12))); print(f'{x}s {over:+.0f}', end='  ')
print()
raw = f'{T}/cut/raw.wav'
sf.write(raw, out, R, subtype='FLOAT')
heard = subprocess.run(['ffmpeg', '-i', raw, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
gain = -14 - float(re.findall(r'I: +(-?[\d.]+) LUFS', heard)[-1])
name = f'{T}/cut/{"draft" if edit.DRAFT else "full"}'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'volume={gain:.2f}dB,alimiter=limit=0.89:attack=4:release=80:level=0', f'{T}/cut/mix.wav'])
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{name}.mp4', '-i', f'{T}/cut/mix.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest',
                '-movflags', '+faststart', f'{T}/{"draft" if edit.DRAFT else "trailer"}.mp4'])
print('gain', round(gain, 1))
