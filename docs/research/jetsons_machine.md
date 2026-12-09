# The Jetsons (Spooky Pinball, 2017): machine research

Researched 2026-12-08 from public web sources only. Every fact carries its source. Where a thing could not be found it says so; nothing here is guessed. Inferences are marked "inference".

## 0. What could NOT be found

- **No official manual.** PinWiki states Spooky "does not include manuals or schematics with their machines". What Spooky publishes for Jetsons is three one-page charts (switch, lamp, wire-to-board), the code zip and the change log. No schematic, no parts manual.
- **No full rulesheet.** No Tilt Forums or Spooky rulesheet turned up. Rules below come from the apron card, Spooky's change log, Pinball News and review snippets. **No scoring values** were found anywhere.
- **Pinside, IPDB, VPForums and Kineticist pages could not be read directly** (HTTP 403 / 429). Facts credited to them come from search-result snippets, not from a full read. Pinside's "Jetsons Revealed" and "My Review" threads probably hold the best layout and rules detail and are worth reading by hand.
- **Programmer: not found.** No source names who wrote the Jetsons game code. Sound/music credit: not found.
- **Fuse list is partial.** Only the board fuses on the wire-to-board chart were found. No mains / power-box fuse list.
- **Power supply ratings for Jetsons itself: not found.** The only supply ratings are PinWiki's, written in its Domino's (same pinHeck board) section.
- **Lamp types:** the lamp chart does not say RGB or single colour per lamp.
- **No switch on the chart for the ramp or for either spinner.** See section 2.1.
- **Rosie, Mr. Spacely, Cogswell, Astro shot details** are thin; no treadmill or magnet was found in any source. Pinball News (Feb 2017) said playfield toys were still awaiting licensor approval; one dealer listing mentions an Astro figurine and "space-age building" toys.
- **Archive.org could not be fetched** from this tool.

### Conflicts with what you already know (please check against the code)

| Item | You have | Public chart says |
|---|---|---|
| Start button | 20 | Cabinet switch **12** (cabinet switches are a separate 0-15 block) |
| Trough | 34, 35 | Ball Trough 1 / 2 / 3 = **33 / 34 / 35**, plus cabinet 10 "Trough Opto 1" and cabinet 11 "Trough Jam Opto" |
| Shooter lane | 32 | 32 (agrees) |
| Balls | 2 | Chart shows three trough switches; PinMAME's simulator models a "3-ball trough with optos"; the apron card says "After 3 balls are locked". None of these proves how many balls are installed (locks may be virtual). |
| Display | colour DMD | PinMAME: "128x64 display module". Pinside snippet: "15-inch color LCD 'dot matrix' screen". |
| Units | about 300 | Advertised max 300. Spooky's own site: "Only 100 units were produced". PinWiki: Regular 75 + Special 25. |
| Coil 16 | BALL STOP | "Up Post" (same thing) |

## 1. Playfield layout

Two flippers, one ramp, three pop bumpers, no manual plunger (Launch Ball button fires an autolauncher).

Sources:
- Pinball News, 2 Feb 2017: https://www.pinballnews.com/site/2017/02/02/the-jetsons/
- Spooky switch chart (names every switch): https://www.spookypinball.com/wp-content/uploads/2023/09/Jetsons_Switch_Matrix_Production.pdf
- Spooky lamp chart (names every insert): https://www.spookypinball.com/wp-content/uploads/2023/09/Jetsons_Light_Matrix_Production.pdf
- Apron card: https://www.pinballrebel.com/pinball/cards/Spooky_Pinball/Spooky_Pinball_The_Jetsons_instruction_cards_update.pdf
- PinMAME simulator source: https://github.com/vpinball/pinmame/blob/master/src/wpc/sims/pinheck/jetsons.c
- Pinside review snippet (via search, page not read): https://pinside.com/pinball/machine/the-jetsons/ratings
- Dealer listing: https://www.thepinballgameroom.com/product/jetsons-pinball-machine-made-by-spooky-pinball-used/

### Shots, roughly left to right

The exact left-to-right order is **not confirmed by any single source**. This is the best assembly; items marked (order unsure) need a look at the real playfield.

