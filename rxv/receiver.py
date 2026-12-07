"""Connection to the receiver: one serial link, a reader thread, live state."""

import logging
import threading
import time

import serial

from . import protocol as p

log = logging.getLogger(__name__)


class Receiver:
    """Holds the serial link and the last known receiver state.

    `port` is anything pyserial's serial_for_url accepts: a device path
    (/dev/ttyUSB0) or a network bridge (socket://host:port, rfc2217://...),
    so the receiver can later sit behind ser2net or a serial-to-Ethernet box.
    """

    def __init__(self, port, poll_interval=30.0):
        self.port = port
        self.poll_interval = poll_interval
        self.state = {"connected": False}
        self._serial = None
        self._write_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._changed = threading.Condition(self._state_lock)
        self._version = 0
        self._stop = threading.Event()
        self._thread = None

    # -- lifecycle ---------------------------------------------------------

    def start(self):
        self._thread = threading.Thread(target=self._run, name="rxv-reader", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        self._close()

    def _open(self):
        s = serial.serial_for_url(self.port, baudrate=9600, bytesize=8,
                                  parity="N", stopbits=1, timeout=0.2,
                                  do_not_open=True)
        if hasattr(s, "exclusive"):
            s.exclusive = True  # fail fast if another process holds the port
        s.open()
        # The receiver only answers while RTS is asserted (reaches its CTS).
        try:
            s.rts = True
            s.dtr = True
        except (serial.SerialException, NotImplementedError, ValueError):
            pass
        self._serial = s
        log.info("opened %s", self.port)

    def _close(self):
        if self._serial is not None:
            try:
                self._serial.close()
            except serial.SerialException:
                pass
        self._serial = None
        self._update({"connected": False})

    def _run(self):
        buffer = b""
        last_poll = 0.0
        while not self._stop.is_set():
            if self._serial is None:
                try:
                    self._open()
                    buffer, last_poll = b"", 0.0
                except (serial.SerialException, OSError) as e:
                    log.warning("cannot open %s: %s", self.port, e)
                    self._stop.wait(5)
                    continue
            try:
                if time.monotonic() - last_poll >= self.poll_interval:
                    self._write(p.STATUS_REQUEST)
                    last_poll = time.monotonic()
                chunk = self._serial.read(512)
            except (serial.SerialException, OSError) as e:
                log.warning("serial error: %s", e)
                self._close()
                self._stop.wait(2)
                continue
            if not chunk:
                continue
            frames, buffer = p.split_frames(buffer + chunk)
            for kind, payload in frames:
                self._handle(kind, payload)

    def _handle(self, kind, payload):
        try:
            if kind == p.DC2:
                update = p.parse_status(payload)
            elif kind == p.STX:
                update = p.parse_report(payload)
            else:
                return
        except (p.ProtocolError, ValueError, KeyError, UnicodeDecodeError) as e:
            log.warning("bad frame %r: %s", payload, e)
            return
        update["connected"] = True
        self._update(update)

    # -- state -------------------------------------------------------------

    def _update(self, update):
        with self._changed:
            if all(self.state.get(k) == v for k, v in update.items()):
                return
            self.state.update(update)
            self._version += 1
            self._changed.notify_all()

    def snapshot(self):
        with self._state_lock:
            return self._version, dict(self.state)

    def wait_for_change(self, version, timeout):
        """Block until state version differs from `version` or timeout."""
        with self._changed:
            self._changed.wait_for(lambda: self._version != version, timeout)
            return self._version, dict(self.state)

    # -- commands ----------------------------------------------------------

    def _write(self, frame):
        if self._serial is None:
            raise ConnectionError("receiver not connected")
        with self._write_lock:
            self._serial.write(frame)

    def refresh(self):
        self._write(p.STATUS_REQUEST)

    def set_power(self, on):
        self._write(p.remote_command(p.MAIN_POWER_ON if on else p.MAIN_POWER_OFF))
        # Power-on does not always report back; ask for full status shortly after.
        threading.Timer(3.0 if on else 1.0, self._safe_refresh).start()

    def _safe_refresh(self):
        try:
            self.refresh()
        except ConnectionError:
            pass

    def volume_step(self, up):
        self._write(p.remote_command(p.VOLUME_UP if up else p.VOLUME_DOWN))

    def set_volume(self, db):
        self._write(p.set_main_volume_command(db))

    def set_subwoofer_level(self, db):
        self._write(p.set_subwoofer_level_command(db))

    def set_mute(self, on):
        self._write(p.remote_command(p.MUTE_ON if on else p.MUTE_OFF))

    def set_input(self, name):
        self._write(p.remote_command(p.INPUT_COMMANDS[name]))

    def set_program(self, name):
        self._write(p.remote_command(p.PROGRAM_COMMANDS[name]))

    def set_speaker(self, setting, value):
        prefix, values = p.SPEAKER_COMMANDS[setting]
        self._write(p.system_command(prefix + values[value]))
        # Speaker settings are not reported back individually; re-read status.
        threading.Timer(0.5, self._safe_refresh).start()
