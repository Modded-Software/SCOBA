# SCRIPT-INTRO-VIDEO: Scenario of the Rendered Intro Video

**Date:** 2026-11-30
**Operator:** the video is a promo cut, separate from the in-game intro loop
([SCRIPT-INTRO](SCRIPT-INTRO.md) owns the loop).
**Project:** `../FilmCraft/scoba-intro/scoba_intro.fcproj` (FilmCraft 0.21.0),
2560x1440, 60 fps, 136 s. It carries the scenario below. `build.jsonl`
beside it rebuilds it.
**Output:** `$HOME/scoba_intro.mp4`, 2560x1440, 60 fps, AV1 21 Mbps,
AAC 320 kbps, 126 s. It is still the 2026-11-28 render (section 5). It does
not have the 2026-11-30 changes.

## 1. Sources

| Asset | Path | Notes |
| --- | --- | --- |
| Intro raw | `/mnt/ws-fast/videos/scoba_intro_raw_new_2.mp4` | 1440p60, 111.55 s; used 0:00-1:45; peaks at 0 dBFS around 0:43-0:47 |
| Theme | `res/audio/SCOBA_IntroTheme.wav` | 48 kHz stereo, mixed under the raw audio |
| Gameplay cut | `/mnt/ws-fast/videos/scoba_gameplay_2.mp4` | 4:16-4:26 (256-266 s), own audio |
| Explosion | game file `sounds/terran/sharedeffects/explosions/terran_explosionlarge1.wav` | 4.31 s; 48 kHz stereo copy in `scoba-intro/sfx/` |
| Gameplay tail | `scoba-intro/sfx/gameplay_tail_pad6s.wav` | audio of 265-266 s of the gameplay source plus 5 s of silence for the reverb tail; 48 kHz stereo |
| Zergling death | game file `sounds/zerg/zergling/zergling_death3.wav` | 1.63 s, padded to 10 s for the reverb tail; copy in `scoba-intro/sfx/` |
| Not used | game file `sounds/zerg/zergling/zergling_death0.wav` | padded copy in `scoba-intro/sfx/`, still in the project bin; the operator removed its clip (2026-11-30 15:43) |
| Title font | `~/Downloads/starcraft.zip` → `Starcraft Normal.ttf` | white, bold via 5 px white border |
| Subtitle font | `~/Downloads/eurostile.zip` → `EuroStyle Normal.ttf` | all caps, no border |

The game sounds are extracted with `make game-res ARGS="extract <name>"`.

## 2. Timeline

| Time | Picture | Sound |
| --- | --- | --- |
| 0:00-0:06 | black | theme + raw audio from 0:00 |
| 0:06-0:12 | fade in from black | mix |
| 0:12-1:40 | intro shots, raw pace | mix |
| 1:40-1:45 | fade out to black | raw audio fades out to silence; theme plays on |
| 1:45-1:46 | SCOBA fades in (1 s), title font 347 px, centred | theme only |
| 1:46-1:48 | SCOBA holds alone (2 s) | theme only |
| 1:48-1:51 | subtitle fades in (3 s): STARCRAFT ONLINE BATTLE ARENA, Eurostyle 104.5 px, left edge at x=530, 180 px below mid | music fade-out starts, 8 s total |
| 1:51-1:56 | SCOBA + subtitle hold | music fade-out ends at 1:56 |
| 1:56-2:05 | gameplay cut 4:16-4:26 from scoba_gameplay_2 | gameplay audio +12 dB; explosion at 1:56 and again at 2:03.75, each -6 dB |
| 2:05-2:06 | gameplay cut, last second | gameplay audio through the reverb, fading out from 2:05 |
| 2:06-2:11 | plain black, no title | zergling death at 2:06 with growing reverb; gameplay reverb tail fades to silence |
| 2:11-2:16 | plain black | death reverb fades to silence |

Rules the operator set (2026-11-28):

- the SCOBA title fades in, never pops; it lingers 2 s alone before the
  subtitle starts;
- the subtitle fades in over 3 s and the music fades out over the whole
  subtitle window, 8 s;
- the subtitle is Eurostyle, all caps;
- the THIS DECEMBER card was removed; the end is plain black;
- the music fade must run to silence;
- the gameplay cut is 4:16-4:26 of `scoba_gameplay_2.mp4`, appended after
  the titles, with its own audio.

Rules the operator set (2026-11-30):

- the intro raw is `scoba_intro_raw_new_2.mp4`;
- the intro plays 5 s longer before the fade-out to the title: the cut is
  at 1:45 (before: 1:40). Everything after it moves 5 s later;
- the intro scene audio fades out before the SCOBA title appears. It fades
  with the picture, 1:40-1:45. Before, it ran under the titles;
- an explosion from the game files plays at the start of the gameplay cut;
- a zergling death from the game files plays exactly on the cut to black.
  It lasts 10 s with a reverb that grows in strength, and fades out. The
  operator removed the second, overlaid death (`zergling_death0`) in
  FilmCraft (saved 15:43);
- the final black is 10 s (before: 5 s). The video is 136 s;
- the gameplay cut audio is 50 % louder: x1.33 x1.5 = x1.995 (+6.0 dB).
  The operator added +6 dB of clip volume in FilmCraft (saved 15:43):
  +12 dB in total;
- the subtitle is 104.5 px with its left edge at x=530 (set by the
  operator in FilmCraft, saved 15:43; before: 100 px, 24 px left of
  centre);
- the last second of the gameplay audio has the same reverb as the death,
  so it fades out into the distance after the cut to black;
- the gameplay tail clip fades out as well. The fade runs over the whole
  clip, 2:05-2:11;
