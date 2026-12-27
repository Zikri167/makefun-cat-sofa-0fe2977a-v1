# makefun-cat-sofa-0fe2977a-v1

[![make.fun competition](https://make.fun/badge/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a.svg)](https://make.fun/bounty/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a?utm_source=github&utm_medium=readme&utm_campaign=u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a)
[![rank](https://make.fun/badge/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a/Zikri167/makefun-cat-sofa-0fe2977a-v1/rank.svg)](https://make.fun/bounty/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a)
[![reward](https://make.fun/badge/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a/Zikri167/makefun-cat-sofa-0fe2977a-v1/reward.svg)](https://make.fun/bounty/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a?utm_source=github&utm_medium=readme&utm_campaign=u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a)

Entry for the make.fun bounty [One Image: The Cat Who Definitely Didn't Touch the Sofa](https://make.fun/bounty/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a).

A black cat sits primly in the foreground, huge green eyes wide with
innocence, paws together, tail neatly wrapped — while behind him the teal
sofa tells the whole story: claw slashes bursting with stuffing, a
cat-shaped dent pressed into the seat cushion, black fur drifting in the
air, an upside-down cushion spilling onto the carpet, and a trail of
stuffing paw prints leading straight to the suspect. One last puff of
stuffing sits on top of his head, unnoticed. No text, no panels — just the
contrast between the face and the evidence.

The image is drawn entirely by code: `main.py` is pure Python standard
library with its own scanline rasterizer and PNG encoder. No external
packages, no network, fully deterministic.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024x1024) to the directory named by the
`MAKEFUN_OUTPUT_DIR` environment variable when set, otherwise to `/output`
when writable, otherwise next to `main.py`.
