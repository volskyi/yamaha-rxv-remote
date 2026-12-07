"""Yamaha RX-V2700 RS-232C protocol: framing and parsing.

Codes and field layout follow the Yamaha "RS-232C Standard" for the
RX-Vx700 series as implemented by seriamp (lib/seriamp/yamaha).
"""

STX, ETX, DC1, DC2, DC4 = b"\x02", b"\x03", b"\x11", b"\x12", b"\x14"

STATUS_REQUEST = DC1 + b"001" + ETX

MODEL_NAMES = {"R0212": "RX-V2700", "R0210": "RX-V1700"}

# Input codes as reported by the receiver (status field / report 21).
INPUT_NAMES = {
    "00": "PHONO", "01": "CD", "02": "TUNER", "03": "CD-R", "04": "MD/TAPE",
    "05": "DVD", "06": "DTV", "07": "CBL/SAT", "09": "VCR1", "0A": "DVR/VCR2",
    "0C": "V-AUX", "0D": "NET/USB", "0E": "XM", "10": "MULTI CH",
    "11": "BD/HD DVD",
}

# Remote command codes to select an input in the main zone.
INPUT_COMMANDS = {
    "PHONO": "7A14", "CD": "7A15", "TUNER": "7A16", "CD-R": "7A19",
    "MD/TAPE": "7A18", "DVD": "7AC1", "DTV": "7A54", "CBL/SAT": "7AC0",
    "VCR1": "7A0F", "DVR/VCR2": "7A13", "V-AUX": "7A55", "MULTI CH": "7A87",
    "XM": "7AB4",
}

PROGRAM_NAMES = {
    "00": "Munich", "01": "Hall B", "02": "Hall C", "04": "Hall D",
    "05": "Vienna", "06": "Live Concert", "07": "Hall in Amsterdam",
    "08": "Tokyo", "09": "Freiburg", "0A": "Royaumont", "0B": "Chamber",
    "0C": "Village Gate", "0D": "Village Vanguard", "0E": "The Bottom Line",
    "0F": "Cellar Club", "10": "The Roxy Theater", "11": "Warehouse Loft",
    "12": "Arena", "14": "Disco", "15": "Party", "17": "7ch Stereo",
    "18": "Music Video", "19": "DJ", "1C": "Recital/Opera", "1D": "Pavilion",
    "1E": "Action Game", "1F": "Role Playing Game", "20": "Mono Movie",
    "21": "Sports", "24": "Spectacle", "25": "Sci-Fi", "28": "Adventure",
    "29": "Drama", "2C": "Surround Decode", "2D": "Standard",
    "30": "PLII Movie", "31": "PLII Music", "32": "Neo:6 Movie",
    "33": "Neo:6 Music", "34": "2ch Stereo", "35": "Direct Stereo",
    "36": "THX Cinema", "37": "THX Music", "3C": "THX Game",
    "40": "Enhancer 2ch Low", "41": "Enhancer 2ch High",
    "42": "Enhancer 7ch Low", "43": "Enhancer 7ch High", "80": "Straight",
}

# Remote command codes to select a DSP program.
PROGRAM_COMMANDS = {
    "Munich": "7EE1", "Vienna": "7EE5", "Hall in Amsterdam": "7EE6",
    "Freiburg": "7EE8", "Chamber": "7EAF", "Village Vanguard": "7EEB",
    "Warehouse Loft": "7EEE", "Cellar Club": "7ECD",
    "The Bottom Line": "7EEC", "The Roxy Theater": "7EED", "Disco": "7EF0",
    "Action Game": "7EF2", "Role Playing Game": "7ECE",
    "Music Video": "7EF3", "Recital/Opera": "7EF5", "Sports": "7EF8",
    "Spectacle": "7EF9", "Sci-Fi": "7EFA", "Adventure": "7EFB",
    "Drama": "7EFC", "Mono Movie": "7EF7", "Standard": "7EFE",
    "Surround Decode": "7EFD", "2ch Stereo": "7EC0", "7ch Stereo": "7EFF",
    "THX Cinema": "7EC2", "THX Music": "7EC3", "THX Game": "7EC8",
}

# Power field value -> (main, zone2, zone3).
POWER = {
    "0": (False, False, False), "1": (True, True, True),
    "2": (True, False, False), "3": (False, True, True),
    "4": (True, True, False), "5": (True, False, False),
    "6": (False, True, True), "7": (False, False, True),
}

SPEAKER_SIZE = {"0": "Large", "1": "Small", "2": "None"}
SB_SPEAKER_SIZE = {"0": "Large x2", "1": "Large x1", "2": "Small x2",
                   "3": "Small x1", "4": "None"}
BASS_OUT = {"0": "Subwoofer", "1": "Front", "2": "Both"}
CROSSOVER_HZ = {"0": 40, "1": 60, "2": 80, "3": 90, "4": 100, "5": 110,
                "6": 120, "7": 160, "8": 200}

# Offsets into the RX-V2700 status data (seriamp STATUS_FIELDS['R0212']).
STATUS_OFFSETS = {
    "subwoofer_level": 66, "center_speaker": 96, "front_speaker": 97,
    "surround_speaker": 98, "surround_back_speaker": 99, "presence_speaker": 101,
    "bass_out": 102, "subwoofer_phase": 103, "subwoofer_crossover": 135,
}

