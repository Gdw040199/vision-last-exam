from PIL import Image, ImageDraw, ImageFont
import numpy as np
from pathlib import Path


def make(vals, dest):
    im = Image.new("RGB", (1960, 2430), "#faf8f1")
    d = ImageDraw.Draw(im)

    def label(x, y, s, size=24, bold=False, anc="lm"):
        try:
            f = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/Arial"
                + (" Bold" if bold else "")
                + ".ttf",
                size,
            )
        except OSError:
            f = ImageFont.load_default(size=size)
        d.text((x, y), s, font=f, fill="#153746", anchor=anc)

    label(62, 52, "WOODWIND   /   INPUT IMPEDANCE", 34, True)
    label(1840, 52, "Magnitude     /     dB re Zc", 25, anc="rm")
    for j, v in enumerate(vals):
        y = 700 + 1120 * j
        label(
            62,
            y - 578,
            [
                "A     Reference   /   open cylinder",
                "B     Specimen   /   maximum across four settings",
            ][j],
            27,
            True,
        )
        for h in range(-20, 26, 5):
            Y = y - h * 20
            d.line(
                (120, Y, 1840, Y),
                fill="#bacbd1" if h else "#8ba0a8",
                width=1 if h else 2,
            )
            label(96, Y, str(h), 22, anc="rm")
        for n in [*range(0, 330, 20), 344]:
            x = 120 + 5 * n
            d.line((x, y - 530, x, y + 430), fill="#d5dad9")
            label(x, y + 467, str(n), 21, anc="mm")
        a = np.rint(v * 20).astype(int)
        assert a.max() < 530 and a.min() > -430
        pts = [(120 + 5 * i, y - int(t)) for i, t in enumerate(a)]
        d.line(pts, fill="#157970", width=3)
        for x, Y in pts:
            d.ellipse((x - 1, Y - 1, x + 1, Y + 1), fill="#b53722")
    label(1840, 2370, "Sweep index", 22, anc="rm")
    im.save(dest)


if __name__ == "__main__":
    import sys

    f = 163 + 11 * np.arange(345)

    def read(file):
        data = Path(__file__).resolve().parent / "source" / file
        frequencies, r, i = np.loadtxt(data).T
        assert np.isin(f, frequencies).all()
        return 20 * np.log10(abs(np.interp(f, frequencies, r + 1j * i)))

    ref = read("Impedance_20degC_Measure_Cyl_436mm.txt")
    target = np.max(
        [
            read(f"Impedance_Measure1_20degC_{k}.txt")
            for k in ("xxxx", "oxxx", "xoxx", "xxox")
        ],
        axis=0,
    )
    make([ref, target], Path(sys.argv[1]))
