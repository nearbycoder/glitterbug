"""Records the characters with ElevenLabs, picks the best take of each line and gives every character their own sound.

  uv run python art/audio/voices.py check                             do the lines match the game's code?
  ELEVENLABS_API_KEY=... uv run python art/audio/voices.py record     record whatever is missing
  uv run --python 3.12 --with librosa --with soundfile --with scipy --with mlx-whisper python art/audio/voices.py mix

Takes are kept in build/voice. Finished lines go to game/Assets/Resources/Voice, named after the words they speak."""
import base64, glob, json, os, re, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lines import LINES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, OUT = f'{ROOT}/build/voice', f'{ROOT}/game/Assets/Resources/Voice'
SR = 44100
# ElevenLabs stock voices: Callum, Brian, Alice and Bill
VOICE = dict(mop='cgSgspJ2msm6clMCkdW9')   # ElevenLabs stock voice Jessica: bright and playful
TAKES = ((0.3, 1), (0.5, 2))     # how freely it is acted, and a seed


def line_id(text):
    """The same small hash as Voice.Id in the game."""
    h = 2166136261
    for c in text:
        if c.isalnum() and ord(c) < 128: h = ((h ^ ord(c.lower())) * 16777619) & 0xffffffff
    return f'{h:08x}'


def check():
    code = ''.join(open(f).read() for f in glob.glob(f'{ROOT}/game/Assets/Scripts/**/*.cs', recursive=True) if '/Dev/' not in f)
    known = {t for _, t, _ in LINES}
    bad = [f'not in the game: {t}' for t in known if '"' + t + '"' not in code]
    said = re.findall(r'Game\.Say\(\s*"([^"]+)"', code)
    bad += [f'never recorded: {t}' for t in said if t not in known and t == t.strip()]   # joined-up strings are spoken by blips
    print('\n'.join(bad) or f'{len(LINES)} lines, all matching')
    return not bad


def take(job):
    (who, text, say), (freedom, seed) = job
    f = f'{RAW}/{line_id(text)}_{seed}.mp3'
    if os.path.exists(f): return
    body = dict(text=say, model_id='eleven_v3', voice_settings=dict(stability=freedom, similarity_boost=.75), seed=seed)
    q = urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE[who]}?output_format=mp3_44100_128', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(q, timeout=300) as r: open(f, 'wb').write(r.read())
    except urllib.error.HTTPError as e: return f'{text[:40]}: {e.code} {e.read()[:200]}'


def mix(only):
    import difflib
    import librosa, mlx_whisper, numpy as np, soundfile as sf
    from scipy.signal import butter, fftconvolve, sosfilt
    os.makedirs(OUT, exist_ok=True)
    words = lambda s: re.sub(r'[^a-z ]', '', s.lower().replace('-', ' ')).split()
    band = lambda y, lo, hi: sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), y)
    speed = lambda y, k: librosa.resample(y, orig_sr=int(SR * k), target_sr=SR)      # slower is also deeper

    def room(y, seconds, amount, seed=1):
        n = int(SR * seconds); ir = np.random.default_rng(seed).standard_normal(n) * np.exp(-np.linspace(0, 6.5, n))
        ir = band(ir, 250, 5000); ir /= np.sqrt((ir ** 2).sum()); y = np.pad(y, (0, n))
        return y + fftconvolve(y, ir)[:len(y)] * amount

    def sound(who, y):
        y = speed(y, 1.06)
        comb = np.zeros(len(y) + 400); comb[:len(y)] = y
        for d, g in ((97, .28), (211, .16)): comb[d:d + len(y)] += y * g          # a hint of tin can
        y = band(comb, 140, 9000)
        return room(y, .35, .1)

    for who, text, _ in LINES:
        i = line_id(text)
        if only and i not in only and who not in only: continue
        best = None
        for f in sorted(glob.glob(f'{RAW}/{i}_*.mp3')):
            y = librosa.load(f, sr=SR)[0]; y = librosa.effects.trim(y, top_db=38)[0]
            heard = mlx_whisper.transcribe(f, path_or_hf_repo='mlx-community/whisper-small.en-mlx')['text']
            match = difflib.SequenceMatcher(None, words(text), words(heard)).ratio()
            f0, v, _ = librosa.pyin(librosa.resample(y, orig_sr=SR, target_sr=16000), fmin=60, fmax=500, sr=16000); f0 = f0[v]
            move = 0 if len(f0) < 5 else float(np.subtract(*np.percentile(12 * np.log2(f0), [92, 8])))
            pace = len(text) / (len(y) / SR)
            score = min(match, .93) * 10 + min(move, 14) * .12 - max(0, 8 - pace) * .25 - max(0, pace - 22) * .2
            if not best or score > best[0]: best = (score, match, move, len(y) / SR, heard.strip(), y, f[-5])
        if not best: print('no takes:', text); continue
        score, match, move, secs, heard, y, n = best
        y = y / (np.abs(y).max() + 1e-9) * .7; y = sound(who, y)
        loud = np.sqrt(np.convolve(y ** 2, np.ones(4410) / 4410, 'same')); rms = np.sqrt((y[loud > loud.max() * .2] ** 2).mean())
        y = y * (.13 / rms); y = np.where(np.abs(y) > .8, np.sign(y) * (.8 + .18 * np.tanh((np.abs(y) - .8) / .18)), y)
        k = int(SR * .02); y[-k:] *= np.linspace(1, 0, k)
        sf.write(f'{OUT}/{i}.ogg', y.astype('float32'), SR, format='OGG', subtype='VORBIS')
        print(f'{who:8s}{n} match {match:.2f} range {move:4.1f} {len(y) / SR:4.1f}s  {text[:46]:46s} | {heard if match < .97 else ""}', flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'check': sys.exit(not check())
    if sys.argv[1] == 'record':
        os.makedirs(RAW, exist_ok=True)
        with ThreadPoolExecutor(4) as e:
            for r in e.map(take, [(l, t) for l in LINES if not sys.argv[2:] or l[0] in sys.argv[2:] for t in TAKES]):
                if r: print(r, flush=True)
        print(len(os.listdir(RAW)), 'takes')
    if sys.argv[1] == 'mix': mix(sys.argv[2:])
