"""Records the soundtrack with ElevenLabs Music and cuts each track into a seamless loop.

  ELEVENLABS_API_KEY=... uv run --with numpy --with librosa --with soundfile python art/audio/score.py record vault temple
  uv run --with numpy --with librosa --with soundfile python art/audio/score.py loop

Takes are kept in build/score. The loops go to game/Assets/Score, which is not in the repository: ElevenLabs allows its music
in the game, but not as files for other people to reuse. Without them the game is quiet between sound effects."""
import glob, json, os, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, OUT = os.path.join(ROOT, 'build', 'score'), os.path.join(ROOT, 'game', 'Assets', 'Score', 'Resources', 'Audio')
SR = 44100
STYLE = ['instrumental video game background music', 'cosy whimsical space-age toy box', 'memorable hummable melody', 'warm soft mix',
         'steady tempo throughout', 'leaves space for sound effects']
AVOID = ['vocals', 'lyrics', 'singing', 'spoken word', 'fade out', 'tempo changes', 'harsh', 'distorted guitar', 'dubstep', 'sad', 'scary']
# name: (styles for the whole track, then what each part does)
TRACKS = {
    'menu': (['F major', '96 bpm', 'dreamy and inviting', 'celesta', 'soft synth pads', 'glockenspiel', 'warm bass', 'light brushed drums'], [
        'twinkling celesta states a gentle dreamy theme over soft synth pads',
        'glockenspiel and warm bass carry the theme, light brushed drums join',
        'floating interlude, pads and celesta arpeggios like stars',
        'the gentle dreamy celesta theme returns exactly as at the start']),
    'day': (['C major', '110 bpm', 'bouncy cheerful sunny work music', 'marimba', 'ukulele', 'pizzicato strings', 'toy piano', 'claps', 'bass'], [
        'bouncy marimba and ukulele groove with a cheerful whistled-sounding toy piano melody',
        'pizzicato strings and claps answer the melody, the groove builds playfully',
        'lighter section, ukulele and marimba trade little phrases',
        'the bouncy marimba groove and cheerful melody return exactly as at the start, same groove']),
    'night': (['A minor', '84 bpm', 'calm glowing night lullaby', 'electric piano', 'music box', 'soft synth bass', 'gentle shakers', 'vibraphone'], [
        'soft electric piano chords and a music box melody, gently glowing',
        'vibraphone takes the melody, gentle shakers and soft synth bass',
        'sparse dreamy section, music box and pads, very calm',
        'the electric piano chords and music box melody return exactly as at the start, same calm pulse']),
    'finale': (['D major', '118 bpm', 'triumphant joyful party celebration', 'full orchestra', 'party horns', 'glockenspiel', 'disco drums', 'choir pads'], [
        'shimmering hopeful strings and glockenspiel introduce the main theme, then drums kick in',
        'full orchestra and disco drums play the theme, joyful and huge',
        'tender strings and music box remember the theme, grateful and warm',
        'everything returns with the main theme, joyful and driving']),
}


def record(name, seed):
    styles, parts = TRACKS[name]
    body = dict(model_id='music_v2_5', seed=seed, composition_plan=dict(chunks=[
        dict(text='[%s] {instrumental, %s}' % (n, p), duration_ms=36000, positive_styles=STYLE + styles, negative_styles=AVOID)
        for n, p in zip(('Theme', 'Variation', 'Interlude', 'Theme Return'), parts)]))
    q = urllib.request.Request('https://api.elevenlabs.io/v1/music?output_format=mp3_48000_192', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(q, timeout=600) as r: data = r.read()
    except urllib.error.HTTPError as e:
        return f'{name} {seed}: {e.code} {e.read()[:500]}'
    open(f'{RAW}/{name}_{seed}.mp3', 'wb').write(data)
    return f'{name} {seed}: {len(data) // 1024} KB'


def loop(path):
    """Find two moments, far apart, that sound the same for a few seconds either side, and join the second to the first."""
    import librosa, numpy as np, soundfile as sf
    y = librosa.load(path, sr=SR, mono=False)[0]; m = y.mean(0); hop = 512; fps = SR / hop
    f = np.vstack([librosa.util.normalize(librosa.feature.chroma_cqt(y=m, sr=SR, hop_length=hop), axis=0) * 1.5,
                   librosa.util.normalize(librosa.power_to_db(librosa.feature.melspectrogram(y=m, sr=SR, hop_length=hop, n_mels=40)) + 80, axis=0)])
    f = (f - f.mean(1, keepdims=True)); f /= np.linalg.norm(f, axis=0) + 1e-9
    tempo, beats = librosa.beat.beat_track(y=m, sr=SR, hop_length=hop); n = f.shape[1]
    back, fwd = int(2.5 * fps), int(5 * fps); fade = int(1.2 * SR); best = []
    for a in beats[(beats > back) & (beats < n * .3)]:
        for b in beats[(beats > n * .62) & (beats < n - fwd)]:
            s = (f[:, a - back:a + fwd] * f[:, b - back:b + fwd]).sum(0).mean()
            best.append((s + .5 * min(0, (b - a) / fps - 105) / 105, s, a, b))   # shorter than 105 seconds gets repetitive
    _, s, a, b = max(best); a, b = int(a * hop), int(b * hop)
    w = int(.4 * SR); k = int(.04 * SR); ref = m[a - w:a + w]                      # line the two up to the sample
    c = [np.dot(ref, m[b + d - w:b + d + w]) / (np.linalg.norm(ref) * np.linalg.norm(m[b + d - w:b + d + w]) + 1e-9) for d in range(-k, k, 2)]
    b += int(np.argmax(c)) * 2 - k
    out = y[:, a:b].copy(); t = np.linspace(0, 1, fade)
    out[:, -fade:] = out[:, -fade:] * np.cos(t * np.pi / 2) + y[:, a - fade:a] * np.sin(t * np.pi / 2)
    rms = np.sqrt((out ** 2).mean()); out *= min(.1 / rms, .95 / np.abs(out).max())
    name = os.path.basename(path)[:-4].split('_')[0]
    if name == 'finale':   # the ending keeps its slow opening and plays once
        out = librosa.effects.trim(y, top_db=45)[0]; out *= min(.1 / np.sqrt((out ** 2).mean()), .95 / np.abs(out).max()); out[:, -3 * SR:] *= np.linspace(1, 0, 3 * SR)
    os.makedirs(OUT, exist_ok=True); sf.write(f'{OUT}/music_{name}.wav', out.T, SR, subtype='PCM_16')
    return f'{name}: {float(np.atleast_1d(tempo)[0]):.0f} bpm, loops {a / SR:.1f}s to {b / SR:.1f}s ({(b - a) / SR:.0f}s), match {s:.2f}, wave {max(c):.2f}'


if __name__ == '__main__':
    os.makedirs(RAW, exist_ok=True)
    if sys.argv[1] == 'record':
        seed = int(os.environ.get('SEED', 1))
        with ThreadPoolExecutor(2) as e:
            for r in e.map(lambda n: record(n, seed), sys.argv[2:] or TRACKS): print(r, flush=True)
    else:
        for n in sys.argv[2:] or TRACKS:   # a take such as farm_2, or the newest take of a track
            takes = sorted(glob.glob(f'{RAW}/{n}.mp3') or glob.glob(f'{RAW}/{n}_*.mp3'), key=os.path.getmtime)
            print(loop(takes[-1]), flush=True)