1. **Left outlane, left inlane** - one of each per side (Pinball News; switches 12, 11).
2. **Left slingshot** (switch 10, coil 9).
3. **Extra Ball stand-up, lower left** - "a standup on the lower left awards an extra ball when lit" (Pinball News; switch 9, lamp 2).
4. **Left scoop** - opto-sensed scoop, lower left (cabinet switch 14 "Scoop Opto", matrix switch 8 "Scoop", coil 8, lamps "Left Scoop Arrow" 3 and "Left Scoop S" 4, plus a scoop flasher). The apron card calls it "the Cogswell scoop [left side]". A Pinside review snippet calls the far-left lock scoop "Spacely". **The two sources disagree on which name is on the left.** The lamp chart supports neither outright: left scoop lamp is "S", kickout lamp is "C".
5. **Captive ball** ("Jackpot captive ball") - Pinball News: "an inner orbit is joined by a captive ball and a scoop on the lower left" (switch 1, lamp 33 "Jackpot"). (order unsure)
6. **Left orbit** with a spinner at its entrance - Astro's shot per the Pinside snippet ("Astro spinner loop shot on the left") (switch 37 "Left Orbit", lamp 25 "Left Orbit Arrow").
7. **Ramp, left side** - the only ramp; "returns the ball into the right inlane" (Pinball News). Judy's shot ("the long Judy ramp", Pinside snippet). Lamp 27 "Ramp Arrow"; a ramp flasher.
8. **Elroy loop** - "Elroy shot to the right of the ramp" (Pinside snippet); Pinball News calls it an "inner orbit" (switch 5 "Elroy Loop", lamp 29 "Elroy Loop Arrow").
9. **Centre stand-up bank G-E-O** (switches 16, 17, 18; lamps 30, 31, 32).
10. **Three top rollover lanes** (Left / Middle / Right Lane, switches 4, 3, 2) feeding the **three pop bumpers** (Left 20, Right 21, Lower 19). Pinball News. The apron card calls these the "JET lanes". Lamp 20 is "Jet Again".
11. **Right stand-up bank R-G-E** (switches 24, 25, 26; lamps 12, 11, 10). With the centre bank this spells G-E-O-R-G-E.
12. **Kickout hole / saucer, right side** - "the Spacely saucer [right side]" on the apron card (switch 6 "Kickout Hole", coil 19 "Saucer Kick Out", lamps 34 "Kickout C" and 35 "Kickout Arrow"). (order unsure)
13. **Right orbit** with a spinner - Orbitty's shot ("Orbitty spinner loop", Pinside snippet) (switch 0 "Right Orbit", lamp 37 "Right Orbit Arrow").
14. **Up post (ball stop)** in the orbit (coil 16). PinMAME's simulator: a ball in either orbit "meets the up-post ... and is stopped if the post rose".
15. **Right slingshot** (switch 27, coil 10), **right inlane** (28), **right outlane** (29).
16. **Shooter lane** (switch 32), autolauncher (coil 5), trough load (coil 4).

### Other hardware

