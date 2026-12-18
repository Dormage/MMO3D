# Townsfolk

Open `res://scenes/townsfolk_preview.tscn` in Godot and run the scene with F6.
Left and right change trios. Space cycles Idle, Wave and Talk on repeat in the gallery.

For quest scenes, preload `res://scripts/townsfolk.gd`, add the result of
`create("sable")` as a child and call `gesture(actor, "Talk")` or
`gesture(actor, "Wave")`. The factory applies the paint shader and queues
Idle after each gesture. Leave room in front of Sable for her kettle.
The models face local +Z. The height field sets nominal body scale in metres before headwear.

Edit the roster and sample lines in `data/townsfolk.json`. To regenerate the
GLBs, run `blender -b --factory-startup --python-exit-code 1 -P art/townsfolk/build.py`
from the project root. Use a fresh background session because the generator
clears scene objects between characters. Run the gesture checks with
`godot --headless --script tests/test_townsfolk.gd`.
