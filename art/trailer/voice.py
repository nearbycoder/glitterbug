# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "scipy", "soundfile", "librosa", "mlx-whisper"]
# ///
"""The trailer's voices, recorded with ElevenLabs: several takes of every line, then the best take of each is picked.

  ELEVENLABS_API_KEY=... uv run art/trailer/voice.py record          all lines (skips takes already on disk)
  ELEVENLABS_API_KEY=... uv run art/trailer/voice.py record 05 12    some of them
  uv run art/trailer/voice.py pick                                    choose takes -> build/trailer/vo/NN.wav

M.O.P. gets the same tin-can robot treatment as in the game (art/audio/voices.py)."""
import base64, difflib, glob, json, os, re, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = os.path.join(ROOT, 'build', 'trailer')
TAKES, VO = f'{T}/takes', f'{T}/vo'
NARRATOR, MOP, GUEST = '2cW6cjkWenOhW7QrnJbJ', 'cgSgspJ2msm6clMCkdW9', 'FGY2WhTYpPnrIDTdsKH5'
TRAILER = '[epic movie trailer voice]'
LINES = {
    # act 1: wonder
    '01': (NARRATOR, f'{TRAILER} [warm, awestruck] Last night... the universe threw itself a birthday party.', 'Last night the universe threw itself a birthday party.'),
    '02': (NARRATOR, f'{TRAILER} [hushed, smiling] On the tiniest planet... in the whole galaxy.', 'On the tiniest planet in the whole galaxy.'),
    # act 2: the mess
    '03': (NARRATOR, f'{TRAILER} [deadpan, comic timing] Then... everybody went home.', 'Then everybody went home.'),
    '04': (MOP, '[cheerful, a little frazzled] Welcome to Pompom, Technician! The universe had its birthday party here... and now look at it.',
           'Welcome to Pompom, Technician! The universe had its birthday party here, and now look at it.'),
    '05': (NARRATOR, f'{TRAILER} [dry, comic] TidyCorp has sent its very finest. [short pause] Well. It sent you. And a toothbrush.',
           'TidyCorp has sent its very finest. Well. It sent you. And a toothbrush.'),
    # act 3: the drop
    '06': (NARRATOR, f'{TRAILER} [shouting with explosive excitement] SWEEP IT! PACK IT! FIRE IT!', 'Sweep it! Pack it! Fire it!'),
    '07': (NARRATOR, f'{TRAILER} [excited, building] From toothbrush... to MEGA BROOM... to your very own HOOVERCRAFT!',
           'From toothbrush to mega broom to your very own hovercraft!'),
    '08': (NARRATOR, f'{TRAILER} [thrilled] Build an army of Bunbots and Glitterbugs... and let them clean while you cruise!',
           'Build an army of Bunbots and Glitterbugs and let them clean while you cruise!'),
    '09': (NARRATOR, f'{TRAILER} [gleeful] Turn glitter into sequins... and sequins into DISCO GEMS!', 'Turn glitter into sequins and sequins into disco gems!'),
    # act 4: the night
    '10': (NARRATOR, f'{TRAILER} [mysterious, inviting] Hunt down a hundred and twenty lost balloons... twenty-four party wrecks... and the strangest guests in the galaxy.',
           'Hunt down a hundred and twenty lost balloons, twenty-four party wrecks, and the strangest guests in the galaxy.'),
    '11': (GUEST, '[giggly, breathless, a little tipsy] Is the party still going? I brought confetti. So much confetti.',
           'Is the party still going? I brought confetti. So much confetti.'),
    '12': (MOP, '[proud, delighted] Lovely work. Look at that clean stripe. Beautiful.', 'Lovely work. Look at that clean stripe. Beautiful.'),
    # act 5: the finale
    '13': (NARRATOR, f'{TRAILER} [building to a shout] Clean every last speck... and Pompom becomes the biggest party... in the UNIVERSE!',
           'Clean every last speck and Pompom becomes the biggest party in the universe!'),
    '14': (NARRATOR, f'{TRAILER} [booming, triumphant, huge title reveal] GLITTERBUG!', 'Glitterbug!'),
    '15': (NARRATOR, f'{TRAILER} [excited, joyful, inviting] Free for everyone. Play it in your browser... right now!', 'Free for everyone. Play it in your browser right now!'),
    '16': (MOP, '[sweet, then suddenly stern] Technician? [pause] Your toothbrush is not a bucket.', 'Technician? Your toothbrush is not a bucket.'),
}
SEEDS = [(0.0, 1), (0.0, 2), (0.5, 3), (0.5, 4)]