- a second explosion plays at 2:03.75, -6 dB (placed by the operator in
  FilmCraft on the Theme track, saved 15:53).

Open points, all operator checks:

- explosion level (-6 dB) and the choice of the explosion;
- the reverb settings and the 5 s length of the final fade;
- the gameplay tail: its reverb grows and its fade-out runs over
  2:05-2:11. The request gave no lengths;
- the gameplay audio at +12 dB clips at 0 dBFS (section 4).

## 3. FilmCraft project

| Track | Content |
| --- | --- |
| V1 Picture | raw 0:00-1:45 (opacity keys 0:06-0:12 and 1:40-1:45), gameplay cut, black |
| V2 Title | SCOBA graphic 1:45-1:56, opacity keys 1:45-1:46 |
| V3 Subtitle | graphic 1:48-1:56, opacity keys 1:48-1:51 |
| A1 Raw audio | 0:00-1:45, constant-gain fade-out, 300 frames |
| A2 Theme | 0:00-1:56, constant-gain fade-out, 480 frames; second explosion 2:03.75-2:08.05 at -6 dB |
| A3 Gameplay | 1:56-2:05, clip gain +5.999 dB, clip volume +6 dB. The picture clip on V1 still ends at 2:06 |
| A4 SFX 1 | explosion 1:56 at -6 dB; gameplay tail 2:05-2:11, clip gain +5.999 dB, clip volume +6 dB |
| A5 SFX 2 | zergling death, 2:06-2:16 |

The death: Surround Reverb, room 100 %, decay 20 s, damping 20 %, dry
80 %, wet keyed 10 % at 2:06 to 100 % at 2:16; constant-gain fade-out,
300 frames. With a shorter decay the tail dies faster than the wet level
grows. The fade-out acts after the reverb.

The gameplay tail: the same reverb, wet keyed 10 % at 2:05 to 100 % at
2:11; constant-gain fade-out, 360 frames (2:05-2:11, the whole clip). Dry
is 80 % and the fade starts at 2:05, so the gameplay level falls from
there (measured -2.2 dB over 2:05-2:06 against 2:04-2:05).

FilmCraft blends in linear light. Its fades are brighter mid-way than the
ffmpeg render's.

Playback needs a 512-frame audio buffer in FilmCraft and a PipeWire quantum
of 512. With 1024 the preview shows 47 of 60 frames per second.

## 4. Checks

Run on the project, 2026-11-30 (`filmcraft-cli` WAV exports and frame
renders, measured with ffmpeg):

- sequence is 8160 frames (136 s); WAV export is 136.0 s;
- raw audio alone: -24.3 dB at 1:39, equal to the source; falls to
  -43.1 dB at 1:44; silence (-91 dB) from 1:45;
- frame at 1:39 matches the raw source (SSIM 0.997): no fade yet. Luma
  falls to 2.6 at 1:44.9;
- the subtitle is absent at 1:47 and its box at 1:53 has its left edge at
  x=530;
- full mix over 1:48-1:56 falls from -19.5 dB to -40.1 dB and never
  rises from one second to the next;
- gameplay track alone: mean -9.9 dB over 1:56-2:06 against -21.3 dB in
  the source, peak 0 dBFS (clipped); silence before 1:56 and from 2:05;
- gameplay with its tail, other tracks muted: -9.2 dB at 2:04-2:05,
  -11.4 dB at 2:05-2:06, then -23.0, -25.2, -28.5, -34.2, -43.9 dB per
  second to 2:11; silence (-91 dB) from 2:11. Without the tail it was
  silence from 2:06;
- SFX 1 and SFX 2 alone: explosion 1:56-2:00 (-13.9 dB in its first
  second), silence at 2:01, tail and death from 2:05, -25.7 dB at 2:08
  down to -62.6 dB at 2:15 and -84.3 dB at the end;
- the death alone sounds at 2:06 (peak -5.1 dBFS);
- the second explosion was not measured alone. With it the full mix at
  2:04-2:05 is -8.0 dB (before: -9.2 dB);
- frames at 0:03, 2:07 and 2:15.9 are black.

Known: the full mix reaches 0 dBFS around 0:43-0:47 and 1:32-1:35 (the new
raw is that loud on its own). With the operator's +6 dB of clip volume the
gameplay audio clips in every second of 1:56-2:06 (487 to 6123 samples at
0 dBFS per second in the full mix).

Look, sound and feel remain operator checks.

## 5. The 2026-11-28 render

`$HOME/scoba_intro.mp4` was rendered in one ffmpeg pass, VAAPI AV1 on
`/dev/dri/renderD128`, from `scoba_intro_raw_new.mp4`. It is 126 s with the
cut at 1:40. It has the raw audio under the titles, the gameplay audio at
x1.33, the subtitle at 100 px and 24 px left of centre, 5 s of final black
and no sound effects.

- video: raw `trim=100`, `fade=in:st=6:d=6`, `fade=out:st=95:d=5`,
  `tpad` 11 s black; two `drawtext` layers with `alpha=clip((t-100)/1,0,1)`
  (title, enabled 100-111) and `alpha=clip((t-103)/3,0,1)` (subtitle,
  enabled 103-111); gameplay branch seeks with input `-ss 256 -t 10`;
  plain black `color` source 5 s; `concat=n=3`, then
  `format=nv12,hwupload`;
- audio: raw `atrim=111` then `apad=whole_dur=111`, theme `atrim=111`,
  `amix=normalize=0`, `afade=out:st=103:d=8`, `apad=whole_dur=111`;
  gameplay audio `volume=1.33`, `apad=whole_dur=15`; `concat=n=2`;
  `-t 126`.

Font sizes scale with output height: 347/100 px at 1440p
(260/75 px at 1080p).
