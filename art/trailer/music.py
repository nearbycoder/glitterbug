"""The trailer's score, composed by ElevenLabs Music in five acts that line up with the cut.

  ELEVENLABS_API_KEY=... python3 art/trailer/music.py 1 2      one take per seed -> build/trailer/music/<seed>.mp3"""
import json, os, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'build', 'trailer', 'music')
STYLE = ['instrumental movie trailer music', 'joyful space disco', 'funky bass', 'sparkly synth arpeggios', 'glockenspiel and celesta',
         'big punchy drums', 'brass stabs', 'polished modern trailer mix', '118 bpm', 'F major']
AVOID = ['vocals', 'lyrics', 'singing', 'spoken word', 'lo-fi', 'sad', 'dark', 'horror', 'dubstep', 'weak ending']
ACTS = [
    (12000, 'Wonder', 'a twinkling music box and celesta over a soft warm synth pad, starry and magical, slowly swelling with wonder', ['magical', 'gentle', 'slow build']),
    (17000, 'The Mess', 'record scratch stop, then sparse comic pizzicato strings, bouncy tuba and finger snaps, cheeky, last two seconds a quick riser', ['comic', 'sparse', 'playful']),
    (28000, 'The Drop', 'explosive drop into a space disco groove: four on the floor, slap bass, synth arpeggios, funky guitar, brass stabs, handclaps, joyful, ever bigger', ['explosive', 'high energy', 'joyful', 'danceable']),
    (15000, 'Night Lights', 'sudden hush, dreamy night-time groove with soft synth pads, a gentle glassy marimba melody and twinkling chimes, curious and magical, last three seconds a huge sparkling riser', ['dreamy', 'magical', 'building']),
    (16000, 'Mirror Ball Finale', 'massive drop, the disco groove returns with full orchestra, wordless synth choir, soaring trumpets, euphoric, one final giant hit then a shimmering tail', ['epic', 'euphoric', 'triumphant', 'hard stop ending']),
]


def record(seed):
    body = dict(model_id='music_v2_5', seed=seed, composition_plan=dict(chunks=[
        dict(text='[%s] {instrumental, %s}' % (n, t), duration_ms=ms, positive_styles=STYLE + s, negative_styles=AVOID) for ms, n, t, s in ACTS]))
    q = urllib.request.Request('https://api.elevenlabs.io/v1/music?output_format=mp3_48000_192', json.dumps(body).encode(),
                               {'xi-api-key': os.environ['ELEVENLABS_API_KEY'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(q, timeout=900) as r: data = r.read()
    except urllib.error.HTTPError as e:
        return f'{seed}: {e.code} {e.read()[:500]}'
    open(f'{OUT}/{seed}.mp3', 'wb').write(data)
    return f'{seed}: {len(data) // 1024} KB'


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(2) as e:
        for r in e.map(record, map(int, sys.argv[1:] or ['1'])): print(r, flush=True)
