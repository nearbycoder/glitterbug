<p align="center">
  <a href="https://nearbycoder.github.io/glitterbug/"><img src="site/img/card.jpg" alt="GLITTERBUG: a tiny planet, a big party, a lot of glitter" width="900"></a>
</p>

<p align="center">
  <a href="https://nearbycoder.github.io/glitterbug/play/"><b>▶ Play free in your browser</b></a> ·
  <a href="https://github.com/nearbycoder/glitterbug/releases/latest"><b>Download for Mac, Windows, Linux &amp; Android</b></a> ·
  <a href="https://nearbycoder.github.io/glitterbug/">Website</a>
</p>

The universe turned 13.8 billion and threw its birthday party on **Pompom**, a tiny pastel planet. The guests have gone. The glitter
has not. You're a Temporary Glitter Remediation Technician for TidyCorp Galactic Janitorial, and your supervisor, a cheerful floating
robot called **M.O.P.**, has handed you a toothbrush. **GLITTERBUG** is a free, first-person cozy cleaning game: sweep every plot,
pack the glitter into jars, fire it at the Party Planet for cash, and build your way up to robot swarms and six-wheeled vacuums until
the whole planet shines. No ads, no in-app purchases, no tracking.

<p align="center">
  <img src="site/img/shots/late_net-sm.webp" width="32%" alt="A robot network at Base">
  <img src="site/img/shots/w_mb_sweep-sm.webp" width="32%" alt="Sweeping with the Mega Broom">
  <img src="site/img/shots/late_night-sm.webp" width="32%" alt="Night on Pompom">
</p>

## Trailer

