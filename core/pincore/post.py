"""An up post on the orbit: it rises to stop a ball there, so the ball drops into what is below it
(the top lanes and the pop bumpers) and does not run on round the orbit.

    mode_settings:
      post:
        coil: c_up_post
        shots: [orbit_left, orbit_right]    # the shots that send a ball to it
        seconds: 2.5                        # how long it stays up for one ball
        most: 12                            # and the longest it is ever held at a stretch

It is down unless one of two things has it up:
  - a skill shot is on (pincore.skill): up from the launch until `seconds` after the skill shot ends,
    so the launched ball falls to the lanes;
  - one of `shots` is made while a mode wants the ball fed there: up for `seconds`.

A mode wants that with `feed_top: true` in its own mode_settings, for as long as it runs. An episode
can ask for one stage only: `feed_top = True` on the Stage class (pincore.staged).
"""


class Post:

    def __init__(self, mode, settings):
        self.mode, self.settings = mode, settings
        self.coil = mode.machine.coils[settings["coil"]]
        self.raised = False
        self.seconds = float(settings.get("seconds", 2.5))
        self.most = float(settings.get("most", 12))
        mode.add_mode_event_handler("skill_shot_on", self._skill_on)
        mode.add_mode_event_handler("skill_shot_off", self._skill_off)
        for shot in settings.get("shots", ()):
            mode.add_mode_event_handler("shot_" + shot, self._shot)

    def wanted(self):
        """Does a running mode, or the stage an episode is on, want the ball fed to the top?"""
        for mode in self.mode.machine.mode_controller.active_modes:
            if (mode.config.get("mode_settings") or {}).get("feed_top") or getattr(getattr(mode, "stage", None), "feed_top", False):
                return True
        return False

    def up(self, seconds):
        if not self.raised:
            self.raised = True
            self.coil.enable()
        self.mode.delay.reset(name="post_down", ms=int(min(seconds, self.most) * 1000), callback=self.down)

    def down(self):
        self.mode.delay.remove("post_down")
        if self.raised:
            self.raised = False
            self.coil.disable()

    stop = down

    def _skill_on(self, **kwargs):
        self.up(self.most)

    def _skill_off(self, **kwargs):
        if self.raised:
            self.up(self.seconds)       # the launched ball may still be on its way round

    def _shot(self, **kwargs):
        if self.wanted():
            self.up(self.seconds)
