"""One-off: write the Jetsons slides (base.tscn = the HUD, attract.tscn). The .tscn files are the source after this."""
import sys

CREAM = "1, 0.97, 0.84, 1"
NAVY = "0.05, 0.1, 0.27, 1"
ORANGE = "1, 0.58, 0.2, 1"
YELLOW = "1, 0.84, 0.25, 1"
TEAL = "0.45, 0.9, 0.92, 1"

HEAD = '''[gd_scene format=3]

[ext_resource type="Script" path="%s" id="script"]
[ext_resource type="Script" path="res://slides/tv.gd" id="tvscript"]
[ext_resource type="Script" path="res://slides/flyer.gd" id="flyer"]
[ext_resource type="Script" path="res://slides/view.gd" id="view"]
[ext_resource type="Script" path="res://slides/menu.gd" id="menu"]
[ext_resource type="Script" path="res://slides/bonus.gd" id="bonus"]
[ext_resource type="Script" path="res://slides/initials.gd" id="initials"]
[ext_resource type="Script" path="res://slides/boards.gd" id="boards"]
[ext_resource type="Script" path="res://slides/who.gd" id="who"]
[ext_resource type="Script" path="res://slides/intro.gd" id="intro"]
[ext_resource type="Texture2D" path="res://art/car.png" id="car"]
[ext_resource type="FontFile" path="res://fonts/Righteous-Regular.ttf" id="block"]
[ext_resource type="FontFile" path="res://fonts/KaushanScript-Regular.ttf" id="hand"]
[ext_resource type="Texture2D" path="res://art/sky.png" id="sky"]
[ext_resource type="Texture2D" path="res://art/menu_back.png" id="menu_back"]
[ext_resource type="Texture2D" path="res://art/logo.png" id="logo"]
[ext_resource type="Texture2D" path="res://art/button.png" id="button"]
[ext_resource type="Texture2D" path="res://art/burst.png" id="burst"]
[ext_resource type="Texture2D" path="res://art/scorebar.png" id="scorebar"]
[ext_resource type="Texture2D" path="res://art/monitor.png" id="monitor"]
[ext_resource type="Texture2D" path="res://art/antenna.png" id="antenna"]
[ext_resource type="Texture2D" path="res://art/tvframe.png" id="tvframe"]

[sub_resource type="StyleBoxFlat" id="panel"]
bg_color = Color(0.05, 0.1, 0.27, 0.9)
border_width_left = 6
border_width_top = 6
border_width_right = 6
border_width_bottom = 6
border_color = Color(1, 0.97, 0.84, 1)
corner_radius_top_left = 48
corner_radius_top_right = 48
corner_radius_bottom_right = 48
corner_radius_bottom_left = 48
shadow_color = Color(0, 0.05, 0.2, 0.35)
shadow_size = 14
shadow_offset = Vector2(0, 8)

[sub_resource type="StyleBoxFlat" id="chip"]
bg_color = Color(0.05, 0.1, 0.27, 0.9)
border_width_left = 4
border_width_top = 4
border_width_right = 4
border_width_bottom = 4
border_color = Color(0.45, 0.9, 0.92, 1)
corner_radius_top_left = 34
corner_radius_top_right = 34
corner_radius_bottom_right = 34
corner_radius_bottom_left = 34

[sub_resource type="StyleBoxFlat" id="bezel"]
draw_center = false
border_width_left = 16
border_width_top = 16
border_width_right = 16
border_width_bottom = 16
border_color = Color(1, 0.97, 0.84, 1)
corner_radius_top_left = 36
corner_radius_top_right = 36
corner_radius_bottom_right = 36
corner_radius_bottom_left = 36
shadow_color = Color(0.05, 0.3, 0.32, 1)
shadow_size = 7

[sub_resource type="StyleBoxFlat" id="rivet"]
bg_color = Color(0.95, 0.38, 0.33, 1)
border_width_left = 3
border_width_top = 3
border_width_right = 3
border_width_bottom = 3
border_color = Color(0.05, 0.1, 0.27, 1)
corner_radius_top_left = 12
corner_radius_top_right = 12
corner_radius_bottom_right = 12
corner_radius_bottom_left = 12

[sub_resource type="StyleBoxFlat" id="dot"]
bg_color = Color(1, 1, 1, 1)
border_width_left = 2
border_width_top = 2
border_width_right = 2
border_width_bottom = 2
border_color = Color(0.05, 0.1, 0.27, 1)
corner_radius_top_left = 8
corner_radius_top_right = 8
corner_radius_bottom_right = 8
corner_radius_bottom_left = 8

[sub_resource type="StyleBoxFlat" id="clock"]
bg_color = Color(1, 0.58, 0.2, 1)
border_width_left = 6
border_width_top = 6
border_width_right = 6
border_width_bottom = 6
border_color = Color(1, 0.97, 0.84, 1)
corner_radius_top_left = 90
corner_radius_top_right = 90
corner_radius_bottom_right = 90
corner_radius_bottom_left = 90
'''


