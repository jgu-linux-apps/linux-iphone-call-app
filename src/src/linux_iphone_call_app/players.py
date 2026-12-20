"""Pause media players during calls (MPRIS) and read GNOME's Do Not Disturb state.

Only players that were actually *playing* are paused, and only those are resumed after
the call, so a player the user had paused themselves stays paused.
"""
from gi.repository import Gio, GLib

MPRIS_PREFIX = "org.mpris.MediaPlayer2."
MPRIS_PATH = "/org/mpris/MediaPlayer2"
PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"


class MediaPauser:
    def __init__(self):
        self.paused = []        # bus names we paused and should resume

    def _bus(self):
        return Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def _call(self, bus, name, iface, method, params=None, timeout=1500):
        return bus.call_sync(name, MPRIS_PATH, iface, method, params, None,
                             Gio.DBusCallFlags.NONE, timeout, None)

    def players(self):
        try:
            bus = self._bus()
            names = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                  "ListNames", None, None, Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
        except GLib.Error:
            return []
        return [n for n in names if n.startswith(MPRIS_PREFIX)]

    def pause_all(self):
        """Pause every playing player. Safe to call repeatedly during one call."""
        try:
            bus = self._bus()
        except GLib.Error:
            return
        for name in self.players():
            if name in self.paused:
                continue
            try:
                st = self._call(bus, name, "org.freedesktop.DBus.Properties", "Get",
                                GLib.Variant("(ss)", (PLAYER_IFACE, "PlaybackStatus"))).unpack()[0]
                if st != "Playing":
                    continue
                self._call(bus, name, PLAYER_IFACE, "Pause")
                self.paused.append(name)
            except GLib.Error as e:
                print("mpris pause", name, e.message)

    def resume(self):
        names, self.paused = self.paused, []
        if not names:
            return
        try:
            bus = self._bus()
        except GLib.Error:
            return
        for name in names:
            try:
                st = self._call(bus, name, "org.freedesktop.DBus.Properties", "Get",
                                GLib.Variant("(ss)", (PLAYER_IFACE, "PlaybackStatus"))).unpack()[0]
                if st == "Paused":          # not if the user stopped it or started it again
                    self._call(bus, name, PLAYER_IFACE, "Play")
            except GLib.Error as e:
                print("mpris resume", name, e.message)


def do_not_disturb():
    """True when GNOME's Do Not Disturb is on (notification banners turned off)."""
    try:
        src = Gio.SettingsSchemaSource.get_default()
        if not src or not src.lookup("org.gnome.desktop.notifications", True):
            return False
        return not Gio.Settings.new("org.gnome.desktop.notifications").get_boolean("show-banners")
    except Exception:
        return False
