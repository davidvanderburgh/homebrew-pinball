import pathlib, subprocess, sys
from PIL import Image, ImageDraw
clips = pathlib.Path(r"C:\Users\david\Documents\development\homebrew-pinball\machines\jetsons\clips")
tmp = pathlib.Path(r"C:\tmp\jetsons-art\clipcheck"); tmp.mkdir(exist_ok=True)
names = sorted(p.name for p in clips.iterdir() if p.is_dir() and (p / "episode.ogv").exists())
rows = []
for name in names:
    row = []
    for n, at in enumerate((1.8, 4.5, 7.8, 10.5, 13.8, 16.5)):
        out = tmp / f"{name}_{n}.jpg"
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(clips / name / "episode.ogv"), "-frames:v", "1", "-vf", "scale=256:192", str(out)])
        row.append(Image.open(out))
    rows.append((name, row))
for s in range(0, len(rows), 6):
    part = rows[s:s + 6]
    sheet = Image.new("RGB", (256 * 6, 212 * len(part)), "black")
    d = ImageDraw.Draw(sheet)
    for r, (name, row) in enumerate(part):
        d.text((6, r * 212 + 3), name, fill="yellow")
        for c, im in enumerate(row):
            sheet.paste(im, (c * 256, r * 212 + 20))
    sheet.save(rf"C:\tmp\jetsons-art\sheets\clipcheck_{s // 6}.jpg", quality=85)
print(names)