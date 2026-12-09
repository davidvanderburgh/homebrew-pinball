"""The seven character episodes and the picker that chooses between them, on virtual hardware."""
from test_space_car import GEORGE, SpaceCarCase

EPISODES = (("space_car", "THE SPACE CAR", "l_george"), ("shopping", "SHOPPING SPREE", "l_jane"),
            ("concert", "THE BIG CONCERT", "l_judy"), ("science", "SCIENCE FAIR", "l_elroy"),
            ("walkies", "WALKIES", "l_astro"), ("cleaning", "SPRING CLEANING", "l_rosie"),
            ("repairs", "REPAIR JOB", "l_orbitty"))
SWITCH = {"scoop": "s_scoop", "captive": "s_captive_ball", "orbit_left": "s_orbit_left", "ramp": "s_ramp",
          "loop": "s_elroy_loop", "saucer": "s_saucer", "orbit_right": "s_orbit_right"}


class EpisodeCase(SpaceCarCase):

    def begin(self, index, turn=None):
        """A ball in play and episode `index` started; `turn` fixes its middle stage's draw."""
        self.ball_in_play()
        self.player["episode_pick"] = index
        for target in GEORGE:
            self.tap(target, 0.2)
        self.scoop()
        if turn is not None:
            self.player["%s_picks" % EPISODES[index][0]] = [None, turn]

    def shoot(self, shot):
        if shot in ("scoop", "saucer"):                 # a ball lands there and the game kicks it out
            self.hit_switch_and_run(SWITCH[shot], 5)
        else:
            self.tap(SWITCH[shot], 0.3)

    def play_out(self):
        """Shoot whatever is lit, never the same shot twice running, until the episode is over."""
        last = None
        for _ in range(200):               # a timed stage runs its whole clock: 20 s of shots
            if self.player["episode_on"] != 1:
                return
            lit = [s for s in (self.player["episode_lit"] or "").split(",") if s]
            choice = next((s for s in lit if s != last), lit[0] if lit else None)
            if choice is None:
                self.advance_time_and_run(1)
                continue
            last = choice
            self.shoot(choice)
            if self.player["episode_time"] and self.player["episode_time"] > 0 and self.player["episode_stage"] == 1:
                self.advance_time_and_run(1)
        self.fail("the episode never ended")


class TestPicker(EpisodeCase):

    def test_the_first_episode_is_next_and_a_slingshot_moves_on(self):
        self.ball_in_play()
        self.assertEqual("THE SPACE CAR", self.player["episode_next"])
        self.tap("s_sling_left", 0.2)
        self.assertEqual("SHOPPING SPREE", self.player["episode_next"])
        self.tap("s_sling_right", 0.2)
        self.assertEqual("THE BIG CONCERT", self.player["episode_next"])

    def test_a_slingshot_does_not_change_the_episode_while_one_runs(self):
        self.begin(2)
        self.tap("s_sling_left", 0.2)
        self.assertEqual("THE BIG CONCERT", self.player["episode_title"])
        self.assertEqual(2, self.player["episode_pick"])


class TestEveryEpisode(EpisodeCase):
    """One test per episode and middle stage, each on its own fresh machine (made below)."""

    def starts(self, index):
        mode, title, _ = EPISODES[index]
        self.begin(index)
        self.assertEqual(1, self.player["episode_on"])
        self.assertEqual(title, self.player["episode_title"])
        self.assertEqual("running", self.player["%s_state" % mode])

    def wins(self, index, turn):
        mode, title, _ = EPISODES[index]
        self.begin(index, turn)
        self.play_out()
        self.assertEqual("won", self.player["%s_state" % mode])
        self.assertEqual(1, self.player["episodes_won"])
        self.assertGreater(self.player["score"], 100000)
        self.assertEqual(self.machine.modes[mode].color, self.player["episodes_done"])
        self.assertNotEqual(title, self.player["episode_next"])     # the picker moved on to one not yet won


def _add(index, mode):
    setattr(TestEveryEpisode, "test_the_scoop_starts_%s" % mode, lambda self: self.starts(index))
    for turn in (0, 1):
        setattr(TestEveryEpisode, "test_%s_can_be_won_with_middle_stage_%d" % (mode, turn + 1),
                lambda self, turn=turn: self.wins(index, turn))


for _index, (_mode, _title, _lamp) in enumerate(EPISODES):
    _add(_index, _mode)