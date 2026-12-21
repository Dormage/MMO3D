"""Compatibility for the original Titov trg model recipes."""
from p3d.stone_finish import NOTE, apply_slots


def apply(builder, slots):
    # The original square recipes place street level at roughly 11.5 m.
    apply_slots(builder, slots, fine_slots=slots, street_top=17.5)
    return builder