VIEW_H = 960                 # the visible window is drawn 1920 wide by this tall: the cut-out is about 2:1


class Scene:
    def __init__(self, script):
        self.out = [HEAD % script]

    def node(self, name, kind, parent, x, y, wd, ht, more=""):
        parent = "View" if parent == "." else "View/" + parent      # everything is inside the visible window
        self.out.append('[node name="%s" type="%s" parent="%s"]\nlayout_mode = 0\noffset_left = %d.0\noffset_top = %d.0\n'
                        'offset_right = %d.0\noffset_bottom = %d.0\n%s' % (name, kind, parent, x, y, x + wd, y + ht, more))

    def root(self, name):
        self.out.append('[node name="%s" type="Control"]\nlayout_mode = 3\nanchors_preset = 15\nanchor_right = 1.0\n'
                        'anchor_bottom = 1.0\ngrow_horizontal = 2\ngrow_vertical = 2\nscript = ExtResource("script")\n' % name)
        self.out.append('[node name="Black" type="ColorRect" parent="."]\nlayout_mode = 1\nanchors_preset = 15\n'
                        'anchor_right = 1.0\nanchor_bottom = 1.0\ncolor = Color(0, 0, 0, 1)\n')
        # the part of the monitor that shows through the cabinet's cut-out; view.gd places it from display.cfg
        self.out.append('[node name="View" type="Control" parent="."]\nlayout_mode = 0\noffset_right = 1920.0\n'
                        'offset_bottom = %d.0\nclip_contents = true\nscript = ExtResource("view")\n' % VIEW_H)
        self.picture("Sky", ".", 0, -(1080 - VIEW_H) / 2, 1920, 1080, "sky")
        for n, (x, y, wd, speed) in enumerate(((200, 150, 150, 46), (1100, 60, 96, 30), (-500, 260, 210, 70)), 1):
            self.picture("Car%d" % n, ".", x, y, wd, wd * 238 / 596, "car", 'script = ExtResource("flyer")\nspeed = %d.0\n' % speed)
    def box(self, name, parent, x, y, wd, ht):
        self.node(name, "Control", parent, x, y, wd, ht)

    def panel(self, name, parent, x, y, wd, ht, style="panel"):
        self.node(name, "Panel", parent, x, y, wd, ht, 'theme_override_styles/panel = SubResource("%s")\n' % style)

    def picture(self, name, parent, x, y, wd, ht, art, more=""):
        self.node(name, "TextureRect", parent, x, y, wd, ht,
                  'texture = ExtResource("%s")\nexpand_mode = 1\n%s' % (art, more))

    def label(self, name, parent, x, y, wd, ht, size, text, color=CREAM, align=1, font="block", outline=0, wrap=False):
        more = ('theme_override_colors/font_color = Color(%s)\ntheme_override_fonts/font = ExtResource("%s")\n'
                'theme_override_font_sizes/font_size = %d\ntext = "%s"\nhorizontal_alignment = %d\nvertical_alignment = 1\n'
                % (color, font, size, text, align))
        if outline:
            more += ('theme_override_colors/font_outline_color = Color(%s)\ntheme_override_constants/outline_size = %d\n'
                     'theme_override_colors/font_shadow_color = Color(0, 0.04, 0.15, 0.5)\n'
                     'theme_override_constants/shadow_offset_x = 0\ntheme_override_constants/shadow_offset_y = %d\n'
                     'theme_override_constants/shadow_outline_size = %d\n' % (NAVY, outline, outline // 2, outline))
        if wrap:
            more += "autowrap_mode = 3\n"
        self.node(name, "Label", parent, x, y, wd, ht, more)

    def tv(self, parent, x, y, scale):
        """The television: a clip behind the cut-out screen of tv.png (1024x768, screen at 181,117 to 842,611)."""
        s = scale
        self.box("TV", parent, x, y, 1024 * s, 768 * s)
        hole = (178 * s, 114 * s, (845 - 178) * s, (614 - 114) * s)
        self.node("Dark", "ColorRect", parent + "/TV" if parent != "." else "TV", *hole, "color = Color(0.02, 0.04, 0.1, 1)\n")
        self.node("Clip", "VideoStreamPlayer", parent + "/TV" if parent != "." else "TV", *hole,
                  'expand = true\nloop = true\nvolume_db = -80.0\nscript = ExtResource("tvscript")\n')
        self.picture("Set", parent + "/TV" if parent != "." else "TV", 0, 0, 1024 * s, 768 * s, "tv")

    def screen(self, x, y, ht):
        """The big screen: a 4:3 clip as large as the space allows, in a thin bezel that hides its square corners."""
        inset = 11
        vh = ht - 2 * inset
        vw = vh * 4 / 3.0
        self.box("TV", ".", x - (vw + 2 * inset), y, vw + 2 * inset, ht)       # x is its right edge
        self.node("Dark", "ColorRect", "TV", inset, inset, vw, vh, "color = Color(0.02, 0.04, 0.1, 1)\n")
        self.node("Clip", "VideoStreamPlayer", "TV", inset, inset, vw, vh,
                  'expand = true\nloop = true\nvolume_db = -80.0\nscript = ExtResource("tvscript")\n')
        self.node("Flash", "ColorRect", "TV", inset, inset, vw, vh, "color = Color(1, 1, 1, 0)\nmouse_filter = 2\n")
        # a sign that slides in over the bottom of the picture when a stage starts
        self.box("Banner", "TV", inset + 24, ht - 190, 860, 128)
        self.picture("Sign", "TV/Banner", 0, 0, 860, 128, "banner")
        self.label("Text", "TV/Banner", 112, 14, 640, 96, 56, "STAGE", NAVY, 0)
        self.panel("Bezel", "TV", 0, 0, vw + 2 * inset, ht, "bezel")
        wide = vw + 2 * inset
        for n, (x, y) in enumerate(((26, 26), (wide - 50, 26), (26, ht - 50), (wide - 50, ht - 50)), 1):
            self.panel("Rivet%d" % n, "TV", x, y, 24, 24, "rivet")
        for n, x in enumerate((-44, wide - 76), 1):
            self.picture("Star%d" % n, "TV", x, -30, 120, 120, "burst", "pivot_offset = Vector2(60, 60)\nmodulate = Color(1, 0.9, 0.45, 1)\n")
    def write(self, path):        open(path, "w", newline="\n").write("\n".join(self.out))


def rect(s, name, parent, x, y, wd, ht, color):
    s.node(name, "ColorRect", parent, x, y, wd, ht, "color = Color(%s)\n" % color)


GLASS = "0.04, 0.08, 0.22, 1"
# Proportions after Elvira's House of Horrors: a short score bar, the television most of the height in the
# middle, a column either side.
BAR_H = 164
BAR_Y = VIEW_H - BAR_H
CELL_CORNER = (40, 40, 40, 40)           # cell.png: how much of each corner must not stretch
CELL_EDGE = 15                           # and how thick its bezel is

# the television border, tvframe.png (384x333): how thick its sides are, and how much of each corner must not stretch
TV_BORDER = (40, 35, 40, 73)            # left, top, right, bottom
TV_CORNER = (115, 80, 115, 116)
TV_Y = 60
TV_H = BAR_Y - TV_Y + 4
# the side monitors, monitor.png: the same two things
MON_BORDER = (35, 57, 35, 37)
MON_CORNER = (100, 88, 100, 68)


def nine(s, name, parent, x, y, wd, ht, art, corner):
    s.node(name, "NinePatchRect", parent, x, y, wd, ht,
           'texture = ExtResource("%s")\npatch_margin_left = %d\npatch_margin_top = %d\npatch_margin_right = %d\n'
           'patch_margin_bottom = %d\nmouse_filter = 2\n' % ((art,) + tuple(corner)))


def television(s):
    """The 4:3 picture in the middle of the screen, in a television border stretched to fit it exactly."""
    left, top, right, bottom = TV_BORDER
    vh = TV_H - top - bottom
    vw = vh * 4 / 3.0
    wide = vw + left + right
    s.box("TV", ".", (1920 - wide) / 2, TV_Y, wide, TV_H)
    s.node("Dark", "ColorRect", "TV", left - 4, top - 4, vw + 8, vh + 8, "color = Color(0.02, 0.04, 0.1, 1)\n")
    s.node("Clip", "VideoStreamPlayer", "TV", left - 4, top - 4, vw + 8, vh + 8,
           'expand = true\nloop = true\nvolume_db = -80.0\nscript = ExtResource("tvscript")\n')
    s.node("Flash", "ColorRect", "TV", left - 4, top - 4, vw + 8, vh + 8, "color = Color(1, 1, 1, 0)\nmouse_filter = 2\n")
    # an award or a new stage takes the picture over for a moment: three lines over a darkened picture
    s.box("Card", "TV", left - 4, top - 4, vw + 8, vh + 8)
    rect(s, "Dim", "TV/Card", 0, 0, vw + 8, vh + 8, "0.03, 0.06, 0.2, 0.78")
    s.label("Top", "TV/Card", 40, vh * 0.20, vw - 72, 80, 54, "", TEAL)
    s.label("Big", "TV/Card", 40, vh * 0.33, vw - 72, 200, 150, "", YELLOW, 1, "block", 14)
    s.label("Bottom", "TV/Card", 40, vh * 0.62, vw - 72, 160, 50, "", CREAM, 1, "block", 0, True)
    # before the first launch the player chooses an episode here: a gliding row of cards (slides/menu.gd builds them)
    s.node("Menu", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nscript = ExtResource("menu")\n')
    s.picture("Back", "TV/Menu", -60, -115, vw + 510, (vw + 510) * 1080 / 1920.0, "menu_back")
    rect(s, "Dim", "TV/Menu", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.3")
    s.label("Title", "TV/Menu", 0, 6, vw + 8, 62, 44, "Choose your episode", ORANGE, 1, "hand")
    s.label("Who", "TV/Menu", 0, 62, vw + 8, 54, 44, "", CREAM, 1, "block", 10)
    s.node("Strip", "Control", "TV/Menu", 0, 142, vw + 8, 360)
    s.label("Blurb", "TV/Menu", 40, 528, vw - 72, 44, 27, "", CREAM)
    s.label("How", "TV/Menu", 0, vh - 54, vw + 8, 40, 21, "FLIPPERS CHOOSE  -  BOTH TOGETHER LOCK IN  -  LAUNCH TO START", TEAL)
    s.label("Count", "TV/Menu", vw - 170, 14, 150, 40, 22, "", TEAL, 2)
    rect(s, "Land", "TV/Menu", 0, 0, vw + 8, vh + 8, "1, 1, 1, 0")
    # the end-of-ball bonus, counted out a line at a time (slides/bonus.gd builds the lines)
    s.node("Bonus", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nvisible = false\nscript = ExtResource("bonus")\n')
    s.picture("Back", "TV/Bonus", -150, -115, vw + 510, (vw + 510) * 1080 / 1920.0, "menu_back")
    rect(s, "Dim", "TV/Bonus", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.62")
    s.label("Title", "TV/Bonus", 0, 10, vw + 8, 70, 50, "End of ball", ORANGE, 1, "hand")
    s.node("Rows", "Control", "TV/Bonus", 90, 100, vw - 172, 330)
    s.label("TotalHead", "TV/Bonus", 0, vh - 178, vw + 8, 40, 26, "BONUS", TEAL)
    s.label("Total", "TV/Bonus", 0, vh - 146, vw + 8, 120, 96, "0", YELLOW, 1, "block", 12)
    rect(s, "Flash", "TV/Bonus", 0, 0, vw + 8, vh + 8, "1, 1, 1, 0")
    # a record: the player enters three initials (slides/initials.gd)
    s.node("Initials", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nvisible = false\nscript = ExtResource("initials")\n')
    s.picture("Back", "TV/Initials", -150, -115, vw + 510, (vw + 510) * 1080 / 1920.0, "menu_back")
    rect(s, "Dim", "TV/Initials", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.62")
    s.label("Title", "TV/Initials", 0, 10, vw + 8, 70, 54, "New record!", ORANGE, 1, "hand")
    s.label("Who", "TV/Initials", 0, 84, vw + 8, 50, 38, "", CREAM, 1, "block", 8)
    s.label("Boards", "TV/Initials", 60, 138, vw - 112, 84, 26, "", TEAL, 1, "block", 0, True)
    for n in range(3):
        lx = (vw + 8) / 2 - 240 + n * 170
        s.label("L%d" % (n + 1), "TV/Initials", lx, 236, 140, 190, 170, "", YELLOW, 1, "block", 14)
        rect(s, "U%d" % (n + 1), "TV/Initials", lx + 10, 430, 120, 10, "1, 0.86, 0.3, 1")
    s.label("Hint", "TV/Initials", 0, vh - 96, vw + 8, 80, 23, "FLIPPERS CHANGE THE LETTER\nLAUNCH ENTERS IT", TEAL)
    # a game begins: the logo bursts in over the opening (slides/intro.gd)
    s.node("Intro", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nvisible = false\nscript = ExtResource("intro")\n')
    rect(s, "Dim", "TV/Intro", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.45")
    s.picture("Burst", "TV/Intro", (vw + 8) / 2 - 300, (vh + 8) / 2 - 340, 600, 600, "burst")
    s.picture("Logo", "TV/Intro", (vw + 8) / 2 - 330, (vh + 8) / 2 - 210, 660, 300, "logo", "stretch_mode = 5\n")
    s.label("Who", "TV/Intro", 0, (vh + 8) / 2 + 150, vw + 8, 70, 56, "", YELLOW, 1, "block", 12)
    rect(s, "Flash", "TV/Intro", 0, 0, vw + 8, vh + 8, "1, 1, 1, 0")
    # a saved player says who they are (slides/who.gd)
    s.node("Who", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nvisible = false\nscript = ExtResource("who")\n')
    s.picture("Back", "TV/Who", -150, -115, vw + 510, (vw + 510) * 1080 / 1920.0, "menu_back")
    rect(s, "Dim", "TV/Who", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.62")
    s.label("Title", "TV/Who", 0, 10, vw + 8, 70, 54, "Who is playing?", ORANGE, 1, "hand")
    s.node("Rows", "Control", "TV/Who", 170, 96, vw - 332, 420, "clip_contents = true\n")
    s.label("Arrow", "TV/Who", 96, 96 + 210 - 40, 70, 80, 54, ">", YELLOW, 1, "block", 8)
    s.label("Hint", "TV/Who", 0, vh - 96, vw + 8, 80, 23, "FLIPPERS CHOOSE\nBOTH TOGETHER TO PICK", TEAL)
    # attract: the high score boards take turns with the opening (slides/boards.gd)
    s.node("Boards", "Control", "TV", left - 4, top - 4, vw + 8, vh + 8, 'clip_contents = true\nvisible = false\nscript = ExtResource("boards")\n')
    s.picture("Back", "TV/Boards", -150, -115, vw + 510, (vw + 510) * 1080 / 1920.0, "menu_back")
    rect(s, "Dim", "TV/Boards", 0, 0, vw + 8, vh + 8, "0.03, 0.05, 0.18, 0.62")
    s.label("Title", "TV/Boards", 0, 14, vw + 8, 76, 56, "", ORANGE, 1, "hand")
    s.node("Rows", "Control", "TV/Boards", 70, 130, vw - 132, 400)
    nine(s, "Set", "TV", 0, 0, wide, TV_H, "tvframe", TV_CORNER)
    s.picture("Antenna", "TV", (wide - 208) / 2, -58, 208, 64, "antenna")
    return (1920 - wide) / 2


class Monitor:
    """A side monitor: dark glass, what it shows, and its stretched border on top."""

    def __init__(self, s, name, x, y, wd, ht):
        self.s, self.name, self.size = s, name, (wd, ht)
        left, top, right, bottom = MON_BORDER
        s.box(name, ".", x, y, wd, ht)
        rect(s, "Glass", name, left - 4, top - 4, wd - left - right + 8, ht - top - bottom + 8, GLASS)
        self.x, self.y = left + 14, top + 6                      # where what it shows starts
        self.wd, self.ht = wd - left - right - 28, ht - top - bottom - 12

    def close(self):
        nine(self.s, "Set", self.name, 0, 0, self.size[0], self.size[1], "monitor", MON_CORNER)


DOTS = 8                                 # episode dots a score screen has room for
BAR_SCREENS = ((79, 26, 371, 150), (525, 26, 825, 150), (986, 26, 1290, 150), (1469, 27, 1789, 151))   # in scorebar.png, 1920x176


def score_bar(s, texts=None):
    """The console along the bottom, one generated piece with a screen built in for each player. hud.gd fills them in."""
    s.box("Bar", ".", 0, BAR_Y, 1920, BAR_H)
    k = BAR_H / 176.0
    for n, (x0, y0, x1, y1) in enumerate(BAR_SCREENS, 1):
        cell = "Bar/P%d" % n
        wd, ht = x1 - x0, (y1 - y0) * k
        s.box("P%d" % n, "Bar", x0, y0 * k, wd, ht)
        rect(s, "Glass", cell, -4, -4, wd + 8, ht + 8, GLASS)
        if texts:
            s.label("Text", cell, 0, 0, wd, ht, 46, texts[n - 1], YELLOW if n < 3 else TEAL)
        else:
            s.label("Num", cell, 16, 3, 130, 22, 18, "PLAYER %d" % n, TEAL, 0)
            s.label("Ball", cell, 0, 3, wd - 16, 22, 18, "BALL 1", TEAL, 2)
            s.label("Score", cell, 6, 22, wd - 12, ht - 42, 50, "", CREAM)
            for d in range(1, DOTS + 1):       # one per episode this player has won, in that episode's colour
                s.panel("D%d" % d, cell, wd / 2 - DOTS * 10 + (d - 1) * 20 + 3, ht - 20, 14, 14, "dot")
    s.picture("Art", "Bar", 0, 0, 1920, BAR_H, "scorebar", "mouse_filter = 2\n")

def hud(path):
    """The television in the middle, George's buttons to its left, three tiles to its right, the score bar below."""
    s = Scene("res://slides/hud.gd")
    s.root("Base")
    edge = television(s)
    col = edge - 10

    # left column: George's six buttons, the meter that lights an episode (no logo: the backglass carries it)
    m = Monitor(s, "George", 4, 6, col, BAR_Y - 6 + 2)
    s.label("Title", "George", m.x, m.y + 6, m.wd, 70, 33, "Push the buttons, George!", ORANGE, 1, "hand")
    cell = m.wd / 3.0
    s.box("Buttons", "George", m.x, m.y + 84, m.wd, 300)
    for n, letter in enumerate("GEORGE", 1):
        b = "George/Buttons/B%d" % n
        s.box("B%d" % n, "George/Buttons", ((n - 1) % 3) * cell, ((n - 1) // 3) * 150, cell, 150)
        s.picture("Burst", b, cell / 2 - 86, -14, 172, 172, "burst", "pivot_offset = Vector2(86, 86)\n")
        s.picture("Dome", b, cell / 2 - 62, 24, 124, 98, "button")
        s.label("Letter", b, cell / 2 - 62, 16, 124, 90, 66, letter, CREAM, 1, "block", 10)
    s.label("Hint", "George", m.x, m.y + 380, m.wd, 92, 21, "", CREAM, 1, "block", 0, True)
    # ball locks: a dome for each place a ball can be locked, lit when one is, and what to do about it
    s.box("Locks", "George", m.x, m.y + 484, m.wd, m.ht - 484)
    s.label("Head", "George/Locks", 0, 0, m.wd, 28, 21, "BALL LOCKS", TEAL, 1)
    for n in range(2):
        lx = m.wd * (0.27 + 0.46 * n)
        d = "George/Locks/L%d" % (n + 1)
        s.box("L%d" % (n + 1), "George/Locks", lx - 70, 30, 140, 108)
        s.picture("Ring", d, 70 - 62, -8, 124, 124, "burst", "pivot_offset = Vector2(62, 62)\nmodulate = Color(1, 1, 1, 0)\n")
        s.picture("Dome", d, 70 - 46, 6, 92, 72, "button")
        s.label("Name", d, 0, 80, 140, 26, 18, ("SCOOP", "SAUCER")[n], CREAM, 1)
    s.label("Note", "George/Locks", 0, 140, m.wd, m.ht - 484 - 140, 20, "", CREAM, 1, "block", 0, True)
    m.close()

    # right column: three tiles, each one thing to know - what is on, what to shoot, what it is worth
    tall = (BAR_Y - 2) / 3.0
    for n, (name, head) in enumerate((("Now", "NOW SHOWING"), ("Goal", "SHOOT"), ("Worth", "EPISODE VALUE"))):
        m = Monitor(s, name, 1920 - col - 4, 2 + n * tall, col, tall - 4)
        s.label("Head", name, m.x, m.y, m.wd, 26, 20, head, TEAL, 0)
        if name == "Now":
            s.label("Clock", name, m.x, m.y - 2, m.wd, 30, 26, "", ORANGE, 2)
            s.label("Main", name, m.x, m.y + 26, m.wd, 56, 40, "", ORANGE, 0, "hand")
            s.label("Sub", name, m.x, m.y + 84, m.wd, m.ht - 84, 24, "", CREAM, 0, "block", 0, True)
        elif name == "Goal":
            s.label("Main", name, m.x, m.y + 28, m.wd, m.ht - 28, 28, "", CREAM, 0, "block", 0, True)
        else:
            s.label("Main", name, m.x, m.y + 26, m.wd, 66, 50, "0", YELLOW, 0)
            s.label("Sub", name, m.x, m.y + 94, m.wd, m.ht - 94, 24, "", TEAL, 0, "block", 0, True)
        m.close()

    score_bar(s)
    s.write(path)


def attract(path):
    s = Scene("res://slides/attract.gd")
    s.root("Attract")
    television(s)
    score_bar(s, ("PRESS", "START", "FREE", "PLAY"))
    s.write(path)


hud(sys.argv[1] + "/base.tscn")
attract(sys.argv[1] + "/attract.tscn")
