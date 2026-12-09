# Jetsons display style guide

What the display looks like, and how to make a new piece that belongs with the rest.
The prompts live in `machines/jetsons/art.yaml`; `tools/media/art.py` generates from them.

## The look in one line

A 1962 space-age cartoon control room: teal consoles with cream trim, coral buttons, dark navy screens,
floating above a sky city.

## Palette

| Use | Colour | Hex |
|---|---|---|
| Console and cabinet bodies | Teal | `#3FC9B4` (shade `#2E9E90`) |
| Bezels, trim, light text | Cream | `#FFF7D6` |
| Buttons, lamps, accents | Coral red | `#F2615A` |
| Screen glass | Navy | `#0A1438` |
| The lit screen, big numbers | Yellow | `#FFDB4D` |
| Titles in script | Orange | `#FF9433` |
| Small labels | Light teal | `#73E6EB` |
| Outlines | Near black | `#141414` |

Sky blue, mustard and pale pink belong to the backdrop only.

## Shapes and line

- Rounded rectangles with generous corners; nothing square, nothing sharp except starbursts.
- One even black outline around every prop. No gradients: flat colour with one simple highlight.
- Props are drawn exactly from the front. No perspective, no drop shadows baked in.
- Every prop that shows information has a screen. Text goes on the dark glass, never on the teal.
- Decoration is functional-looking: push buttons, toggles, dials, grilles, indicator lamps. No two clusters alike.

## Lettering

- **Titles:** Kaushan Script (`machines/jetsons/fonts`), orange, sentence case.
- **Everything else:** Righteous, capitals, cream or light teal on glass, navy on a lit screen.
- **The show's logo** is cut from the show's own opening (`tools/media/title_logo.py`). It is not on the HUD:
  the backglass carries it.
- **Never generate words.** No lettering, titles or signs from the image generator.

## Layout rules

- The monitor is larger than the cabinet's cut-out, so everything is drawn inside a visible window 1920 wide by
  960 tall (about 2:1). machines/jetsons/display.cfg says where that window is on the monitor; outside it is black.
- The picture is 4:3, in the middle, in a television, as large as the frame allows.
- Scores are along the bottom, one screen per player, built into one console. The player at the flippers has
  the lit screen, and the ball number shows there. A dot per episode won sits under each score.
- Nothing floats: every piece stands on the console or hangs from an edge.
- An award or a new stage takes the television over for about two seconds; the side columns never move.
- No row of shot names. Room for a score of 10,000,000,000 in every score screen.

## Generated art

Every prop prompt is built as: **style**, then the piece's own words, then the cut-out ending.

- **Style (shared):** "1962 space age googie cartoon prop, flat cel animation style, clean even black outlines,
  flat colours with one simple highlight, smooth teal body with cream trim and a thin chrome edge, small coral
  red accents".
- **Cut-out ending:** seen from the front on plain magenta, no text, no characters. Magenta is cut away.
- **Screens:** drawn flat pure green, then cut out so the game can draw behind them.
- **Stretchable pieces** (the television, the side monitors) are stretched from the middle so corners keep
  their shape. Keep knobs, lamps and feet in the corners of the art, and plain panel in the middle.

To add a piece: add it to `art.yaml`, run `python tools/media/art.py jetsons <folder> <piece>`, pick a
candidate, cut it out, and write the seed you picked back into `art.yaml`.

## What generated art may show

Props and scenery only: consoles, screens, buttons, vehicles with nobody in them, buildings, sky.
Anything showing the show's characters comes from the show's own footage, played in the television.

## Pieces in use

| Piece | File | Notes |
|---|---|---|
| Sky city backdrop | `art/sky.png` | Behind everything |
| Television | `art/tvframe.png`, `art/antenna.png` | Stretchable; antennas separate |
| Side monitor | `art/monitor.png` | Stretchable; used for all four side screens |
| Score console | `art/scorebar.png` | One piece, four screens, different controls in every gap |
| Push button | `art/button.png` | George's six buttons; dimmed when unlit |
| Starburst | `art/burst.png` | White; tinted and turned in the scene |
| Saucer car | `art/car.png` | Drifts across the sky |
