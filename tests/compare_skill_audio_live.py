"""Two real Godot clients, one disposable Rust server and three shared fights.

Run with GODOT=/path/to/godot python3 tests/compare_skill_audio_live.py [--latency]
"""
from contextlib import ExitStack
import os
import sys
import time
from pathlib import Path
import sqlite3
import tempfile

import compare_deep_live as live

IMPAIRED = "--latency" in sys.argv


def encounter(folder, port, species):
    # Reuse the clear central chamber, with no incidental combat or wandering
    # out of range while the second client is loading.
    with live.server(folder, port) as api:
        layout = api('api/world/cave2')['layout']
        for key, settings in layout['settings'].items():
            settings['count'] = int(key == species)
        layout['settings'][species]['wander'] = .2
        api('api/world/cave2/save', dict(settings=layout['settings'], revision=layout['revision'],
                                       sites={species: [[-8.75, .75]]}, paint={}, areas=[]))
    with sqlite3.connect(folder/'players.sqlite') as db:
        db.execute('DELETE FROM character_combat')
        db.execute("""UPDATE characters SET x=id*1000-8250, z=750, height=0,
                      end_x=id*1000-8250, end_z=750, end_height=0, progress=0""")


def compare(logs, species):
    timings = []
    for log in logs:
        cues = {}
        for line in log.read_text().splitlines():
            if line.startswith('SOUND '):
                _, tick, phase, clip, ms, offset = line.split()
                # A joining client can enter an existing attack mid-charge.
                joining = IMPAIRED and phase == 'attack' and clip.endswith('_charge.wav')
                assert -17 <= int(offset) <= (50 if joining else 10), line
                key = (int(tick), phase, clip)
                assert key not in cues, line
                cues[key] = int(ms)
        # Compare completed attacks. A third windup may start during teardown.
        end = next(t for t, _, clip in cues if clip == species+'_nova.wav')
        cues = {key: ms for key, ms in cues.items() if key[1] != 'attack' or key[0] <= end}
        expected = ['skill_charge.wav', 'vorrakh_inhale.wav', 'skill_cut.wav', 'skill_cut.wav',
                    'rend.wav', 'life_fracture.wav', species+'_charge.wav', species+'_charge.wav',
                    species+'_attack.wav', species+'_nova.wav']
        assert sorted(key[2] for key in cues) == sorted(expected), (log, cues)
        timings.append(cues)
    left, right = timings
    assert left.keys() == right.keys(), timings
    skew = max(abs(left[k]-right[k]) for k in left)
    impacts = max(abs(left[k]-right[k]) for k in left if k[1].startswith('resolve')
                  or k[2].endswith(('_attack.wav', '_nova.wav')))
    # Two distinct TCP delays plus a 110 ms retransmission and render frame.
    assert impacts <= (230 if IMPAIRED else 100), (impacts, timings)
    if not IMPAIRED:
        assert skew <= 100, (skew, timings)
    print(f'Maximum impact skew {impacts} ms')
    print(f'PASS {species}: {len(left)} matching cues, maximum playback request skew {skew} ms')


def fight(folder, port, species):
    with live.server(folder, port), ExitStack() as stack:
        if IMPAIRED:
            relay = live.free_port()
            trace = folder/f'{species}-link.log'
            proxy = stack.enter_context(live.process(
                [sys.executable, 'tests/latency_link.py', str(relay), str(port)], trace))
            for _ in range(100):
                if 'READY' in trace.read_text():
                    break
                assert proxy.poll() is None, trace
                time.sleep(.02)
            else:
                raise TimeoutError(trace)
            port = relay
        clients = {}
        for i, fps in enumerate([30, 90]):
            log = folder/f'{species}-{i}.log'
            env = dict(os.environ, **{'XDG_'+s+'_HOME':str(folder/f'client{i}'/s)
                                      for s in ('DATA','CONFIG','CACHE')})
            cmd = [os.getenv('GODOT','godot'), '--headless','--max-fps',str(fps),
                   '--script','tests/test_skill_audio_live.gd','--',f'--server=ws://127.0.0.1:{port}',
                   '--region=cave2','--temporary-bag',f'--slot={i}','--boss='+species]
            clients[log] = stack.enter_context(live.process(cmd, log, env=env))
        for log, child in clients.items():
            result = child.wait(timeout=90)
            output = log.read_text()
            assert result == 0 and 'AUDIO_LIVE_DONE' in output and 'ERROR:' not in output, log
        compare(clients, species)


if __name__ == '__main__':
    folder = Path(tempfile.mkdtemp(prefix='audio-live-'))
    print('Logs in', folder, flush=True)
    port = live.free_port()
    live.prepare(folder, port, True)
    for boss in ['eclipse_seraph', 'orivane', 'prismarch']:
        encounter(folder, port, boss)
        fight(folder, port, boss)
