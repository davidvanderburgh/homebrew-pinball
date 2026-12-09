"""One-off: add a clip for every episode to clips.yaml, each three scenes around that character's own lines."""
import pathlib, re
from ruamel.yaml import YAML
root = pathlib.Path("machines/jetsons")
voice = YAML(typ="safe").load((root / "sounds.yaml").read_text())["voice"]
EPISODES = {  # title slug: (voice group, which three of its lines)
    "shopping_spree": ("jane", (1, 2, 3)), "driving_lesson": ("jane", (4, 5, 6)),
    "the_big_concert": ("judy", (1, 2, 3)), "dear_diary": ("judy", (5, 6, 7)),
    "science_fair": ("elroy", (1, 2, 3)), "space_cadet": ("elroy", (4, 5, 6)),
    "walkies": ("astro", (1, 2, 3)), "cat_chase": ("astro", (4, 5, 6)),
    "spring_cleaning": ("rosie", (1, 2, 3)), "the_day_off": ("rosie", (4, 5, 6)),
    "repair_job": ("orbitty", (1, 2, 3)), "hide_and_seek": ("orbitty", (4, 5, 6)),
    "push_the_button": ("george", (2, 3, 4)),
    "jet_screamer_live": ("cheer", (1, 2, 3)), "spacely_vs_cogswell": ("cheer", (4, 5, 6)), "orbit_city": ("cheer", (7, 8, 9)),
}
path = root / "clips.yaml"
marker = "# --- one clip per episode, three scenes around that character's lines (written by a script) ---\n"
text = path.read_text().split(marker)[0].rstrip("\n") + "\n\n" + marker
for slug, (group, picks) in EPISODES.items():
    text += "%s/episode:\n" % slug
    for n in picks:
        part, start, end = voice["%s_%d" % (group, n)]["show"]
        text += "  - [%s, %s, %s]\n" % (part, round(max(0, start - 1.5), 1), round(start + 4.5, 1))
path.write_text(text)
print("wrote", len(EPISODES), "episode clips")
