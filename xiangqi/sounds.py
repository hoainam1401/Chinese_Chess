"""Synthesized sound effects with graceful fallback when audio is unavailable."""

import math
from array import array

import pygame


class SoundManager:
    def __init__(self):
        self.enabled = self.muted = False
        self.sounds = {}
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            rate = pygame.mixer.get_init()[0]
            specs = {
                "select": [(680, .045, 680)], "move": [(360, .07, 300)],
                "capture": [(300, .09, 180), (170, .12, 90)],
                "check": [(740, .08, 740), (880, .12, 660)],
                "win": [(523, .12, 523), (659, .12, 659), (784, .12, 784), (1047, .28, 1047)],
                "undo": [(320, .07, 220), (220, .07, 160)], "click": [(620, .035, 620)],
                "error": [(150, .12, 110)],
            }
            for name, notes in specs.items():
                samples = array("h")
                for freq, duration, end_freq in notes:
                    total = max(1, int(rate * duration))
                    for i in range(total):
                        p = i / total
                        value = int(32767 * .28 * min(1.0, i / max(1, rate * .004))
                                    * (1.0 - p) ** 1.7
                                    * math.sin(2 * math.pi * (freq + (end_freq - freq) * p) * i / rate))
                        samples.extend((value, value))
                self.sounds[name] = pygame.mixer.Sound(buffer=samples.tobytes())
                self.sounds[name].set_volume(.35)
            self.enabled = True
        except Exception:
            self.enabled = False

    def play(self, name):
        if self.enabled and not self.muted:
            sound = self.sounds.get(name)
            if sound is not None:
                try:
                    sound.play()
                except Exception:
                    pass

    def toggle_mute(self):
        self.muted = not self.muted
        return not self.muted

    @property
    def label(self):
        return "Sound: On" if self.enabled and not self.muted else "Sound: Off"