**[Watch the trailer](https://nearbycoder.github.io/glitterbug/#trailer)** (95 s, also attached to every
[release](https://github.com/nearbycoder/glitterbug/releases/latest) as `trailer.mp4`).

## Features

- **Sweep a whole planet.** 10,242 hex plots, about 940 m round. Each one blooms with flowers when it's clean.
- **Tools and rides.** Toothbrush → Scrub Brush → brooms → Glitter Vac, then the Puff Scooter, Hoovercraft and Big Bertha.
- **Robots and networks.** Bunbots, Glitterbugs, Sunflowers, Bulbs, Sifters (sequins, ×3) and Fusers (disco gems, ×7).
  Buildings on neighbouring plots join up by themselves: no conveyors, nothing facing the wrong way.
- **Things to find.** 120 lost balloon bunches with guest cards, 24 party wrecks, and 30 medals.
- **Day and night.** Pompom spins every 8 minutes, and the glitter on the night side glows.
- **An ending worth the shift**, then Encore mode. About 3 hours to 100%, or 4 at a relaxed pace.

## Controls

| Action | Keyboard & mouse | Controller |
| --- | --- | --- |
| Move, jump, run | WASD, Space, Shift | Left stick, A, click stick |
| Sweep / place / drive | Left mouse | RT |
| Pack jar / rotate build | Right mouse | LT |
| Use / deliver / talk | E | X |
| Throw jar | F | B |
| Switch tool | 1–8, wheel | LB / RB |
| Supply Locker | Tab | Y |
| Map · Journal · Pause | M · J · Esc | View · D-pad up · Menu |

Touch: left thumb walks, right thumb looks, the buttons sit under your right thumb, and anything that glows can be tapped.

## Building from source

- **Game:** open `game/` in **Unity 6000.3.29f1** (URP 17.3). *Glitterbug → Build Game Scene* rebuilds the scene from code, and
  *Glitterbug → Build → Mac / Windows / Linux / Web* makes a build in `Builds/`. From the command line:
  `Unity -batchmode -quit -projectPath game -executeMethod GB.EditorTools.Builder.Mac` (or `Windows`, `Linux`, `Web`).
- **Models:** every model is made by a script for **Blender 5.3**: `blender -b --factory-startup -P art/blender/<file>.py`.
  They export FBX straight into `game/Assets/Art/Models/`. See `art/blender/BRIEF.md`.
- **Economy:** `tools/sim` plays the whole game offline to check the pacing: `cd tools/sim && uv run run.py --seeds 5`.
  Findings are in `tools/sim/REPORT.md`.
- **Play-testing:** run a built game with `-playtest <dir> [minutes]` and a bot plays it silently on a throwaway save, writing
  `events.log`, `problems.log`, `timeline.tsv`, screenshots and `summary.txt` to `<dir>`. `-posetest <dir>` photographs the
  tools, arms and menus. Keep the window visible and the Mac awake (`caffeinate -di`) or the game pauses.
- **Audio:** `art/audio/` records voices, sound effects and music with ElevenLabs (needs `ELEVENLABS_API_KEY`). The music is not in
  the repository (`game/Assets/Score/` is ignored), so a fresh clone builds without a soundtrack.
- **Trailer:** `art/trailer/` makes the trailer end to end. `Film.cs` (in `Assets/Scripts/Dev`) films 26 shots inside the running
  game with real motion blur and a log of the game's sounds; `voice.py`, `music.py` and `sfx.py` record the narrator, M.O.P., a
  party guest, the score and the impacts with ElevenLabs (several takes each, the best picked with Whisper); `edit.py` cuts the
  pictures and lettering to the bar of the music and `mix.py` mixes it all to -14 LUFS.
- **Website:** `site/` is plain HTML, CSS and JS. `uv run art/site/media.py` remakes its images, fonts and icons from `art/shots/`.

### Releases (GitHub Actions)

`.github/workflows/build.yml` builds Mac, Windows, Linux, Web and Android with GameCI when you push a `v*` tag and puts them in a draft
release. It needs the repository secrets `UNITY_LICENSE`, `UNITY_EMAIL` and `UNITY_PASSWORD`
([how to get them](https://game.ci/docs/github/activation)). Publishing the release runs `.github/workflows/site.yml`, which
deploys `site/` to GitHub Pages with the web build in `play/` and `trailer.mp4` from the release.

### Sign the Mac version

Macs only open downloaded apps without a fuss when they are signed with a Developer ID and notarized by Apple. You need a
**Developer ID Application** certificate, Xcode 26 or later (for the macOS 26 app icon) and [uv](https://docs.astral.sh/uv/). Build the app (or
extract `Glitterbug-Mac-unsigned.tar` from the draft release), then run:

```sh
export MAC_SIGN_IDENTITY='Developer ID Application: Your Name (TEAMID)'
bash macos/release.sh Builds/Glitterbug.app build/release --keychain-profile YOUR_PROFILE
```

It signs every piece of native code from the inside out with the hardened runtime, has Apple notarize the app, then builds
**Glitterbug-Mac.dmg**, the drag-to-install window (Pompom as a mirror ball, and a neon sign pointing at Applications), and
notarizes that too. `--keychain-profile` is the Apple sign-in you saved with `xcrun notarytool store-credentials`. The window's
backdrop is rendered by `art/installer/disco.py` and the app icon by `art/installer/icon.py` (both Blender 5.3 with Cycles; the icon reuses the backdrop's mirror ball).

### Android

`GB.EditorTools.Builder.Android` makes `Builds/Android/Glitterbug.apk` (64-bit ARM, Android 7.1 or later) for sideloading. Unity's
Android module brings its own SDK, NDK and JDK. Phones only install an update over an old copy when both are signed with the same
key, so sign every release with the same keystore and keep it backed up:

```sh
GB_KEYSTORE=/path/to/glitterbug.keystore GB_KEYSTORE_PASS=... GB_BUILD=2 \
  Unity -batchmode -nographics -quit -projectPath game -buildTarget Android -executeMethod GB.EditorTools.Builder.Android
```

`GB_BUILD` is the version code: raise it for every APK you publish. In GitHub Actions, add the keystore as the secrets
`ANDROID_KEYSTORE_BASE64` (`base64 -i glitterbug.keystore`) and `ANDROID_KEYSTORE_PASS`; without them the APK is signed with a
throwaway debug key that can't update the one people already have. The launcher icons come from `art/android/icons.py`.

## Project layout

```
game/              Unity project: Assets/Scripts (Core, Player, World, UI, Audio, Dev), Assets/Editor (scene + build)
art/blender/       Blender scripts that make every model
art/audio/         voice, sound effect and music recording scripts
art/trailer/       the trailer: ElevenLabs voice, music and effects, the edit and the mix
art/installer/     Blender renders for the Mac installer window and the app icon
macos/             Mac signing, notarizing, the .dmg installer and the macOS 26 icon (Glitterbug.icon)
art/android/       the Android launcher icons
art/ui/            icon and button generators
art/shots/         screenshots from the game's screenshot tour
art/site/media.py  makes the website's images, fonts and icon sprite
tools/sim/         offline economy and pacing simulator
site/              the website (GitHub Pages)
docs/DESIGN.md     the game design
```

## Credits and licences

Made by nearbycoder with Unity and Blender. Voices, sound effects and music made with ElevenLabs.
Icons: [Phosphor](https://phosphoricons.com) (MIT, `docs/licenses/Phosphor-MIT.txt`).
Fonts: [Fredoka](https://github.com/hafontia/Fredoka-One) and [Nunito](https://github.com/googlefonts/nunito)
(SIL Open Font License 1.1, `docs/licenses/`).

The code and art in this repository are under the [MIT licence](LICENSE).
