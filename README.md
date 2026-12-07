# RX-V2700 remote

Web remote for a Yamaha RX-V2700 over its RS-232C port: power, volume, mute,
input, DSP program, with live updates when the receiver is changed from its
front panel or IR remote.

## Wiring

USB–RS232 adapter → null-modem (2↔3, 7↔8, 5–5) → receiver RS-232C.
9600 8N1; the receiver only answers while RTS is asserted (the server sets it).

## Run

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    RXV_PORT=/dev/cu.usbserial-XXXX .venv/bin/python -m rxv.server

Open http://<host>:8270. `RXV_PORT` also accepts `socket://host:port` or
`rfc2217://host:port`, so the receiver can sit behind ser2net or a
serial-to-Ethernet bridge. `RXV_HTTP_PORT` (default 8270), `RXV_HOST`.

## API

    GET  /api/state            current state
    GET  /api/events           server-sent events, full state per change
    GET  /api/options          inputs, programs, volume range
    POST /api/power   {"on": true}
    POST /api/volume  {"db": -40.0} | {"step": 1}
    POST /api/mute    {"on": true}
    POST /api/input   {"name": "CD"}
    POST /api/program {"name": "7ch Stereo"}
    POST /api/refresh

## Tests

    .venv/bin/python -m pytest tests

Protocol codes come from the Yamaha RS-232C standard as implemented in
[seriamp](https://github.com/p/seriamp) (`lib/seriamp/yamaha`).
