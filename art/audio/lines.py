"""Every line M.O.P. speaks, read straight out of the game's code so the recordings can never drift from the text.

A line is any plain string literal M.O.P. is handed: the jobs, events and chatter in Talk.cs, and Game.Say(...) calls anywhere.
Interpolated strings ($"...") change at runtime, so they are left to the little talking blips."""
import glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = f'{ROOT}/game/Assets/Scripts'
# how the button names read aloud
SPOKEN = {'[FIRE]': 'the sweep button', '[SIG]': 'the pack button', '[USE]': 'the use button', '[THROW]': 'the throw button',
          '[MAP]': 'the map button', '[MOVE]': 'the stick', '[LOOK]': 'the camera', '[JUMP]': 'jump', '[RUN]': 'run',
          '[SWAP]': 'swap', '[SHOP]': 'the locker button', '[JOURNAL]': 'the journal button', '[PAUSE]': 'pause'}
LIT = re.compile(r'(?<![$@\w])"((?:[^"\\]|\\.)*)"')


def sentence(s):
    return len(s) > 8 and ' ' in s and s[0].isupper() and re.search(r'[.!?]["\')]?$', s.strip()) and '{' not in s


def say_calls(code):
    out = []
    for m in re.finditer(r'Game\.Say\(', code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {'(': 1, ')': -1}.get(code[i], 0) if code[i] != '"' else 0
            if code[i] == '"':   # skip over a string so its brackets don't count
                j = i + 1
                while code[j] != '"' or code[j - 1] == '\\': j += 1
                i = j
            i += 1
        span = code[m.end():i - 1]
        out += [s for s in LIT.findall(span) if sentence(s)]
    return out


def collect():
    found = []
    for f in sorted(glob.glob(f'{SRC}/**/*.cs', recursive=True)):
        if '/Dev/' in f: continue
        code = open(f).read()
        found += say_calls(code)
        if f.endswith('Talk.cs'): found += [s for s in LIT.findall(code) if sentence(s)]
    seen, lines = set(), []
    for s in found:
        s = s.replace('\\"', '"')
        if s in seen: continue
        seen.add(s)
        say = s
        for k, v in SPOKEN.items(): say = say.replace(k, v)
        lines.append(('mop', s, say))
    return lines


LINES = collect()

if __name__ == '__main__':
    for who, t, say in LINES: print(f'{who}: {say}')
    print(len(LINES), 'lines,', sum(len(s) for _, _, s in LINES), 'characters')