def take(job):
    k, (stability, seed) = job
    voice, text, _ = LINES[k]
    f = f'{TAKES}/{k}_{seed}.mp3'
    if os.path.exists(f): return
    body = dict(text=text, model_id='eleven_v3', voice_settings=dict(stability=stability, similarity_boost=.75), seed=seed)
    q = urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(q, timeout=300) as r: open(f, 'wb').write(r.read())
    except urllib.error.HTTPError as e:
        return f'{k}: {e.code} {e.read()[:200]}'


def pick(only):
    import librosa, mlx_whisper, numpy as np, soundfile as sf
    from scipy.signal import butter, fftconvolve, sosfilt
    SR = 48000
    os.makedirs(VO, exist_ok=True)
    words = lambda s: re.sub(r'[^a-z ]', '', s.lower().replace('-', ' ')).split()
    band = lambda y, lo, hi: sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), y)

    def room(y, seconds, amount, seed=1):
        n = int(SR * seconds); ir = np.random.default_rng(seed).standard_normal(n) * np.exp(-np.linspace(0, 6.5, n))
        ir = band(ir, 250, 5000); ir /= np.sqrt((ir ** 2).sum()); y = np.pad(y, (0, n))
        return y + fftconvolve(y, ir)[:len(y)] * amount

    def robot(y):
        y = librosa.resample(y, orig_sr=int(SR * 1.06), target_sr=SR)
        comb = np.zeros(len(y) + 400); comb[:len(y)] = y
        for d, g in ((97, .28), (211, .16)): comb[d:d + len(y)] += y * g
        return room(band(comb, 140, 9000), .35, .1)

    report = {}
    for k, (voice, _, said) in LINES.items():
        if only and k not in only: continue
        best = None
        for f in sorted(glob.glob(f'{TAKES}/{k}_*.mp3')):
            y = librosa.load(f, sr=SR)[0]; y = librosa.effects.trim(y, top_db=40)[0]
            heard = mlx_whisper.transcribe(f, path_or_hf_repo='mlx-community/whisper-small.en-mlx')['text']
            match = difflib.SequenceMatcher(None, words(said), words(heard)).ratio()
            f0, v, _ = librosa.pyin(librosa.resample(y, orig_sr=SR, target_sr=16000), fmin=60, fmax=500, sr=16000); f0 = f0[v]
            move = 0 if len(f0) < 5 else float(np.subtract(*np.percentile(12 * np.log2(f0), [92, 8])))
            loud = float(np.percentile(np.abs(y), 99))
            # word-perfect first, then lively delivery
            score = min(match, .95) * 10 + min(move, 16) * .15 + loud * .5
            if not best or score > best[0]: best = (score, match, move, len(y) / SR, heard.strip(), y, os.path.basename(f))
        if not best: print('no takes:', k); continue
        score, match, move, secs, heard, y, name = best
        y = y / (np.abs(y).max() + 1e-9) * .8
        if voice == MOP: y = robot(y)
        k2 = int(SR * .015); y[-k2:] *= np.linspace(1, 0, k2)
        sf.write(f'{VO}/{k}.wav', y.astype('float32'), SR)
        report[k] = dict(take=name, secs=round(len(y) / SR, 2), match=round(match, 2))
        print(f'{k} {name:10s} match {match:.2f} range {move:4.1f} {len(y) / SR:4.1f}s | {heard}', flush=True)
    old = json.load(open(f'{VO}/takes.json')) if os.path.exists(f'{VO}/takes.json') else {}
    old.update(report)
    json.dump(old, open(f'{VO}/takes.json', 'w'), indent=1)


if __name__ == '__main__':
    if sys.argv[1] == 'record':
        os.makedirs(TAKES, exist_ok=True)
        keys = sys.argv[2:] or list(LINES)
        with ThreadPoolExecutor(4) as e:
            for r in e.map(take, [(k, s) for k in keys for s in SEEDS]):
                if r: print(r, flush=True)
        print(len(os.listdir(TAKES)), 'takes')
    if sys.argv[1] == 'pick': pick(sys.argv[2:])
