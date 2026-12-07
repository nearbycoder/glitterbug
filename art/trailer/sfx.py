"""The trailer's extra sound design (impacts, whooshes, risers, sparkles) from ElevenLabs. The game's own sounds come from the game.

  ELEVENLABS_API_KEY=... python3 art/trailer/sfx.py           all
  ELEVENLABS_API_KEY=... python3 art/trailer/sfx.py boom hit  some of them, again"""
import json, os, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'trailer', 'sfx')
SOUNDS = {
    'boom': ('huge deep cinematic movie trailer impact boom with a bright glittery shimmer on top, sub bass drop, long tail', 4.5),
    'hit': ('single tight punchy cinematic trailer hit, big drum layered with a sparkly chime, short', 1.6),
    'whoosh': ('fast airy sparkly cinematic whoosh transition passing by', 1.2),
    'riser': ('bright magical cinematic riser, shimmering sparkles building up, ending suddenly', 4),
    'scratch': ('vinyl record scratch stopping the music, comedic', 1),
    'sparkle': ('magical twinkling glitter sparkle chime, bright and cute', 2),
    'pop': ('balloon pop followed by a confetti cannon burst and party horn', 2),
    'crowd': ('huge cheering party crowd of cute aliens, whistles, party horns, fireworks in the distance', 6),
    'fireworks': ('colourful fireworks bursting high in the night sky, crackling, distant', 5),
    'title': ('massive cinematic title impact, deep boom with a sparkling glittery choir shimmer tail', 5),
}


def make(name):
    text, secs = SOUNDS[name]
    body = dict(text=text, duration_seconds=secs, prompt_influence=.5, model_id='eleven_text_to_sound_v2')
    q = urllib.request.Request('https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_128', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(q, timeout=300) as r: open(f'{OUT}/{name}.mp3', 'wb').write(r.read())
    except urllib.error.HTTPError as e:
        return f'{name}: {e.code} {e.read()[:200]}'


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(4) as e:
        for r in e.map(make, sys.argv[1:] or SOUNDS):
            if r: print(r)
    print(len(os.listdir(OUT)), 'sounds')
