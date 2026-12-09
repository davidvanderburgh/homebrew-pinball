import pathlib
import sys

path = pathlib.Path(sys.argv[1])
t = path.read_text(encoding="utf-8").replace("\r\n", "\n")
PAIRS = [
    ("[52, 18], [50, 28], [50, 44]]", "[52, 20], [50, 30], [50, 46]]"),
    ("points: [[8, 104], [8, 70], [9, 48], [15, 28], [30, 15], [50, 11], [70, 15], [85, 28], [91, 48], [92, 70], [92, 104]]",
     "points: [[8, 104], [8, 70], [9, 48], [15, 28], [30, 15], [49, 11], [68, 15], [81, 28], [87, 48], [88, 70], [88, 104]]"),
    ("tail: [[90, 130], [76, 168]]", "tail: [[87, 130], [76, 168]]"),
    ("[64, 19.5], [76, 26], [82, 38], [84.5, 60], [85.5, 100], [86.5, 134], [87, 150]]",
     "[62, 19.5], [72, 26], [77.5, 38], [80, 60], [80.5, 100], [82.5, 134], [87, 150]]"),
    ("    points: [[50, 102], [50, 90], [52, 80], [57, 70]]\n    rails: 6\n    tail: [[58, 58], [50, 63]]\n    label: {text: ELROY LOOP, at: [57, 96]}",
     "    points: [[62, 101], [63, 88], [64, 76], [61, 66], [58, 60]]\n    rails: 5.5\n    tail: [[58, 52], [50, 63]]\n    label: {text: ELROY LOOP, at: [52.5, 92]}"),
    ("scoop_kick:   {points: [[13, 112], [20, 132], [28, 158], [38, 180]]}", "scoop_kick:   {points: [[17, 116], [22, 136], [29, 160], [38, 180]]}"),
    ("saucer_kick:  {points: [[79, 96], [73, 126], [68, 156], [62, 180]]}", "saucer_kick:  {points: [[73, 96], [69, 110], [66, 152], [61, 180]]}"),
    ("lanes:        {points: [[50, 28], [50, 44], [50, 58]]}", "lanes:        {points: [[50, 30], [50, 46], [50, 58]]}"),
    ("{kind: lane_guide, from: [35, 20], to: [35, 34]}", "{kind: lane_guide, from: [35, 25], to: [35, 37]}"),
    ("{kind: lane_guide, from: [45, 19], to: [45, 33]}", "{kind: lane_guide, from: [45, 24], to: [45, 36]}"),
    ("{kind: lane_guide, from: [55, 19], to: [55, 33]}", "{kind: lane_guide, from: [55, 24], to: [55, 36]}"),
    ("{kind: lane_guide, from: [65, 20], to: [65, 34]}", "{kind: lane_guide, from: [65, 25], to: [65, 37]}"),
    ("{kind: scoop, at: [13, 110], label: SCOOP, note: SPACELY}", "{kind: scoop, at: [17, 114], label: SCOOP, note: SPACELY}"),
    ("{kind: saucer, at: [79, 94], label: SAUCER, note: COGSWELL}", "{kind: saucer, at: [73, 94], label: SAUCER, note: COGSWELL}"),
    ("{kind: bank, at: [50, 72], wide: 18, label: G-E-O TARGETS}", "{kind: bank, at: [50, 73], wide: 18}"),
    ("{kind: bank, at: [83.5, 116], wide: 20, turn: 76, label: R-G-E}", "{kind: bank, at: [77, 115], wide: 20, turn: 82}"),
    ("{kind: spinner, at: [92, 68], label: SPINNER}", "{kind: spinner, at: [88, 68], label: SPINNER}"),
    ("{kind: post, at: [86, 31], label: UP POST}", "{kind: post, at: [83, 31], label: UP POST}"),
    ("s_scoop:          {at: [13, 110],", "s_scoop:          {at: [17, 114],"),
    ("s_saucer:         {at: [79, 94],", "s_saucer:         {at: [73, 94],"),
    ("s_elroy_loop:     {at: [50, 90],", "s_elroy_loop:     {at: [63, 88],"),
    ("s_orbit_right:    {at: [92, 84],", "s_orbit_right:    {at: [88, 84],"),
    ("s_spinner_right:  {at: [92, 68],", "s_spinner_right:  {at: [88, 68],"),
    ("s_target_r:       {at: [81, 108], by: left}", "s_target_r:       {at: [76, 108], by: left}"),
    ("s_target_g2:      {at: [83, 116], by: left}", "s_target_g2:      {at: [77, 115], by: left}"),
    ("s_target_e2:      {at: [85, 124], by: left}", "s_target_e2:      {at: [78, 122], by: left}"),
    ("s_lane_left:      {at: [40, 28],", "s_lane_left:      {at: [40, 31],"),
    ("s_lane_middle:    {at: [50, 26],", "s_lane_middle:    {at: [50, 30],"),
    ("s_lane_right:     {at: [60, 28],", "s_lane_right:     {at: [60, 31],"),
    ("l_target_r:           {at: [76, 108], name: R}", "l_target_r:           {at: [71, 108], name: R}"),
    ("l_target_g2:          {at: [78, 116], name: G}", "l_target_g2:          {at: [72, 115], name: G}"),
    ("l_target_e2:          {at: [80, 124], name: E}", "l_target_e2:          {at: [73, 121.5], name: E}"),
    ("l_scoop_arrow:          {at: [21, 119], name: SCOOP", "l_scoop_arrow:          {at: [25.5, 124], name: SCOOP"),
    ("l_scoop_s:              {at: [25, 113], name: S}", "l_scoop_s:              {at: [27, 116], name: S}"),
    ("l_jackpot:              {at: [26, 104], name: JACKPOT}", "l_jackpot:              {at: [27, 105], name: JACKPOT}"),
    ("l_orbit_left_arrow:     {at: [8, 110], name: L ORBIT", "l_orbit_left_arrow:     {at: [7, 110], name: L ORBIT"),
    ("l_astro_j:              {at: [9, 117], name: J}", "l_astro_j:              {at: [5.5, 117], name: J}"),
    ("l_elroy_arrow:          {at: [50, 107], name: LOOP", "l_elroy_arrow:          {at: [60.5, 107], name: LOOP"),
    ("l_elroy_j:              {at: [44, 104], name: J}", "l_elroy_j:              {at: [55, 104], name: J}"),
    ("l_saucer_arrow:         {at: [72, 103], name: SAUCER", "l_saucer_arrow:         {at: [66, 107.5], name: SAUCER"),
    ("l_saucer_c:             {at: [69, 97], name: C}", "l_saucer_c:             {at: [67.5, 101.5], name: C}"),
    ("l_orbit_right_arrow:    {at: [92, 110], name: R ORBIT", "l_orbit_right_arrow:    {at: [88, 110], name: R ORBIT"),
    ("l_orbitty_j:            {at: [91, 117], name: J}", "l_orbitty_j:            {at: [88, 117], name: J}"),
    ("l_flasher_ramp:         {at: [38, 62], name: FLASH, big: true}", "l_flasher_ramp:         {at: [17, 60], name: FLASH, big: true}"),
    ("l_flasher_scoop:        {at: [4, 100], name: FLASH, big: true}", "l_flasher_scoop:        {at: [11, 122.5], name: FLASH, big: true}"),
]
missing = [old for old, _ in PAIRS if old not in t]
for old, new in PAIRS:
    t = t.replace(old, new)
path.write_text(t, encoding="utf-8", newline="\n")
print("applied %d, missing %d" % (len(PAIRS) - len(missing), len(missing)))
for old in missing:
    print("  MISSING:", old[:70])
