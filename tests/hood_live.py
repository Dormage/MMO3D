"""Two live Godot clients, one disposable Rust database. Run from repo root:
GODOT=/path/to/godot python3 tests/hood_live.py [--shots]
"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

import compare_deep_live as live


def prepare(tmp, port, maps):
    base = tmp/'backend_v2'
    (base/'world-edits').mkdir(parents=True)
    shutil.copytree(maps, base/'maps')
    for part in ['project.godot', '.godot', 'game.tscn', 'map.tscn', 'shaders', 'scenes',
                 'scripts', 'tools', 'player.tscn', 'data', 'assets', 'voice_source',
                 'backend_v2/admin', 'backend_v2/data']:
        (tmp/part).symlink_to(live.ROOT/part)
    with live.server(tmp, port) as api:
        for i, name in enumerate(['Amber', 'Mica']):
            assert api('api/create-account', dict(username=f'HoodScout{i}', password='arena_test',
                                                  characterName=name))['ok']
    catalog = json.loads((tmp/'data/equipment.json').read_text())

    def item(uid, key, tier):
        return dict(uid=uid, key=key, count=1, tier=tier, definition=catalog[key]['tiers'][str(tier)]['id'])

    slots = {'main_hand': item(1, 'arming_sword', 1)}
    for t in range(1, 7):
        slots[str(t)] = item(1+t, 'leather_helmet', t)
    with sqlite3.connect(tmp/'players.sqlite') as db:
        hero, = db.execute("SELECT id FROM characters WHERE name='Amber'").fetchone()
        db.execute('INSERT OR REPLACE INTO character_inventory VALUES(?,1,?)',
                   (hero, json.dumps(dict(rev=1, serial=7, slots=slots))))
    return hero


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--shots', action='store_true', help='Run with a display and save screenshots')
    parser.add_argument('--hover', action='store_true', help='Hover the head slot during --shots')
    parser.add_argument('--maps', type=Path, default=live.BACKEND/'maps',
                        help='Copy a previous run’s backend_v2/maps to reuse validated navigation')
    args = parser.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix='hood-live-'))
    print('Logs and captures in', tmp, flush=True)
    port = live.free_port()
    hero = prepare(tmp, port, args.maps)
    with live.server(tmp, port), ExitStack() as stack:
        clients = []
        for i in range(2):
            log = tmp/f'client{i}.log'
            env = dict(os.environ, HOOD_TEST=str(tmp), **{
                f'XDG_{key}_HOME': str(tmp/f'client{i}'/key) for key in ('DATA', 'CONFIG', 'CACHE')})
            cmd = [os.getenv('GODOT', 'godot'), *([] if args.shots else ['--headless']),
                   '--audio-driver', 'Dummy', '--windowed', '--resolution', '1280x720', '--max-fps', '45',
                   '--script', 'tests/test_hood_live.gd', '--', f'--server=ws://127.0.0.1:{port}',
                   '--region=town', '--temporary-bag', *(['--observer'] if i else []), *(['--hover'] if args.hover else [])]
            clients.append((stack.enter_context(live.process(cmd, log, env=env)), log))
        for child, log in clients:
            result = child.wait(timeout=110)
            output = log.read_text()
            print('\n'.join(line for line in output.splitlines() if line.startswith('HOOD')))
            assert result == 0 and 'HOOD PASS' in output and 'ERROR:' not in output, log
    with sqlite3.connect(tmp/'players.sqlite') as db:
        snapshot, = db.execute('SELECT snapshot FROM character_inventory WHERE character_id=?', (hero,)).fetchone()
        slots = json.loads(snapshot)['slots']
        assert 'helmet' not in slots
        assert sorted(v['tier'] for v in slots.values() if v['key'] == 'leather_helmet') == list(range(1, 7))
        print('PASS: all six hoods returned to the bag')


if __name__ == '__main__':
    main()
