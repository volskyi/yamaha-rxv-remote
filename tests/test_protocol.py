from rxv import protocol as p

# Real status reply captured from the RX-V2700 on 2026-10-24 (DC2..ETX).
STATUS = (
    b"\x12R0212IAE@E01900020100505C771703140000000000200F1020001002828262626"
    b"262628282800020114140000A004055110000010120120001000000101002000000105"
    b"077000120100A0A00FFFF0110000A0014A0014210A0A0088\x03"
)


def test_status_parses_real_reply():
    frames, rest = p.split_frames(b"5077000\x00" + STATUS)
    assert rest == b""
    [(kind, payload)] = frames
    assert kind == p.DC2
    state = p.parse_status(payload)
    assert state["model"] == "RX-V2700"
    assert state["main_power"] is True
    assert state["zone2_power"] is False
    assert state["input"] == "CD"
    assert state["mute"] is False
    assert state["volume"] == -53.5
    assert state["program"] == "7ch Stereo"
    assert state["speakers"] == {
        "front": "Large", "center": "Small", "surround": "Small",
        "surround_back": "Small x2", "presence": False, "bass_out": "Both",
        "subwoofer_phase": "Normal", "crossover_hz": 80,
    }
    assert state["subwoofer_level"] == 0.0


def test_subwoofer_level():
    assert p.set_subwoofer_level_command(0) == b"\x02249" + b"28" + b"\x03"
    assert p.set_subwoofer_level_command(-10) == b"\x02249" + b"14" + b"\x03"
    assert p.set_subwoofer_level_command(10.5) == b"\x02249" + b"3C" + b"\x03"
    assert p.parse_report(b"004929") == {"subwoofer_level": 0.5}


def test_volume_reports():
    frames, _ = p.split_frames(b"\x0200265D\x03\x0200265C\x03")
    assert [p.parse_report(f[1]) for f in frames] == [
        {"volume": -53.0}, {"volume": -53.5}]


def test_partial_frame_is_kept():
    frames, rest = p.split_frames(b"\x0200265D\x03\x020026")
    assert len(frames) == 1 and rest == b"\x020026"


def test_set_volume_encoding():
    assert p.set_main_volume_command(-53.5) == b"\x02230" + b"5C" + b"\x03"
    assert p.set_main_volume_command(-200) == b"\x02230" + b"27" + b"\x03"
    assert p.set_main_volume_command(99) == b"\x02230" + b"E8" + b"\x03"


def test_command_frames():
    assert p.remote_command(p.VOLUME_UP) == b"\x0207A1A\x03"
