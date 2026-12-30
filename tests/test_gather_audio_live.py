"""Run three independent Godot clients against a disposable loopback Rust server."""
import argparse
import os
import shutil
import sqlite3
import tempfile
from contextlib import ExitStack
from pathlib import Path

from compare_deep_live import BACKEND, ROOT, free_port, process, server


def prepare(tmp, port):
    base = tmp / 'backend_v2'
    edits = base / 'world-edits'
    edits.mkdir(parents=True)
    shutil.copytree(BACKEND / 'maps', base / 'maps')
    shutil.copy(BACKEND / 'tests/world-edits/wetlands.json', edits)
    for part in ['project.godot', '.godot', 'game.tscn', 'map.tscn', 'shaders', 'scenes',
                 'scripts', 'tools', 'player.tscn', 'data', 'assets', 'voice_source',
                 'backend_v2/admin', 'backend_v2/data']:
        (tmp / part).symlink_to(ROOT / part)
    with server(tmp, port) as api:
        world = api('api/world/wetlands')
        layout, resources = world['layout'], world['resources']
        settings = {k: dict(v, count=0) for k, v in layout['settings'].items()}
        api('api/world/wetlands/save', dict(settings=settings, revision=layout['revision'],
                                            sites={}, paint={}, areas=[]))
        settings = {k: dict(v, count=int(k in ('wood', 'ore')), respawnSeconds=60)
                    for k, v in resources['settings'].items()}
        for site in layout['sites']:
            x, z = site['x'], site['z']
            try:
                api('api/world/wetlands/resources', dict(settings=settings, revision=resources['revision'],
                    sites=dict(wood=[[x-3, z-2]], ore=[[x+3, z-2]], chest=[]), areas=[]))
                break
            except RuntimeError as error:
                if 'clear resource ground' not in str(error):
                    raise
        else:
            raise RuntimeError('No suitable gathering sites')
        for i, name in enumerate(['Forester', 'Prospector', 'Listener']):
            assert api('api/create-account', dict(username='GatherTest'+str(i), password='arena_test',
                                                   characterName=name))['ok']
    with sqlite3.connect(tmp / 'players.sqlite') as db:
        db.execute("""UPDATE characters SET region='wetlands', x=?1,z=?2,height=?3,
                      end_x=?1,end_z=?2,end_height=?3,progress=0""",
                   [round(site[k]*1000) for k in ('x', 'z', 'height')])
        return dict(db.execute('SELECT name,id FROM characters'))


def run(tmp, port, heroes, tier):
    with server(tmp, port) as api, ExitStack() as stack:
        for name, tool in [('Forester', 'woodcutting_axe'), ('Prospector', 'pickaxe')]:
            api('api/give-item', dict(characterId=heroes[name], key=tool, tier=tier, count=1))
        clients = []
        for i, fps in enumerate([60, 45, 30]):
            log = tmp / f'client{i}.log'
            env = dict(os.environ, **{'XDG_'+s+'_HOME': str(tmp/f'client{i}'/s)
                                      for s in ('DATA', 'CONFIG', 'CACHE')})
            cmd = [os.getenv('GODOT', 'godot'), '--headless', '--max-fps', str(fps), '--script',
                   'tests/test_gather_audio_live.gd', '--', f'--server=ws://127.0.0.1:{port}',
                   '--region=wetlands', '--temporary-bag', f'--slot={i}', f'--tier={tier}', f'--folder={tmp}']
            clients.append((stack.enter_context(process(cmd, log, env=env)), log))
        for child, log in clients:
            code = child.wait(timeout=70)
            lines = log.read_text().splitlines()
            print(log.name, code, *[s for s in lines if s.startswith(('RESULT', 'BAD ', 'ERROR:', 'SCRIPT ERROR:'))][:10], flush=True)
        timelines = []
        for child, log in clients:
            assert child.returncode == 0 and 'RESULT PASS' in log.read_text() and 'ERROR:' not in log.read_text(), log
            # Key by resource action and server swing, since concurrent effects
            # can land in a different order within one rendered frame.
            events = {}
            for line in log.read_text().splitlines():
                if line.startswith('CUE '):
                    _, cue, timestamp, phase, channel, start = line.split()
                    events[cue, start] = int(timestamp)
            assert len(events) == 23 and (not timelines or events.keys() == timelines[0].keys()), log
            timelines.append(events)
        spans = {}
        for cue, tick in timelines[0]:
            times = [trace[cue, tick] for trace in timelines]
            spans[cue] = max(spans.get(cue, 0), max(times)-min(times))
        print('Worst spread across clients (ms)', spans)
        assert max(spans.values()) < 100, spans


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tier', type=int, choices=range(1, 7), default=6)
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix='gather-audio-'))
    print('Logs in', folder, flush=True)
    port = free_port()
    roster = prepare(folder, port)
    print('Ready', roster, flush=True)
    run(folder, port, roster, args.tier)
