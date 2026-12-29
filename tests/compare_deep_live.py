"""Run two independent Godot clients against a disposable local Rust world."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from contextlib import contextmanager, ExitStack

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend_v2'
SPECIES = ['cinderclasp', 'gloamstalker', 'veilbloom']


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextmanager
def process(cmd, log, **kwargs):
    with log.open('w') as stream:
        child = subprocess.Popen(cmd, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, **kwargs)
        try:
            yield child
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)


@contextmanager
def server(tmp, port, profile='release'):
    dashboard = free_port()
    log = tmp/'server.log'
    cmd = [BACKEND/'target'/profile/'backend_v2', str(port), '--bind', '127.0.0.1',
           '--root', tmp, '--db', tmp/'players.sqlite', '--dashboard-port', str(dashboard)]
    with process(cmd, log) as proc:
        for _ in range(3000):
            if proc.poll() is not None:
                raise RuntimeError(log.read_text())
            if f'Dashboard: http://localhost:{dashboard}/admin' in log.read_text():
                break
            time.sleep(.1)
        else:
            raise TimeoutError(log.read_text())

        def fetch(route, payload=None):
            data = json.dumps(payload).encode() if payload is not None else None
            req = Request(f'http://127.0.0.1:{dashboard}/'+route, data, {'Content-Type':'application/json'})
            try:
                response = urlopen(req, timeout=15)
            except HTTPError as exc:
                raise RuntimeError(exc.read().decode()) from exc
            with response as result:
                return result.read() if route.endswith('.webp') else json.load(result)
        yield fetch


def prepare(tmp, port, boss):
    # The dashboard writes world edits. Keep the fixture and all saves out of the game.
    base = tmp/'backend_v2'
    (base/'world-edits').mkdir(parents=True)
    shutil.copytree(BACKEND/'maps', base/'maps')
    shutil.copy(BACKEND/'tests/world-edits/cave2.json', base/'world-edits')
    for part in ['project.godot','.godot','game.tscn','map.tscn','shaders','scenes','scripts','tools','player.tscn','data','assets','voice_source',
                 'backend_v2/admin','backend_v2/data']:
        (tmp/part).symlink_to(ROOT/part)
    with server(tmp, port) as api:
        world = api('api/world/cave2')
        layout = world['layout']
        assert sorted(layout['nativeSpecies']) == sorted(SPECIES + ['orivane'])
        live = api('api/world/cave2/live')['actors']
        assert sum(a.get('species') == 'orivane' for a in live) == 1
        assert api('admin/monsters/orivane.webp')[8:12] == b'WEBP'
        for key in SPECIES:
            assert world['monsterNames'][key] == key.title()
            assert api('admin/monsters/'+key+'.webp')[8:12] == b'WEBP'
            assert sum(a.get('species') == key for a in live) == 9
        # A compact encounter with the usual 15-second respawn and combat kits.
        sites = dict(zip(SPECIES, [[[-8.75,.75]], [[3.75,8.75]], [[.75,-9.75]]]))
        for key in SPECIES:
            layout['settings'][key].update(count=1, wander=2)
        layout['settings']['orivane']['count'] = int(boss)
        if boss:
            for key in SPECIES:
                layout['settings'][key]['count'] = 0
            sites = {'orivane': [[-8.75, .75]]}
        api('api/world/cave2/save', dict(settings=layout['settings'], revision=layout['revision'],
                                        sites=sites, paint={}, areas=[]))
        for i, name in enumerate(['Amber','Mica']):
            assert api('api/create-account', dict(username='DeepScout'+str(i),
                       password='arena_test', characterName=name))['ok']
    with sqlite3.connect(tmp/'players.sqlite') as db:
        db.execute("""UPDATE characters SET region='cave2', x=id*1000-1250,z=250,height=0,
                      end_x=id*1000-1250,end_z=250,end_height=0,progress=0""")


def fight(tmp, port, boss):
    with server(tmp, port) as api, ExitStack() as stack:
        live = api('api/world/cave2/live')['actors']
        assert sorted(a['species'] for a in live if a['kind']=='monster') == (['orivane'] if boss else SPECIES)
        clients = []
        for i, fps in enumerate([30, 90]):
            log = tmp/f'client{i}.log'
            env = dict(os.environ, **{'XDG_'+s+'_HOME':str(tmp/f'client{i}'/s)
                                      for s in ('DATA','CONFIG','CACHE')})
            cmd = [os.getenv('GODOT','godot'), '--headless','--max-fps',str(fps),
                   '--script', 'tests/test_orivane_live.gd' if boss else 'tests/test_deep_live.gd','--',f'--server=ws://127.0.0.1:{port}',
                   '--region=cave2','--temporary-bag',f'--slot={i}']
            clients.append((stack.enter_context(process(cmd, log, env=env)), log))
        events, positions = [], []
        for child, log in clients:
            result = child.wait(timeout=90)
            lines = log.read_text().splitlines()
            assert result == 0 and 'DEEP_LIVE_OK' in lines and not any('ERROR:' in s for s in lines), log
            events.append([s for s in lines if s.startswith(('SYNC ', 'RECOIL ', 'POSE ', 'SPAWN '))])
            positions.append(dict(s.split(' ',2)[1:] for s in lines if s.startswith('MOVE ')))
        assert events[0] == events[1], (events[0], events[1])
        common = positions[0].keys() & positions[1].keys()
        assert len(common)>50 and all(positions[0][k]==positions[1][k] for k in common)
        print(f'PASS: {len(common)} shared movement snapshots and {len(events[0])} matching combat and spawn records')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--boss", action="store_true")
    boss = parser.parse_args().boss
    folder = Path(tempfile.mkdtemp(prefix='deep-live-'))
    print('Logs in', folder, flush=True)
    port = free_port()
    prepare(folder, port, boss)
    fight(folder, port, boss)
