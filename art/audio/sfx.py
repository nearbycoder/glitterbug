"""Records GLITTERBUG's sound effects with ElevenLabs.

  ELEVENLABS_API_KEY=... uv run --with numpy --with librosa --with soundfile --with scipy python art/audio/sfx.py            whatever is missing
  ELEVENLABS_API_KEY=... uv run --with numpy --with librosa --with soundfile --with scipy python art/audio/sfx.py slam siren  new takes of these

Each sound is: what to ask for, seconds to ask for, longest it may be in the game, loudness in dB, how many variations."""
import glob, json, os, sys, tempfile, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import librosa, numpy as np, soundfile as sf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'game', 'Assets', 'Resources', 'Audio')
SR = 44100
GAME = ', polished cute cartoon video game sound effect, soft and toylike, clean, close, no music, no voice'
JINGLE = ', short polished video game jingle, sparkly toy glockenspiel, kazoo and soft synth, bubbly party mood'
LOOPS = ('sweep_loop', 'jet_loop', 'wind_loop', 'drive_loop', 'amb_day')

SOUNDS = {
    # sweeping and jars
    'sweep_glitter': ('a stiff little brush sweeps a pile of fine glitter, quick bright gritty shhk with a tiny sparkle', .6, .3, -21, 4),
    'pack': ('glitter poured from a dustpan into a glass jar, then the lid screws shut with a squeaky twist', 1.2, 1.0, -17, 1),
    'full': ('a small bin is full, two soft plasticky boops going down', .7, .5, -19, 1),
    'swap': ('a plastic toy tool clicks into a holster, quick light rattle', .6, .3, -22, 1),
    'throw': ('a glass jar tossed through the air, quick soft whoosh', .6, .45, -19, 1),
    'lob': ('a little robot lobs a jar, springy boing and whoosh', .7, .5, -21, 1),
    'catch': ('a jar drops neatly into a padded metal hopper, soft clunk and glitter rattle', .8, .6, -18, 1),
    'jar_land': ('a glass jar lands on soft sand and rolls a little, gentle thunk', .6, .4, -19, 1),
    'swish': ('jar thrown perfectly into a cannon, basketball swish then a happy rising sparkle chime', 1.4, 1.2, -15, 1),
    'cannon': ('a big cartoon party cannon fires, deep fwoomp with a pop of confetti and a long glittery whoosh into the sky', 2.6, 2.4, -12, 2),
    'launch': ('a little toy rocket launches from a pad, fizzy ignition and rising whoosh', 2.2, 2.0, -16, 1),
    # the world
    'bloom': ('a patch of ground bursts into flowers, soft magical pop and a rising twinkly harp glissando', 1.6, 1.4, -16, 3),
    'bloom_far': ('distant soft magical pop with a faint twinkle', 1, .8, -26, 1),
    'pop': ('a balloon pops, cute and bright', .5, .35, -17, 1),
    'present': ('ribbon untied and a present opens, papery rustle and a delighted sparkle chime', 1.6, 1.4, -16, 1),
    'survey': ('a handheld scanner finishes scanning, rising beeps and a satisfied ding', 1.5, 1.3, -18, 1),
    'firework': ('a pastel firework bursts in the sky, soft boom and crackling glitter', 2.2, 2.0, -16, 3),
    'teleport': ('a cute teleporter zaps someone away, bubbly warble rising into a sparkle', 1.5, 1.3, -15, 1),
    'door': ('a rounded garage door rolls up, smooth plastic rumble', 1.4, 1.2, -19, 1),
    'summon': ('a little vehicle pops into existence, springy bloop and a sparkle', 1, .8, -17, 1),
    # building
    'build': ('a toy building assembles itself, quick ratchet clicks and a springy thunk with a sparkle', 1.4, 1.2, -15, 1),
    'unbuild': ('a toy building folds itself back into a box, reverse ratchet clicks and a soft pop', 1.2, 1, -17, 1),
    'pick': ('soft bubbly select blip', .5, .2, -22, 1),
    'unlock': ('something new unlocked, bright magical chime and a little padlock click', 1.4, 1.2, -16, 1),
    # moving
    'jump': ('a soft springy boing as a small character jumps', .5, .3, -23, 1),
    'land': ('soft squishy landing on sand, gentle thump', .5, .3, -22, 1),
    'step': ('single soft footstep on smooth dusty ground', .5, .2, -27, 4),
    'step_glitter': ('single footstep crunching into fine glitter, light gritty sparkle', .5, .22, -25, 4),
    # money and progress
    'cash': ('tiny bright cash register ching with a twinkle', .6, .4, -22, 3),
    'bounty': ('a cheerful coin payout, three bright coins and a sparkle', 1, .8, -18, 1),
    'buy': ('a cheerful toy cash register, ka-ching and a pleasing sparkle', 1.2, 1.1, -17, 1),
    'job': ('task complete, two happy rising notes' + JINGLE, 1.4, 1.3, -17, 1),
    'achieve': ('achievement unlocked, triumphant little fanfare with party horn' + JINGLE, 2.2, 2.1, -16, 1),
    'banner': ('big announcement whoosh with a shimmering cymbal swell', 1.6, 1.5, -18, 1),
    'fanfare': ('grand celebration fanfare, party horns and glockenspiel' + JINGLE, 3, 2.9, -14, 1),
    'mop_blip': ('a tiny friendly robot chirps a short burbly beep, like speaking', .5, .25, -24, 3),
    # menus
    'click': ('crisp small soft plastic button click', .5, .12, -21, 1),
    'hover': ('very soft tiny bubble tick, interface hover', .5, .07, -30, 1),
    'tick': ('tiny soft wooden tick', .5, .06, -26, 1),
    'open': ('a soft plastic panel pops open, gentle bloop', .6, .4, -21, 1),
    'close': ('a soft plastic panel closes, gentle bloop down', .6, .35, -21, 1),
    'nope': ('two low soft rubbery honks meaning no, gentle and cute', .6, .4, -20, 1),
    'map_open': ('zooming out to space, airy rising whoosh with a soft shimmer', 1.2, 1.1, -19, 1),
    'map_close': ('diving back down from space, airy falling whoosh', 1.2, 1.0, -19, 1),
    # loops
    'sweep_loop': ('continuous steady sweeping of fine glitter with a stiff brush, constant gentle gritty shushing, no start, no stop', 4, 4, -21, 1),
    'jet_loop': ('small cute jetpack thrust, steady soft rushing air with a fizzy hum', 4, 4, -20, 1),
    'wind_loop': ('steady gentle wind rushing past while falling, airy, constant', 4, 4, -24, 1),
    'drive_loop': ('a small cute electric buggy driving steadily with a soft whirring motor and rolling sweeper brushes', 4, 4, -21, 1),
    'amb_day': ('peaceful alien meadow ambience, soft breeze, faint distant tinkling chimes, gentle little bird-like chirps, calm', 14, 14, -33, 1),
}


