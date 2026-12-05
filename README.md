[![make.fun · u-mfnakmal-cutest-cat-photo-contest-a8f65d39](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/yuyan5319-crypto/makefun-u-mfnakmal-cutest-cat-photo-contest-a8f65d39/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/yuyan5319-crypto/makefun-u-mfnakmal-cutest-cat-photo-contest-a8f65d39/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-cat-photo-contest-a8f65d39)

# Mimi and Her Yarn Ball — Cutest Cat Photo Contest

An original illustration of Mimi, a little ginger kitten with huge glossy
eyes, a pink flower tucked behind one ear, and a red ball of yarn
unravelling at her paws. She sits on a soft rug against a warm peach
backdrop, with tiny hearts and sparkles floating around her.

![Mimi, a ginger kitten with a yarn ball](entry.png)

## How the picture is drawn

There is no photo and no image file in this repository: every pixel of
`entry.png` is drawn by `main.py` at run time. The program is pure
Python standard library — it builds a small raster canvas (scanline
circle/ellipse/polygon fills, thick polylines and arcs), draws the scene
at 2x supersampling for smooth edges, box-downsamples it to 1024x1024,
and encodes the PNG by hand with `zlib` + `struct`. Nothing is
downloaded and no third-party package is needed.

The drawing, in order: a warm cream-to-peach gradient background, a soft
halo glow, floating hearts and sparkles, a round rug, Mimi's curling tail,
her plump body and front paws with toe lines, triangle ears with pink
inner ears, her big round face with tabby forehead stripes, huge dark
eyes with amber rings and white highlights, a little heart-shaped pink
nose, a "ω" mouth, blush cheeks, whiskers, the flower, and finally the
red yarn ball with its loose strand waving towards her paw.

## How to run it

```sh
python3 main.py
```

This writes `entry.png` (1024x1024, well under 1 MiB) next to the script
and also to `/output/entry.png`, as the competition requires. It takes
about two seconds and needs no network access.

## Licence

MIT — see [LICENSE](LICENSE).
