"""Place all six chests through the admin API of a disposable world, then let a
real client loot them: collect all, drag, double-click, and one left behind to
despawn after its minute. Runs for about 100 seconds.

    python3 tests/chest_live.py [--shots DIR] [--maps DIR] [--server BINARY]

Nothing touches the real save or the real world edits. --shots needs a display.
The server rebuilds stale map geometry first; --maps keeps that work between runs.
"""
import argparse
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

import compare_deep_live as live

ROOT = live.ROOT
KEYS = [f'chest_t{t}' for t in range(1, 7)]
OFFSETS = [(-4, -3), (0, -4), (4, -3), (-4, 2), (0, 3), (4, 2)]


@live.contextmanager
def server(tmp, port):
    """The shared helper runs target/release. Point it at the chosen binary."""
    build, live.BACKEND = live.BACKEND, tmp/'bin'
    try:
        with live.server(tmp, port) as api:
            yield api
    finally:
        live.BACKEND = build


def place(api, world):
    monsters, resources = world['layout'], world['resources']
    assert not any(key in monsters['settings'] for key in KEYS)
    settings = {key: dict(row, count=0) for key, row in monsters['settings'].items()}
    api('api/world/wetlands/save', dict(settings=settings, revision=monsters['revision'],
                                       sites={}, paint={}, areas=[]))
    settings = {key: dict(row, count=0) for key, row in resources['settings'].items()}
    for key in KEYS:
        settings[key].update(count=1, respawnSeconds=16)
    error = None
    # Shipped spawn points stand on open ground.
    for site in monsters['sites']:
        x, z = site['x'], site['z']
        sites = {key: [[x+dx, z+dz]] for key, (dx, dz) in zip(KEYS, OFFSETS)}
        try:
            api('api/world/wetlands/resources', dict(settings=settings, revision=resources['revision'],
                                                    sites=dict(sites, wood=[], ore=[]), areas=[]))
            return [round(site[axis]*1000) for axis in ('x', 'z', 'height')]
        except RuntimeError as exc:
            error = exc
    raise error or RuntimeError('No spawn points')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--shots')
    parser.add_argument('--maps', type=Path)
    parser.add_argument('--server', type=Path, default=ROOT/'backend_v2/target/release/backend_v2')
    args = parser.parse_args()
    shots = args.shots
    tmp = Path(tempfile.mkdtemp(prefix='chest-live-'))
    print('Logs in', tmp, flush=True)
    base = tmp/'backend_v2'
    (base/'world-edits').mkdir(parents=True)
    shutil.copy(live.BACKEND/'tests/world-edits/wetlands.json', base/'world-edits')
    maps = args.maps or base/'maps'
    if not maps.exists():
        shutil.copytree(live.BACKEND/'maps', maps)
    if args.maps:
        (base/'maps').symlink_to(maps.resolve())
    for part in ['project.godot', '.godot', 'game.tscn', 'map.tscn', 'shaders', 'scenes', 'scripts', 'tools',
                 'player.tscn', 'data', 'assets', 'voice_source', 'backend_v2/admin', 'backend_v2/data']:
        (tmp/part).symlink_to(ROOT/part)
    (tmp/'bin/target/release').mkdir(parents=True)
    (tmp/'bin/target/release/backend_v2').symlink_to(args.server.resolve())
    port = live.free_port()
    with server(tmp, port) as api:
        world = api('api/world/wetlands')
        for tier, key in enumerate(KEYS, 1):
            assert world['monsterNames'][key] == f'Chest tier {tier}'
            assert api(f'admin/monsters/{key}.webp')[8:12] == b'WEBP'
        spot = place(api, world)
        assert api('api/create-account', dict(username='DeepScout0', password='arena_test', characterName='Amber'))['ok']
    with sqlite3.connect(tmp/'players.sqlite') as db:
        db.execute("""UPDATE characters SET region='wetlands', x=?1,z=?2,height=?3,
                      end_x=?1,end_z=?2,end_height=?3,progress=0""", spot)
        # One crafted sword per tier, sold to the black market earlier.
        hero, = db.execute("SELECT id FROM characters WHERE name='Amber'").fetchone()
        for tier in range(1, 7):
            uuid = f'live-{tier}'
            db.execute("""INSERT INTO item_instances(id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                          VALUES(?,'katana',?,?,'Amber',NULL,0)""", (uuid, tier, hero))
            db.execute("INSERT INTO item_ownership(instance_id,reason,changed_ms) VALUES(?,'black_market_sale',0)", (uuid,))
            db.execute("INSERT INTO market_pool VALUES(?,'katana',?,10,0)", (uuid, tier))
    with server(tmp, port):
        env = dict(os.environ, **{f'XDG_{s}_HOME': str(tmp/'client'/s) for s in ('DATA', 'CONFIG', 'CACHE')})
        cmd = [os.getenv('GODOT', 'godot'), *([] if shots else ['--headless']), '--resolution', '1600x900', '--max-fps', '60',
               '--script', 'tests/test_chest_live.gd', '--', f'--server=ws://127.0.0.1:{port}',
               '--region=wetlands', '--temporary-bag', *([f'--shots={shots}'] if shots else [])]
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=170)
        (tmp/'client.log').write_text(result.stdout+result.stderr)
        for line in result.stdout.splitlines():
            if line.startswith('CHEST'):
                print(line)
        assert result.returncode == 0 and 'CHEST_LIVE_OK' in result.stdout, tmp/'client.log'
        assert 'SCRIPT ERROR' not in result.stdout+result.stderr, tmp/'client.log'
    with sqlite3.connect(tmp/'players.sqlite') as db:
        assert not db.execute('SELECT * FROM market_pool').fetchall()
        for tier in range(1, 7):
            owner, reason = db.execute("""SELECT i.owner_id, o.reason FROM item_instances i JOIN item_ownership o
                ON o.instance_id=i.id WHERE i.id=? ORDER BY o.sequence DESC LIMIT 1""", (f'live-{tier}',)).fetchone()
            # The client leaves the sword of tier 2 in the chest.
            assert (owner is None, reason) == ((True, 'chest_expired') if tier == 2 else (False, 'chest_loot')), (tier, owner, reason)


if __name__ == '__main__':
    main()
