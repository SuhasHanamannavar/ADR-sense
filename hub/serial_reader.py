"""The ONLY process allowed to open the COM port. Auto-reconnects; never
fabricates a frame when hardware is absent or unplugged."""
from __future__ import annotations

import glob
import json
import threading
import time

from .protocol import validate_sensor_frame


class SerialReader:
    def __init__(self, settings, on_frame, on_status):
        self.settings = settings
        self.on_frame = on_frame
        self.on_status = on_status
        self._stop = threading.Event()
        self._port = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self._stop.set()
        if self._port:
            try:
                self._port.close()
            except Exception:
                pass

    def write_line(self, obj: dict) -> bool:
        if not self._port:
            return False
        try:
            self._port.write((json.dumps(obj) + "\n").encode())
            return True
        except Exception:
            return False

    @staticmethod
    def _candidate_ports():
        try:
            from serial.tools import list_ports
            return [p.device for p in list_ports.comports()]
        except Exception:
            pass
        return sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")
                      + glob.glob("/dev/cu.*") + ["COM3", "COM4", "COM5"])

    def _run(self):
        while not self._stop.is_set():
            try:
                import serial  # pyserial, local-only; never imported on Vercel
            except ImportError:
                self.on_status("disconnected", "pyserial not installed")
                time.sleep(self.settings.serial_reconnect_delay)
                continue
            ports = [self.settings.serial_port] if self.settings.serial_port else self._candidate_ports()
            opened = False
            for device in ports:
                if not device:
                    continue
                try:
                    self._port = serial.Serial(device, self.settings.serial_baud,
                                                timeout=self.settings.serial_timeout)
                    opened = True
                    self.on_status("connected", device)
                    break
                except Exception:
                    self._port = None
            if not opened:
                self.on_status("disconnected", "no usable serial device")
                time.sleep(self.settings.serial_reconnect_delay)
                continue
            try:
                while not self._stop.is_set():
                    line = self._port.readline()
                    if not line:
                        continue
                    try:
                        raw = json.loads(line.decode(errors="replace"))
                    except json.JSONDecodeError:
                        continue
                    result = validate_sensor_frame(raw)
                    if result.ok and result.value is not None:
                        self.on_frame(result.value, time.time())
            except Exception:
                self.on_status("disconnected", "serial read error; reconnecting")
            finally:
                try:
                    if self._port:
                        self._port.close()
                except Exception:
                    pass
                self._port = None
                time.sleep(self.settings.serial_reconnect_delay)
