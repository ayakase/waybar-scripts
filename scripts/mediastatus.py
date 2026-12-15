#!/usr/bin/env python3
import json
import sys
import gi

gi.require_version('Playerctl', '2.0')
from gi.repository import Playerctl, GLib

class MediaStatusMonitor:
    def __init__(self):
        self.manager = Playerctl.PlayerManager()
        self.last_output = None
        self.manager.connect('name-appeared', self.on_player_appeared)
        self.manager.connect('player-vanished', self.on_player_vanished)

        for name in self.manager.props.player_names:
            self.init_player(name)

    def init_player(self, name):
        try:
            player = Playerctl.Player.new_from_name(name)
            player.connect('playback-status', self.on_playback_change)
            player.connect('metadata', self.on_metadata_change)
            self.manager.manage_player(player)
        except Exception:
            pass

    def on_player_appeared(self, mgr, name):
        self.init_player(name)
        self.emit_update()

    def on_player_vanished(self, mgr, player):
        self.emit_update()

    def on_playback_change(self, player, status):
        self.emit_update()

    def on_metadata_change(self, player, metadata):
        self.emit_update()

    def get_state(self):
        players = self.manager.props.players
        if not players:
            return {
                'text': '󰝛 No media',
                'tooltip': 'No media playing',
                'class': 'stopped'
            }

        player = players[0]
        status = player.props.status
        title = player.get_title() or ''
        artist = player.get_artist() or ''
        player_name = player.props.player_name or ''

        if not title or status == 'Stopped':
            return {
                'text': '󰝛 No media',
                'tooltip': f'Player: {player_name}\nStatus: Stopped',
                'class': 'stopped'
            }

        icon = '' if status == 'Playing' else ''

        # Trim title to ~10 chars with ellipsis if longer
        if len(title) > 10:
            disp_title = title[:9] + '…'
        else:
            disp_title = title

        cls = 'playing' if status == 'Playing' else 'paused'
        tt_parts = [title]
        if artist:
            tt_parts.append(f"by: {artist}")
        if player_name:
            tt_parts.append(f"Player: {player_name}")

        return {
            'text': f"{icon}  {disp_title}",
            'tooltip': '\n'.join(tt_parts),
            'class': cls
        }

    def emit_update(self):
        data = json.dumps(self.get_state(), ensure_ascii=False)
        if data != self.last_output:
            self.last_output = data
            sys.stdout.write(data + '\n')
            sys.stdout.flush()

    def run(self):
        self.emit_update()
        loop = GLib.MainLoop()
        try:
            loop.run()
        except (KeyboardInterrupt, SystemExit):
            pass

if __name__ == '__main__':
    monitor = MediaStatusMonitor()
    monitor.run()
