[![make.fun · u-ikancesi-one-image-the-cat-is-innocent-12088b7c](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/oy-builds/cat-is-innocent-20261213/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/oy-builds/cat-is-innocent-20261213/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

# The Cat Is Innocent

One single-frame picture for the make.fun bounty "One Image: The Cat Is
Innocent". A slate-grey cat sits primly on the rug, eyes closed, paws
neatly together, tail curled in — the picture of blameless calm. The
only problem: it is wearing the goldfish bowl on its head, water,
bubbles and one very unimpressed goldfish included. No caption needed;
the evidence is still swimming past its cheek.

## How it works

`main.py` is pure Python standard library — no PIL, no dependencies.
It contains a small scanline rasterizer (filled ellipses, polygons,
thick capsules and arcs, alpha blending for the water and glass) that
draws the scene in bold flat shapes at 2× resolution, box-downsamples
to 1024×1024 for clean edges, and encodes the PNG by hand with
`zlib` + `struct`. The output is deterministic: byte-identical on
every run.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (1024×1024 PNG, ~30 KB, well under the
1 MiB gate). Runtime is a few seconds; no network, no randomness,
no fonts — the joke is carried entirely by the shapes.