# System command prefix and value codes for speaker settings.
SPEAKER_COMMANDS = {
    "center": ("70", {"Large": "00", "Small": "01", "None": "02"}),
    "front": ("71", {"Large": "00", "Small": "01"}),
    "surround": ("72", {"Large": "00", "Small": "01", "None": "02"}),
    "surround_back": ("73", {"Large x2": "00", "Large x1": "01",
                             "Small x2": "02", "Small x1": "03", "None": "04"}),
    "bass_out": ("75", {"Subwoofer": "00", "Front": "01", "Both": "02"}),
    "crossover_hz": ("7E", {40: "00", 60: "01", 80: "02", 90: "03", 100: "04",
                            110: "05", 120: "06", 160: "07", 200: "08"}),
}

MAIN_POWER_ON, MAIN_POWER_OFF = "7E7E", "7E7F"
VOLUME_UP, VOLUME_DOWN = "7A1A", "7A1B"
MUTE_ON, MUTE_OFF = "7EA2", "7EA3"

VOLUME_MIN, VOLUME_MAX = -80.0, 16.5


class ProtocolError(ValueError):
    pass


def remote_command(code):
    return STX + b"0" + code.encode() + ETX


def system_command(code):
    return STX + b"2" + code.encode() + ETX


def set_main_volume_command(db):
    db = min(max(db, VOLUME_MIN), VOLUME_MAX)
    return system_command("30%02X" % round((db + 80) * 2 + 0x27))


SUBWOOFER_LEVEL_MIN, SUBWOOFER_LEVEL_MAX = -10.0, 10.0


def set_subwoofer_level_command(db):
    db = min(max(db, SUBWOOFER_LEVEL_MIN), SUBWOOFER_LEVEL_MAX)
    return system_command("49%02X" % round((db + 10) * 2 + 0x14))


def parse_speaker_level(raw):
    return (int(raw, 16) - 0x14) * 0.5 - 10


def parse_volume(raw):
    value = int(raw, 16)
    if value == 0:
        return None  # muted / -inf
    return (value - 0x27) / 2.0 - 80


def checksum(data):
    return "%02X" % (sum(data) & 0xFF)


def parse_status(payload):
    """Parse a DC2 status payload (without the DC2/ETX framing)."""
    text = payload.decode("ascii")
    model, length = text[0:5], int(text[6:8], 16)
    data = text[8:-2]
    if len(data) != length or not data.startswith("@E01900"):
        raise ProtocolError("malformed status: %r" % text)
    if text[-2:] != checksum(payload[:-2]):
        raise ProtocolError("status checksum mismatch")

    state = {"model": MODEL_NAMES.get(model, model), "firmware": text[5]}
    if len(data) == 9:  # short response in standby
        state.update(main_power=False, zone2_power=False, zone3_power=False)
        return state

    d = data[7:]
    main, zone2, zone3 = POWER[d[1]]
    state.update(
        main_power=main, zone2_power=zone2, zone3_power=zone3,
        input=INPUT_NAMES.get(d[2:4], d[2:4]),
        mute=d[5] == "1",
        volume=parse_volume(d[8:10]),
        program=PROGRAM_NAMES.get(d[12:14], d[12:14]),
    )
    if len(data) > STATUS_OFFSETS["subwoofer_crossover"]:
        o = {k: data[v] for k, v in STATUS_OFFSETS.items()}
        state["subwoofer_level"] = parse_speaker_level(data[66:68])
        state["speakers"] = {
            "front": SPEAKER_SIZE.get(o["front_speaker"]),
            "center": SPEAKER_SIZE.get(o["center_speaker"]),
            "surround": SPEAKER_SIZE.get(o["surround_speaker"]),
            "surround_back": SB_SPEAKER_SIZE.get(o["surround_back_speaker"]),
            "presence": o["presence_speaker"] == "0",
            "bass_out": BASS_OUT.get(o["bass_out"]),
            "subwoofer_phase": "Reverse" if o["subwoofer_phase"] == "1" else "Normal",
            "crossover_hz": CROSSOVER_HZ.get(o["subwoofer_crossover"]),
        }
    return state


def parse_report(payload):
    """Parse an STX report (command echo or front-panel change).

    Returns a partial state dict; unknown reports return {}.
    """
    text = payload.decode("ascii")
    if len(text) < 6:
        return {}
    code, data = text[2:4], text[4:6]
    if code == "20" and data[1] in POWER:
        main, zone2, zone3 = POWER[data[1]]
        return {"main_power": main, "zone2_power": zone2, "zone3_power": zone3}
    if code == "21":
        return {"input": INPUT_NAMES.get(data, data)}
    if code == "23":
        return {"mute": data == "01"}
    if code == "26":
        return {"volume": parse_volume(data)}
    if code == "28":
        return {"program": PROGRAM_NAMES.get(data, data)}
    if code == "49":
        return {"subwoofer_level": parse_speaker_level(data)}
    return {}


def split_frames(buffer):
    """Split a byte buffer into complete frames.

    Returns (frames, rest). Each frame is (kind, payload) where kind is the
    leading control byte and payload excludes framing bytes. A lone NUL is
    the receiver's "no response" marker and is dropped.
    """
    frames = []
    while buffer:
        start = buffer[:1]
        if start == b"\x00":
            buffer = buffer[1:]
            continue
        if start not in (STX, DC1, DC2, DC4):
            buffer = buffer[1:]  # resync on garbage
            continue
        end = buffer.find(ETX)
        if end < 0:
            break
        frames.append((start, buffer[1:end]))
        buffer = buffer[end + 1:]
    return frames, buffer
