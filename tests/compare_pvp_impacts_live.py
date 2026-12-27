"""Three clients on a disposable Rust server. Run from the repository root.

GODOT=/path/to/godot python3 tests/compare_pvp_impacts_live.py --latency --record
python3 tests/export_pvp_duel.py _runtime/pvp-sync-<run>

Omit --record for headless tests. Omit --latency to bypass the TCP relay.
"""
from contextlib import ExitStack
import json
import os
import re
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

import compare_deep_live as live
import hood_live


def prepare(folder, port, record=False):
    hood_live.prepare(folder, port, Path(os.environ.get('PVP_MAPS', live.BACKEND / 'maps')))
    with live.server(folder, port) as api:
        assert api('api/create-account', dict(username='HoodScout2', password='arena_test',
                                              characterName='Spectator'))['ok']
    catalog = json.loads((folder/'data/equipment.json').read_text())

    def item(uid, key, tier):
        return dict(uid=uid, key=key, count=1, tier=tier, definition=catalog[key]['tiers'][str(tier)]['id'])

    with sqlite3.connect(folder/'players.sqlite') as db:
        db.execute("""UPDATE characters SET region='town', x=id*1500-250,z=5750,height=0,
                      end_x=id*1500-250,end_z=5750,end_height=0,progress=0""")
        if record:
            # Frame the duel in the open square, clear of the planters.
            db.execute("UPDATE characters SET x=x-3100,end_x=end_x-3100,z=z+2000,end_z=end_z+2000")
            db.execute("UPDATE characters SET x=x+1500,end_x=end_x+1500 WHERE id=3")
        for hero, weapon_tier, shield in [(1, 6, 'round_shield'), (2, 2, 'tower_shield')]:
            slots = {'main_hand': item(1, 'arming_sword', weapon_tier), 'off_hand': item(2, shield, 1)}
            if record:
                helmet, chest = ('leather_helmet', 'leather_tunic') if hero == 1 else ('plate_helmet', 'plate_chestplate')
                slots.update(helmet=item(3, helmet, 1), chest=item(4, chest, 1))
            db.execute('INSERT OR REPLACE INTO character_inventory VALUES(?,1,?)',
                       (hero, json.dumps(dict(rev=1, serial=len(slots), slots=slots))))


def compare(clients, latency):
    timelines = []
    for log in clients:
        lines = log.read_text().splitlines()
        contacts = [line.split() for line in lines if line.startswith('CONTACT ')]
        # 2 = unguarded, 0 = absorbed, -1 = broken, 1 = parry.
        assert [int(row[4]) for row in contacts] == [2, 2, 0, 0, -1, 1], (log, contacts)
        assert [int(row[3]) == 0 for row in contacts] == [False, False, True, True, False, False]
        assert [row[2] for row in contacts] == ['guard_cut_t'+t for t in '626662']
        timeline = {tuple(row[1:5]): int(row[5]) for row in contacts}
        assert len(timeline) == 6 and all(abs(float(row[6])) <= .001 for row in contacts)
        timelines.append(timeline)
        delays = [int(line.split()[-1]) for line in lines if line.startswith('MIX ')]
        assert len(delays) == 13, log
        print(f'{log.stem}: 6 contacts, 13 mixer cues, maximum sampled mixer delay {max(delays)} ms')
    assert all(t.keys() == timelines[0].keys() for t in timelines), timelines
    times_by_hit = ([t[key] for t in timelines] for key in timelines[0])
    skew = max(max(times) - min(times) for times in times_by_hit)
    print(f'Maximum cross-client impact skew {skew} ms')
    # Allow for the different one-way delays, one retransmission and a frame.
    assert skew <= (230 if latency else 100), timelines


def run(folder, port, latency, record=False):
    with live.server(folder, port), ExitStack() as stack:
        if latency:
            relay = live.free_port()
            trace = folder/'link.log'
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
        clients = {}
        for i, fps in enumerate([30, 90, 60]):
            log = folder/f'client{i}.log'
            env = dict(os.environ, **{f'XDG_{key}_HOME': str(folder/f'client{i}'/key)
                                      for key in ('DATA', 'CONFIG', 'CACHE')})
            display = ['--headless', '--max-fps', str(fps)]
            if record:
                view = folder/f'view{i}'
                view.mkdir()
                env['PVP_CAPTURE'] = str(view)
                display = ['--windowed', '--resolution', '1152x648', '--disable-vsync',
                           '--audio-driver', 'Dummy', '--max-fps', '30']
            cmd = [os.getenv('GODOT', 'godot'), *display,
                   '--script', 'tests/test_pvp_impacts_live.gd', '--', f'--server=ws://127.0.0.1:{port}',
                   '--region=town', '--temporary-bag', f'--slot={i}']
            clients[log] = stack.enter_context(live.process(cmd, log, env=env))
        for log, proc in clients.items():
            ret = proc.wait(timeout=90)
            assert ret == 0 and 'IMPACT_OK' in log.read_text() and 'ERROR:' not in log.read_text(), log
        compare(clients, latency)
        if latency:
            for _ in range(50):
                counts = re.findall(r'segments=(\d+) retries=(\d+)', trace.read_text())
                if len(counts) == 6:
                    break
                time.sleep(.02)
            assert len(counts) == 6, trace
            total, retries = (sum(map(int, col)) for col in zip(*counts))
            assert retries > 0
            print(f'TCP segments {total}, simulated retransmissions {retries}')
        print('PVP_SYNC_PASS')


if __name__ == '__main__':
    record = '--record' in sys.argv
    parent = live.ROOT/'_runtime' if record else None
    if parent:
        parent.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='pvp-sync-', dir=parent))
    print(folder, flush=True)
    port = live.free_port()
    try:
        prepare(folder, port, record)
        run(folder, port, '--latency' in sys.argv, record)
    finally:
        # Keep traces, but release the large private copy of navigation data.
        maps = folder/'backend_v2/maps'
        if maps.is_dir():
            shutil.rmtree(maps)
