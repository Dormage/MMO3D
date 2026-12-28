"""Write the attack, skill, walk, run and death clips of the regular monsters.

    python3 tools/monster_moves.py sun_scarab [more keys | all]

Edits assets/models/monsters/KEY.glb in place and can be run again at any time: it
always starts from the rest pose. Run it after a monster's own tools/build_*.py,
then `godot --headless --import`. The hit is at the middle of Attack and Charge.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from moves import cave,desert,island,marsh,ruins,sobioor
from moves.rig import Rig
MOVES={}
for part in (cave,desert,island,marsh,ruins,sobioor): MOVES.update(part.MOVES)
if __name__=='__main__':
    keys=sys.argv[1:]
    for key in MOVES if keys==['all'] else keys:
        rig=Rig(key); rig.write(MOVES[key](rig)); print(key,round(rig.path.stat().st_size/1024),'KB')
