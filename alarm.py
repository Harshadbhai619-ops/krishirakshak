"""Alarm/deterrent sound playback.

Plays a different sound per animal, non-blocking, with a hard stop after N seconds.
Falls back silently if the machine has no audio device (e.g. headless server).
"""

import os
import threading
import time

AUDIO_OK = True
try:
    import pygame
except Exception:  # pragma: no cover
    AUDIO_OK = False


class AlarmPlayer:
    def __init__(self, cfg, base_dir="."):
        a = cfg["alarm"]
        self.enabled = bool(a.get("enabled", True))
        self.sounds_dir = os.path.join(base_dir, a.get("sounds_dir", "static/sounds"))
        self.volume = float(a.get("volume", 0.9))
        self.duration = float(a.get("duration_seconds", 6))
        self.sound_map = a.get("sound_map", {}) or {}
        self._lock = threading.Lock()
        self._playing_until = 0.0
        self.ready = False

        if AUDIO_OK:
            try:
                pygame.mixer.init()
                self.ready = True
            except Exception as e:
                print(f"[alarm] no audio device ({e}); alarm will be logged only")
        else:
            print("[alarm] pygame not installed; alarm will be logged only")

    def _file_for(self, label):
        name = self.sound_map.get(label) or self.sound_map.get("default", "siren.wav")
        path = os.path.join(self.sounds_dir, name)
        if os.path.exists(path):
            return path
        fallback = os.path.join(self.sounds_dir, self.sound_map.get("default", "siren.wav"))
        return fallback if os.path.exists(fallback) else None

    @property
    def is_playing(self):
        return time.time() < self._playing_until

    def trigger(self, label="default"):
        """Start the deterrent sound for `label`. Returns True if it actually played."""
        if not self.enabled or not self.ready:
            return False
        with self._lock:
            if self.is_playing:
                return False
            path = self._file_for(label)
            if not path:
                print(f"[alarm] no sound file found for '{label}'")
                return False
            self._playing_until = time.time() + self.duration

        threading.Thread(target=self._play, args=(path,), daemon=True).start()
        return True

    def _play(self, path):
        try:
            snd = pygame.mixer.Sound(path)
            snd.set_volume(self.volume)
            ch = snd.play(loops=-1)
            time.sleep(self.duration)
            if ch:
                ch.fadeout(300)
        except Exception as e:
            print(f"[alarm] playback failed: {e}")
        finally:
            self._playing_until = 0.0

    def stop(self):
        if self.ready:
            try:
                pygame.mixer.stop()
            except Exception:
                pass
        self._playing_until = 0.0
