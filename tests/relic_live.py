"""After cargo build --offline in backend_v2, run GODOT=... python3 tests/relic_live.py [--latency]"""
from contextlib import ExitStack
from pathlib import Path
import json
import os
import shutil
import sqlite3
import tempfile
import re
import sys
import time

import compare_deep_live as live


def compare_hits(clients):
    views = []
    for _, log in clients:
        hits = [line.split() for line in log.read_text().splitlines() if line.startswith("CONTACT ")]
        assert len(hits) == 4, log
        views.append(hits)
    for group in zip(*views):
        assert len({tuple(hit[1:4]) for hit in group}) == 1, group
        times = [int(hit[4]) for hit in group]
        phases = [float(hit[5]) for hit in group]
        skew = max(times) - min(times)
        spread = max(phases) - min(phases)
        print(f"RELIC hit {group[0][1]} skew {skew} ms, wing spread {spread:.3f} s")
        assert skew <= 250 and spread <= .18, group


def main():
    tmp = Path(tempfile.mkdtemp(prefix='relic-live-'))
    print(tmp, flush=True)
    port = live.free_port()
    base = tmp/'backend_v2'
    (base/'world-edits').mkdir(parents=True)
    shutil.copytree(Path(os.getenv('RELIC_MAPS', live.BACKEND/'maps')), base/'maps')
    shutil.copytree(live.BACKEND/'data', base/'data', ignore=shutil.ignore_patterns('*.sqlite*','*.db*'))
    for part in ['project.godot','.godot','game.tscn','map.tscn','shaders','scenes','scripts',
                 'tools','player.tscn','data','assets','voice_source','backend_v2/admin']:
        (tmp/part).symlink_to(live.ROOT/part)
    catalog = json.loads((tmp/'data/equipment.json').read_text())
    with live.server(tmp, port, 'debug') as api:
        for i, name in enumerate(['Amber','Mica','Sable']):
            assert api('api/create-account', dict(username=f'RelicScout{i}', password='arena_test',
                                                  characterName=name))['ok']
    with sqlite3.connect(tmp/'players.sqlite') as db:
        keys = ['arming_sword','leather_tunic'] + [k for k in catalog if k.startswith('relic_')]
        slots = {}
        for uid, key in enumerate(keys, 1):
            tier = 6 if uid > 1 else 1
            slot = ['main_hand','chest'][uid-1] if uid <= 2 else str(uid-3)
            slots[slot] = dict(uid=uid,key=key,count=1,tier=tier,definition=catalog[key]['tiers'][str(tier)]['id'])
        for hero, in db.execute('SELECT id FROM characters').fetchall():
            db.execute('INSERT OR REPLACE INTO character_inventory VALUES(?,1,?)',
                       (hero,json.dumps(dict(rev=1,serial=len(keys),slots=slots))))
    with live.server(tmp, port, 'debug'), ExitStack() as stack:
        if '--latency' in sys.argv:
            relay = live.free_port()
            trace = tmp/'link.log'
            proxy = stack.enter_context(live.process(
                [sys.executable, 'tests/latency_link.py', str(relay), str(port)], trace))
            for _ in range(150):
                if 'READY' in trace.read_text():
                    break
                assert proxy.poll() is None, trace
                time.sleep(.02)
            else:
                raise TimeoutError(trace)
            port = relay
        clients = []
        for i in range(3):
            log = tmp/f'client{i}.log'
            env = dict(os.environ, RELIC_TEST=str(tmp), RELIC_ROLE=str(i), **{
                f'XDG_{key}_HOME': str(Path(os.getenv('RELIC_CACHE',tmp))/f'client{i}'/key) for key in ('DATA','CONFIG','CACHE')})
            cmd = [os.getenv('GODOT','godot'),'--audio-driver','Dummy','--windowed','--resolution','960x600',
                   '--max-fps','35','--script','tests/test_relic_live.gd','--',f'--server=ws://127.0.0.1:{port}',
                   '--region=town','--temporary-bag']
            clients.append((stack.enter_context(live.process(cmd,log,env=env)),log))
        for child, log in clients:
            result = child.wait(timeout=210)
            output = log.read_text()
            print('\n'.join(line for line in output.splitlines() if line.startswith('RELIC')))
            assert result == 0 and 'RELIC PASS' in output and 'ERROR:' not in output, log

        compare_hits(clients)
        if '--latency' in sys.argv:
            for _ in range(80):
                counts = re.findall(r'segments=(\d+) retries=(\d+)', trace.read_text())
                if len(counts) >= 6 and sum(int(n)>100 for n, _ in counts)>=3:
                    break
                time.sleep(.025)
            assert sum(int(n)>100 and int(retries)>0 for n, retries in counts)==3, counts
            print("RELIC relay", counts)


if __name__ == '__main__':
    main()