def record(name, n):
    text, seconds, longest, db, _ = SOUNDS[name]
    loop = name in LOOPS
    body = dict(text=text + ('' if text.endswith(JINGLE) else GAME), duration_seconds=max(.5, seconds), prompt_influence=.5, model_id='eleven_text_to_sound_v2', loop=loop)
    q = urllib.request.Request('https://api.elevenlabs.io/v1/sound-generation', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with tempfile.NamedTemporaryFile(suffix='.mp3') as f, urllib.request.urlopen(q, timeout=300) as r:
            f.write(r.read()); f.flush()
            y = librosa.load(f.name, sr=SR)[0]
    except urllib.error.HTTPError as e: return f'{name}: {e.code} {e.read()[:200]}'
    if not loop:
        env = np.abs(y); y = y[max(0, int(np.argmax(env > env.max() * .07)) - 120):][:int(longest * SR)]
        env = np.abs(y); y = y[:len(y) - int(np.argmax(env[::-1] > env.max() * .006))]
        k = min(len(y) // 3, int(SR * .25)); y[-k:] *= np.linspace(1, 0, k) ** 1.6
    w = int(SR * .05); loud = np.sqrt(np.convolve(y ** 2, np.ones(w) / w, 'same').max()) + 1e-9
    y *= min(10 ** ((db + 5) / 20) / loud, .93 / (np.abs(y).max() + 1e-9))
    f = f'{OUT}/{name}{"" if n == 0 else f"_{n}"}.wav'
    sf.write(f, y, SR, subtype='PCM_16')
    return f'{os.path.basename(f)} {len(y) / SR:.2f}s'


if __name__ == '__main__':
    jobs = []
    for name in sys.argv[1:] or SOUNDS:
        have = glob.glob(f'{OUT}/{name}.wav') + glob.glob(f'{OUT}/{name}_[0-9].wav')
        if have and not sys.argv[1:]: continue
        for f in have: os.remove(f)
        n = SOUNDS[name][4]
        jobs += [(name, i) for i in (range(1, n + 1) if n > 1 else [0])]
    with ThreadPoolExecutor(4) as e:
        for r in e.map(lambda j: record(*j), jobs): print(r, flush=True)