- **Flippers:** 2, each with a High (centre) and Low winding and an EOS switch (coils 2, 3, 6, 7; switches 13, 36).
- **Launch:** button only. PinMAME source: "no manual plunger: the Launch Button fires the autolauncher". Apron card: "Press and hold the Launch Ball button to make a soft or hard ball launch".
- **Spinners:** two, one on each orbit entrance (Pinball News). The topper "is advanced by shooting the right spinner" (Kineticist snippet: https://www.kineticist.com/news/the-jetsons-gameplay-stream-five-things-seen-heard-learned).
- **Topper:** interactive Orbitty topper on a servo (switch chart: "SERVO 0 - ORBITTY TOPPER"). It shows Orbitty travelling from Cogswell Cogs to Spacely Sprockets (Kineticist snippet). Comes on all machines (same snippet).
- **Toys:** an Astro figurine and space-age building toys (dealer listing). No Rosie or George mech found.
- **Magnets, drop targets, treadmill:** none found in any source. No coil is assigned to one.
- **Optional:** knocker (coil 0) and shaker motor (coil 1). PinWiki lists kit numbers 100-0021-00 (knocker) and 100-0023-00 (shaker).

## 2. Official documents (Spooky game support page)

Index page: https://www.spookypinball.com/game-support/

| Document | URL |
|---|---|
| Switch chart | https://www.spookypinball.com/wp-content/uploads/2023/09/Jetsons_Switch_Matrix_Production.pdf |
| Lamp chart | https://www.spookypinball.com/wp-content/uploads/2023/09/Jetsons_Light_Matrix_Production.pdf |
| Wiring (wire-to-board) chart | https://www.spookypinball.com/wp-content/uploads/2023/09/JETSONS-WIRE-TO-BOARD.pdf |
| Code update (V4) | https://spookypinball.s3.us-east-2.amazonaws.com/jetsons/code/Jetsons_Code.zip |
| Code update history | https://www.spookypinball.com/wp-content/uploads/2023/09/WHATSNEW.txt |
| Replacement parts | https://www.spookypinball.com/product-category/spare-parts/jetsons/ |
| Solenoid list (PinWiki, Ken Layton, 11 Feb 2019) | https://www.pinwiki.com/wiki/images/a/ad/Jetsons_Solenoid_List.pdf |
| PinWiki Spooky repair page | https://pinwiki.com/wiki/index.php/Spooky_Pinball_Repair |

The older `/2014/09/` URLs that PinWiki links to now return 404; the `/2023/09/` ones above work.

### 2.1 Switch matrix

Read from the Spooky switch chart. Number = column x 8 + row. Blank numbers are unused on the chart.

| # | Col | Row | Name |
|---|---|---|---|
| 0 | 0 | 0 | Right Orbit |
| 1 | 0 | 1 | Captive Ball |
| 2 | 0 | 2 | Right Lane |
| 3 | 0 | 3 | Middle Lane |
| 4 | 0 | 4 | Left Lane |
| 5 | 0 | 5 | Elroy Loop |
| 6 | 0 | 6 | Kickout Hole |
| 7 | 0 | 7 | (unused) |
| 8 | 1 | 0 | Scoop |
| 9 | 1 | 1 | Extra Ball |
| 10 | 1 | 2 | Left Sling |
| 11 | 1 | 3 | Left Inlane |
| 12 | 1 | 4 | Left Outlane |
| 13 | 1 | 5 | Left Flipper EOS |
| 14-15 | 1 | 6-7 | (unused) |
| 16 | 2 | 0 | Center Target G |
| 17 | 2 | 1 | Center Target E |
| 18 | 2 | 2 | Center Target O |
| 19 | 2 | 3 | Lower Pop |
| 20 | 2 | 4 | Left Pop |
| 21 | 2 | 5 | Right Pop |
| 22-23 | 2 | 6-7 | (unused) |
| 24 | 3 | 0 | Right Target R |
| 25 | 3 | 1 | Right Target G |
| 26 | 3 | 2 | Right Target E |
| 27 | 3 | 3 | Right Sling |
| 28 | 3 | 4 | Right Inlane |
| 29 | 3 | 5 | Right Outlane |
| 30-31 | 3 | 6-7 | (unused) |
| 32 | 4 | 0 | Shooter Lane |
| 33 | 4 | 1 | Ball Trough 1 |
| 34 | 4 | 2 | Ball Trough 2 |
| 35 | 4 | 3 | Ball Trough 3 |
| 36 | 4 | 4 | Right Flipper EOS |
| 37 | 4 | 5 | Left Orbit |
| 38-63 | 4-7 | | (unused; columns 5, 6, 7 are empty) |

Wire colours: rows 0-7 are white-brown, white-red, white-black, white-yellow, white-green, white-blue, white-violet, white-grey. Columns 0-4 are green-white, green-yellow, green-black, green-blue, green-violet; column 5 green-gray.

**Cabinet switches** (separate block, numbered 0-15 on the chart):

| # | Name |
|---|---|
| 0 | (unused) |
| 1 | Coin Door Open |
| 2 | Launch Button |
| 3 | Right Flipper |
| 4 | Left Flipper |
| 5 | Red Service Menu |
| 6 | Green Service Menu |
| 7 | Coin Mech |
| 8 | Tilt |
| 9 | (unused) |
| 10 | Trough Opto 1 |
| 11 | Trough Jam Opto |
| 12 | Start Button |
| 13 | (unused) |
| 14 | Scoop Opto |
| 15 | (unused) |

Notes:
- **No ramp switch and no spinner switch appear on the chart.** How the stock code scores the ramp and the spinners is not stated anywhere found. Inference only: the "Left Orbit" / "Right Orbit" switches may be the spinner switches, since the spinners sit at the orbit entrances. Check the machine.
- The chart lists both matrix switch 8 "Scoop" and cabinet 14 "Scoop Opto". PinMAME's simulator uses only the opto for the scoop and only the opto (cabinet 10) for "Trough 1"; it never drives matrix 8 or 33.
- PinMAME's numbering for reference: document switch n (0-63) = (n/8+1)*10 + n%8+1; cabinet 10 and 14 appear there as 92 and 96.
- Cabinet wiring (wire-to-board chart): L flipper gray/orange, R flipper gray/black, launch yellow, door gray/white, menu gray/blue, enter gray/green, coin mech gray/violet, tilt gray/yellow, start button gray/brown, start light white, 5V gray/red, ground black.
- Servos: Servo 0 = Orbitty topper. Servos 1-3 blank on the switch chart. The wiring chart labels "Topper - 0, Open - 1".
- Optos on the wiring chart: Trough emitter/receiver, Jam emitter/receiver, Scoop emitter/receiver.

### 2.2 Lamp matrix

Read from the Spooky lamp chart. Number = column x 8 + row. The chart gives names only: **it does not say whether a lamp is RGB or single colour.** PinWiki says of the pinHeck board "all lamps are LEDs" (written in its Domino's section). Inference: an 8x8 row/column matrix drives single-colour LEDs.

| # | Name | # | Name |
|---|---|---|---|
| 0 | J | 20 | Jet Again |
| 1 | A | 21-23 | (unused) |
| 2 | Extra Ball | 24 | Astro J |
| 3 | Left Scoop Arrow | 25 | Left Orbit Arrow |
| 4 | Left Scoop S | 26 | Judy J |
| 5 | Rosie | 27 | Ramp Arrow |
| 6 | Astro | 28 | Elroy J |
| 7 | Judy | 29 | Elroy Loop Arrow |
| 8 | E | 30 | Center Target G |
| 9 | N | 31 | Center Target E |
| 10 | Right Target E | 32 | Center Target O |
| 11 | Right Target G | 33 | Jackpot |
| 12 | Right Target R | 34 | Kickout C |
| 13 | Orbity | 35 | Kickout Arrow |
| 14 | Elroy | 36 | Orbity J |
| 15 | Jane | 37 | Right Orbit Arrow |
| 16 | George | 38-63 | (unused; columns 5, 6, 7 empty) |
| 17 | Jet Screamer | | |
| 18 | Orbit City Multiball | | |
| 19 | Spacely vs Cogswell Multiball | | |

Notes:
- Lamps 0, 1, 9, 8 are labelled just "J", "A", "N", "E". Inference: they spell JANE. What the four "<name> J" lamps (24, 26, 28, 36) and "Left Scoop S" / "Kickout C" mean is not explained on the chart.
- Seven character lamps: Rosie, Astro, Judy, Orbity, Elroy, Jane, George. There is **no Mr. Spacely or Cogswell character lamp**; those two exist as the multiball lamp (19) and, probably, the "S" and "C" lamps.
- Wire colours: rows red-brown, red-black, red-white, red-yellow, red-green, red-blue, red-violet, red-gray. Columns yellow-brown, yellow-red, yellow-white, yellow-black, yellow-green, yellow-blue, yellow-violet, yellow-gray.

### 2.3 Coils

From the PinWiki solenoid list (https://www.pinwiki.com/wiki/images/a/ad/Jetsons_Solenoid_List.pdf) and Spooky's wire-to-board chart. This matches your coil order exactly.

| # | Function | Wire | Coil part | Bank | Fuse |
|---|---|---|---|---|---|
| 0 | Knocker (optional) | | 23-800 | 0 | F1 3A slow |
| 1 | Shaker motor (optional) | | | 0 | F1 |
| 2 | Right Flipper Low | orange-green | FL-11629 | 0 | F1 |
| 3 | Right Flipper High (centre) | orange-violet | FL-11629 | 0 | F1 |
| 4 | Ball Trough Load | orange-black | 26-1200 | 0 | F1 |
| 5 | Ball Launch | orange-gray | 23-800 | 0 | F1 |
| 6 | Left Flipper High (centre) | orange-white | FL-11629 | 0 | F1 |
| 7 | Left Flipper Low | orange-blue | FL-11629 | 0 | F1 |
| 8 | Scoop | blue-green | 23-800 | 1 | F2 3A slow |
| 9 | Left Slingshot | blue-red | 23-800 | 1 | F2 |
| 10 | Right Slingshot | blue-gray | 23-800 | 1 | F2 |
| 11-15 | Not used | | | 1 | F2 |
| 16 | Up Post | violet-black | AE-27-1200 | 2 | F3 3A slow |
| 17 | Lower Pop Bumper | violet-green | 23-800 | 2 | F3 |
| 18 | Left Pop Bumper | violet-white | 23-800 | 2 | F3 |
| 19 | Saucer Kick Out | violet-red | 23-800 | 2 | F3 |
| 20 | Right Pop Bumper | violet-gray | 23-800 | 2 | F3 |
| 21-23 | Not used | | | 2 | F3 |

- **Coil voltage:** the wire-to-board chart labels each bank's feed "50v" (Bank 0 "50v Orange", Bank 1 "50v Blue", Bank 2 "50v Violet"). PinWiki names the pinHeck coil supply as "48 V 12 A". No per-coil voltage beyond that.
- Driver transistors: IRL540 MOSFETs (both sources).
- Flippers are dual-wound, driven as separate High and Low coils, with EOS switches. "Coil power 3 seems to be the sweet spot" for flipper power (V003 change log).
- The chart notes "Power goes to the BANDED side of the diode!".

### 2.4 Fuses (board only)

From the wire-to-board chart:

| Fuse | Rating | Protects |
|---|---|---|
| F1 | 3A slow-blo | Solenoid bank 0 (coils 0-7) |
| F2 | 3A slow-blo | Solenoid bank 1 (coils 8-15) |
| F3 | 3A slow-blo | Solenoid bank 2 (coils 16-23) |
| GI 0 | 1A fast-blo | GI_0 outputs |
| GI 1 | 1A fast-blo | GI_1 outputs |
| Flasher fuse | 1A fast-blo | Flasher output |
| Servo fuse | 3A fast-blo | Servos |

PinWiki: pinHeck board fuses are 5 mm x 20 mm. Mains / power-box fuses: not found.

### 2.5 Power

- Board connectors on the wire-to-board chart: Board Power (ground black, 12V yellow, 5V red), Display Pwr (ground, 5V, 12V), Aux Pwr (3.3V, 5V, 12V, ground), Sol Pwr, three 50V solenoid bank feeds.
- PinWiki (Domino's pinHeck section, not Jetsons-specific): "+5 V 6 A / +12 V 3 A dual-output unit for logic and display, a 48 V 12 A coil supply, and a laptop-style adapter (+12 V) for the audio amplifier". Whether Jetsons uses the identical supplies: not confirmed.

## 3. Stock rules

No full rulesheet exists publicly that could be found. Pieced together:

### From the apron card (verbatim rules, Spooky)

Source: https://www.pinballrebel.com/pinball/cards/Spooky_Pinball/Spooky_Pinball_The_Jetsons_instruction_cards_update.pdf

- **Skill Shot** - "Select your skill shot with either flipper. Press and hold the Launch Ball button to make a soft or hard ball launch to achieve your selection."
- **Jetsons Multiball** - "Collect each character by hitting their respective shots until their names are spelled. Jetsons Multiball starts immediately after last character is collected."
- **Cogswell vs. Spacely Multiball** - "Balls are locked by hitting the Cogswell scoop [left side]. After 3 balls are locked, hit the ball into the Spacely saucer [right side]."
- **Jet Screamer Multiball** - "After completing Jetsons and Cogswell/Spacely Multiballs, Jet Screamer will be lit. Start the Multiball by shooting the ball in the Cogswell scoop."
- **Hurry-Up** - "After collecting a Jetsons character, hit the Jackpot captive ball for extra points!"
- **Mystery Award** - "Completing the JET lanes will enable a MYSTERY award at the Cogswell Scoop!"

The lamp chart names the character multiball "Orbit City Multiball"; the card calls the same thing "Jetsons Multiball".

### From Spooky's change log (V002 to V004)

Source: https://www.spookypinball.com/wp-content/uploads/2023/09/WHATSNEW.txt

- **Wizard mode is "Eep Opp Ork"** (has its own music; "Eep Opp Ork Ah Ah Multiball" per Kineticist snippet). It hides the score during its intro, has rounds ("base jackpot value increases after 3rd round"), a ball-save light that blinks for the whole mode, and "collecting a jackpot increases EOB multiplier". When it ends the next ball goes to the skill shot and "main mode status" resets to 0.
- **Character collect hurry-up:** "After collecting a character outside of a MB, start a 15 second hurryup."
- **Ball save:** "15 second force save timer at start of Cogs and Jetsons MB."
- **Cogs/Spacely** progress is "persistent through balls". Its lamp blinks when ready and stays on once beaten. "Draining on Cogs MB timer does not reset. Timer picks up on next ball" (so the mode is timed).
- **Ball lock timer** is 3 seconds. "Left scoop insta ejects in Jetsons MB."
- **Jet Screamer** lamp blinks when ready and "stays lit throughout game if started for that player". Has its own music.
- **Rosie and the up post:** "Up post animation shows correct state if Rosie needs to be qualified for". "Up post could trigger while in skillshot mode, blocking your path" (fixed). So Rosie is tied to the up post and has to be qualified; how is not stated.
- **Elroy** has a multiplier ("Elroy multiplier fixed").
- **Callouts:** "Character name callout for George, Elroy, Judy and Jane are only called once per player/game."
- **Extra ball** has its own video and sound.
- **Tilt:** one beep on first warning, two on second, continuous on tilt; tilt animation 1.5 s.
- **Jackpots** trigger a GI / flasher light show. Cogs/Spacely multiball start has a GI light show.
- **Orbitty topper** servo resets to the player's position at the start of the skill shot (so topper progress is per player).
- **Match** sequence and game-over videos exist; high-score name entry uses flippers and Start.
- Settings: screen position; adjustable flipper power. Date/time settings were removed.

### From press and reviews

- "There are seven names on the playfield, and you're trying to collect all of the names to get to the Orbit City Multiball" (Kineticist snippet).
- Wizard mode needs both Orbit City Multiball and Spacely vs Cogswell Multiball completed (Pinball News; Kineticist snippet). The apron card names "Jet Screamer Multiball" as what those two light. Whether Jet Screamer and Eep Opp Ork are the same mode or two steps: **not confirmed**. (Jet Screamer's song in the cartoon is "Eep Opp Ork Ah-Ah".)
- A multiball can be started without using the flippers (Kineticist snippet).
- Orbitty topper is advanced by the right spinner (Kineticist snippet).
- Extra ball: lower-left stand-up when lit (Pinball News). How it gets lit: not found.

### Characters and what each is tied to

| Character | Tied to | Source / confidence |
|---|---|---|
| George | The six stand-ups G-E-O + R-G-E | Lamp and switch charts; Pinball News. Solid. |
| Judy | The ramp | Pinside review snippet ("the long Judy ramp"). Lamp "Judy J" sits beside "Ramp Arrow" on the chart. |
| Elroy | The Elroy loop, right of the ramp; has a multiplier | Switch chart; Pinside snippet; change log. |
| Astro | Left orbit / spinner | Pinside snippet. |
| Orbitty | Right orbit / spinner; the topper | Pinside snippet; Kineticist snippet. |
| Jane | Has J-A-N-E letter lamps (inference). Which shot spells them: **not found**. Possibly the three top lanes or pops, unconfirmed. |
| Rosie | The up post; must be qualified | Change log. Details not found. |
| Mr. Spacely | Saucer / kickout hole on the right (apron card) | A Pinside snippet puts Spacely on the left scoop instead. Conflict. |
| Cogswell | Left scoop (apron card): locks, mystery, Jet Screamer start | Same conflict. |
| Jet Screamer | Multiball lit by finishing the other two multiballs | Apron card. |

Sounds and music "come from the classic show" (Pinside snippet). One reviewer notes Jetsons sound effects repeat a lot.

### Scoring

Not found. No point values in any source.

## 4. Who made it; lighting; sound

### Credits

- **Design:** Dan Goett and Nathan Goett (Pinball News; Pinside snippet).
- **Art:** Jon Chad (Pinball News; Pinside snippet).
- **Animation:** David Van Es (Pinside snippet; https://www.kineticist.com/people/david-van-es).
- **Commissioned by:** The Pinball Company (Nic Parks), Columbia, Missouri. Built by Spooky Pinball in Benton, Wisconsin. Spooky's own page: "designed and made for The Pinball Company" (https://www.spookypinball.com/previous-games/). PinWiki: "Contract game designed for The Pinball Company", model # 00004.
- **Code:** **no credited programmer found.** A search snippet says Charlie Emery (Spooky) had "a programmer working on improving game code" for it. Ben Heck designed the pinHeck hardware and operating system (Wikipedia, Spooky Pinball: https://en.wikipedia.org/wiki/Spooky_Pinball); that is a platform credit, not a Jetsons code credit.
- **Sound / music:** no credit found.
- **Price and dates:** announced Feb 2017 at $5,999, shipping planned for late March 2017, debut at Texas Pinball Festival (Pinball News).
- **Code versions:** V002 24 Jul 2017, V003 9 Oct 2017, V004 27 Jul 2020 (Spooky change log). Files inside V4: `JET_V004.PRG` (PIC32 game code) and `PRP_V002.BIN` (Propeller A/V code) (PinMAME source).

### Board (pinHeck)

Source: PinMAME pull request 710, merged 4 Oct 2026, https://github.com/vpinball/pinmame/pull/710

- Main CPU: PIC32MX795 (MIPS32 M4K).
- A Parallax Propeller P8X32A drives display, sound and media.
- Jetsons uses the 128x64 display module.
- Media (video, sound) lives on an SD card; V004's note is about SD card life.
- 24 solenoid outputs, 8x8 switch matrix + 16 cabinet inputs, 8x8 lamp matrix, servo outputs, opto inputs (wire-to-board chart).
- PinMAME now emulates the stock game (`jetsons` romset = Spooky's `Jetsons_Code.zip` V4 renamed), with a playfield simulator. That is a way to watch stock rules run without the machine.

### Lighting

From the wire-to-board chart and PinMAME source comments:

- **Inserts:** the 8x8 lamp matrix above, 38 lamps used. LEDs (PinWiki, Domino's section). Single colour per lamp is an inference, not stated.
- **GI:** two switched GI strings on connector GI_1: "Left GI" (brown/black) and "Right GI" (brown/white). TIP102 / TIP107 GI drivers (PinWiki, Domino's section).
- **Flashers:** "ramp Flasher" (brown/yellow) and "scoop Flasher" (brown/red) on the same GI_1 connector; a separate "Flasher" connector (12V, pink) with its own 1A fuse. PinMAME notes the scoop flasher fires while a ball sits in the scoop, and both flash after a captive ball hit.
- **Cabinet RGB:** a "Cabinet RGB" connector with separate R/G/B for left and right plus 12V (RR GR BR 12v, RL GL BL 12v). So the cabinet has analogue 12V RGB lighting, left and right.
- **RGB Com Out:** a connector with 5V, 12V, RGB CLK, RGB DAT, ground. A clocked serial RGB output exists on the board. Whether Jetsons uses it, and for what: not found.
- No source says the playfield inserts are RGB.

### Sound

- Audio is generated by the Propeller chip's counter outputs (PinMAME PR 710).
- The board has an "AUDIO" jack (wire-to-board chart). PinWiki (Domino's section): the board "sends a line-level audio signal to the cabinet amplifier"; the amplifier runs from a 12V laptop-style adapter.
- Speaker count / sizes: not found.
- Content is clips and music from the show (Pinside snippet).
- Optional shaker motor and knocker.

## 5. Mission Pinball Framework, state as of December 2026

- **Latest stable: MPF 0.81.0**, published 22 May 2026. Legacy line for old MC projects: 0.58.0. (https://github.com/missionpinball/mpf/releases , https://pypi.org/project/mpf/ , https://missionpinball.org/latest/install/)
  - GitHub also shows v0.80.1, a bugfix release, published 28 Sep 2026, after 0.81.0. The docs still name 0.81.0 as current.
  - 0.81.0 notes: FAST EXP "ER" command support (a breaking change to lighting code), Python 3.14 parser fix, new FAST `dc_motor` device.
- **Python: 3.10 to 3.14.** PyPI `requires_python` is `>=3.10,<3.15`. The docs' recommended stack is Python 3.14.
- **Display / media controller: GMC (Godot) is the current one.** Docs call it "a replacement for the legacy MPF-MC"; the Kivy MPF-MC is filed under "Legacy Media Controller" and only pairs with 0.57 / 0.58. One docs page still says GMC is "in early-access development". (https://missionpinball.org/latest/gmc/)
  - Docs' recommended stack: Python 3.14, MPF 0.81.0, MPF-GMC 1.0.1 downloaded from GitHub (Godot's AssetLib is no longer supported for it), Godot Editor 4.7.2, MPF Monitor 1.0.1. Godot 4.5 or later required. (https://missionpinball.org/latest/gmc/installation/)
  - The newest GMC release tag on GitHub is v1.0.0 (25 Apr 2026); the docs say 1.0.1. (https://github.com/missionpinball/mpf-gmc/releases)
  - Install: `pip install mpf --pre` in a virtual environment.
- **FAST hardware:**
  - **Neuron controller**: supported from MPF 0.57 on (`fast: net: controller: neuron`). The older Nano is for 0.56 and earlier. FAST keeps the MPF docs at https://fastpinball.com/mpf/ . (https://missionpinball.org/latest/hardware/fast/)
  - **I/O boards** on the I/O loop: FP-I/O-3208, FP-I/O-1616, FP-I/O-0804, cabinet board FP-CAB-0001 (FAST docs); MPF docs also name cabinet board FP-I/O-0024. (https://fastpinball.com/mpf/config/)
  - **Expansion boards:** FP-EXP-0071 (128 LEDs, 4 servos), FP-EXP-0081 (256 LEDs), a "128 LEDs, 2 breakouts" board (URL slug 91; full model string not confirmed), and FP-EXP-2000, the Neuron's built-in expansion. Recent releases add the FAST stepper device, the 1313 EXP shaker board, FAST audio volume settings (0.57.4) and `dc_motor` (0.81.0).
  - Also listed: FAST Audio Interface, Smart Power Filter board, RGB DMD, segment displays, Retro controllers.

### What this means for the Jetsons port (inference)

- The machine needs 38 matrix switches + about 10 cabinet inputs and 16 driven coils (flippers count as 4). That fits a cabinet board plus one or two FP-I/O boards.
- The stock lamps are an 8x8 matrix. FAST's modern route is serial RGB LEDs on an EXP board, so the insert lighting would be rewired or replaced rather than driven as a matrix. MPF docs do list "matrix lights" under FAST; whether that suits a Neuron build was not checked.
- Coils run on about 48-50V, which is FAST's normal range.

## From photos of a working machine (2026-12-08)

David sent two photos of a working Jetsons. What can be read from them, and what it means for our rules.

### Printed under the clearcoat: cannot change

The insert cluster between the slingshots is printed artwork with fixed labels. Our rules have to use these
names for these lamps.

- A heading reads: light all seven characters to start Orbit City Multiball.
- Seven character inserts: George, Judy, Jane, Astro, Elroy, Rosie, Orbitty.
- A centre insert for Jet Screamer.
- Two multiball inserts: Orbit City Multiball and Spacely vs Cogswell Multiball, with a "LIGHT" insert between.
- A footer reads: complete both multiballs to light Eep Opp Ork Ah Ah Multiball.
- A "JET AGAIN" insert between the flippers (shoot again).

Elsewhere on the playfield, as far as the photos show:

- Three "J E T" lanes at the top.
- "C E O" lettered inserts in front of the pop bumpers.
- Lettered round inserts down both sides (S, A, J readable on the left; R, G and more on the right).
- Named inserts beside figures in the upper playfield (Elroy, Judy, Astro readable).

### Mechs and toys seen

- Three pop bumpers, upper middle.
- A clear ramp from the left that crosses the top and returns down the right side.
- A talking computer toy on the left with a target or scoop under it.
- Figures: Jane, Judy and Astro on the upper playfield; a desk scene lower left; a "Cogs" building on the right.
- Two slingshots, two flippers, lane guides with printed plastics.

### What this changes in our rules

- **The seven character inserts are the natural episode list.** One episode per character lights its insert;
  all seven start Orbit City Multiball, exactly as the heading says. Our current "spell GEORGE on six targets"
  start has no lamps to show it and should become "light a character".
- **Two multiballs and a third for completing both** are promised by the artwork. We need all three.
- **The per-player dots on the display** should be seven, in the characters' order.
- Still to confirm from the machine itself: every lettered insert's full word, which switch is under the
  computer toy, and the spinner the stock game's skill shot names ("left spinner" is on its display).

### The display

- The stock display is a small panel in the speaker board, under the backglass. It is exactly 2:1: 294 of the
  295 videos in the stock code (Jetsons_Code.zip, DMD folder) are 128x64 pixels, 8-bit colour, and one is 128x32.
  So the opening is twice as wide as it is tall, not 16:9.
- The backglass shows the show's logo, so the HUD does not need it.
- A larger monitor will sit behind the opening and only the part behind the cut-out will show (David,
  2026-12-08). The HUD is drawn in a 1920x960 visible window; `machines/jetsons/display.cfg` places it on the
  monitor. **Open:** the monitor's size and where the cut-out falls on it, to be measured on the machine.
