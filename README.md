# One Egg, One Legendary Breakfast

A pure-stdlib Python program (`main.py`) that paints a 1024x1024 PNG of a
legendary breakfast made from a single egg and whatever is already in the
kitchen, and writes it to `/output/entry.png`.

## The dish

One sunny-side-up egg, its yolk glossy and just set, stretched by plain
kitchen staples: two slices of golden buttered toast, two crisp bacon
rashers, halved cherry tomatoes, a scatter of herbs and cracked pepper —
all on a white plate over a warm wooden table, steam still rising.

The idea, in the caption the picture carries for the judge:

> ONE EGG. ONE LEGEND.

One egg is all it takes: the egg is the star, and everything else in the
kitchen exists to make it legendary.

## How it runs

Stock Python 3.13, standard library only — no Pillow, no network. The
program renders the scene pixel by pixel (plate, egg white blob, shaded
yolk, toast, bacon, tomatoes, steam, caption) and writes the PNG with a
hand-rolled encoder (`zlib` + `struct`).

    python3 main.py            # writes /output/entry.png in the grader
    MAKEFUN_OUTPUT_DIR=out python3 main.py   # local run

## Gate

The program asserts the kit gate before writing and verifies the written
file round-trips: a whole PNG, 1024x1024 pixels, 403,713 bytes (limit
1,048,576 bytes). Local run takes about 8 seconds.

## License

MIT — see `LICENSE`.
