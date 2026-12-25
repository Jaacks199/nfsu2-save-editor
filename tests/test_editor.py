import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nfsu2_core import (
    DYNO_SETUP_SIZE,
    DYNO_TUNING_REL,
    GARAGE_BASE,
    GARAGE_SLOT_SIZE,
    NFSU2Save,
    build_car_hash_index,
    load_car_donors,
)


def test_donors_and_dyno_presets() -> None:
    donors = load_car_donors()
    assert len(donors) == 49
    assert "Mazda RX7" in donors
    assert "Pontiac GTO (Final Boss)" in donors

    hash_idx = build_car_hash_index(donors)
    raw = bytearray(54966)
    raw[0:4] = b"20CM"
    struct.pack_into("<III", raw, 0x04, 54966, 0x5000, 54966 - 0x1C - 0x5000)

    save = NFSU2Save(bytes(raw))
    save.apply_car_donor(1, donors["Mazda RX7"])
    assert hash_idx[save.get_slot_car_hash(1)] == "Mazda RX7"

    save.apply_dyno_tune(1, "Circuit / Sprint / URL (Speedrun Grip)", setup_indices=[0, 4])
    slot1_dyno_0 = GARAGE_BASE + 1 * GARAGE_SLOT_SIZE + DYNO_TUNING_REL
    assert save.data[slot1_dyno_0 + 19] == 200  # Front tire grip
    assert save.data[slot1_dyno_0 + 4 * DYNO_SETUP_SIZE + 21] == 200  # URL front downforce

    save.recalculate_checksums()
    assert save.get_diagnostics().all_valid


if __name__ == "__main__":
    test_donors_and_dyno_presets()
    print("All tests passed!")
