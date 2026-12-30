"""Conservative GP-GL transport for the Curio 2 (Bluetooth SPP).

Protocol references: fablabnbg/inkscape-silhouette Commands.md and issue #72.
Only the firmware, status and position queries are used by the normal UI.
"""
import re
import time

import serial
from serial.tools import list_ports
from rfcomm import RFCOMM

ETX = b"\x03"
STATUS = {"0": "Prête", "1": "En mouvement", "2": "Support absent", "3": "En pause", "4": "Annulée"}


def bluetooth_ports():
    return [p for p in list_ports.comports()
            if "BTHENUM" in p.hwid.upper() and "000000000000_" not in p.hwid.upper()]


class Curio:
    def __init__(self):
        self.link = None
        self.firmware = ""
        self.last_response_at = None

    def close(self):
        if self.link is not None:
            self.link.close()
        self.link = None
        self.firmware = ""
        self.last_response_at = None

    def connect(self, port):
        self.close()
        selected = next((p for p in bluetooth_ports() if p.device == port), None)
        if selected is None:
            raise RuntimeError("Sélectionne le port Bluetooth sortant de la Curio 2.")
        match = re.search(r"&([0-9A-F]{12})_", selected.hwid.upper())
        if not match or match.group(1) == "000000000000":
            raise RuntimeError("Adresse Bluetooth sortante introuvable.")
        address = ":".join(re.findall(r"..", match.group(1)))
        self.link = RFCOMM(address, timeout=3)
        try:
            time.sleep(.3);self.link.reset_input_buffer()
            self.firmware = self._query(b"FG" + ETX,lambda text:bool(re.fullmatch(r"CURIO\s*2\s+V[0-9.]+",text,re.I)))
            return self.firmware
        except Exception:
            self.close()
            raise

    def _query(self, command, expected=lambda _:True):
        if self.link is None:
            raise RuntimeError("Machine non connectée.")
        # No replay after timeout: a late response of the same type cannot be
        # identified reliably; close and invalidate instead of displaying stale data.
        try:
            self.link.write(command)
            self.link.flush()
            result = self.link.read_until(ETX, 256)
            if not result.endswith(ETX):
                raise RuntimeError("Réponse incomplète ou absente de la Curio.")
            message = result[:-1].decode("ascii", errors="strict").strip()
            if not expected(message):
                raise RuntimeError("Réponse Bluetooth inattendue : état non vérifié.")
            self.last_response_at = time.monotonic()
            return message
        except Exception:
            self.close()
            raise

    def status(self):
        code = self._query(b"\x1b\x05",lambda text:bool(re.fullmatch(r"\d+",text)))
        return code, STATUS.get(code, "État inconnu (" + code + ")")

    def position(self):
        result = self._query(b"G" + ETX,lambda text:bool(re.fullmatch(r"\s*-?\d+\s*,\s*-?\d+\s*,\s*-?\d+\s*",text)))
        match = re.fullmatch(r"\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*", result)
        if not match:
            raise RuntimeError("Position illisible : " + result)
        return tuple(map(int, match.groups()))

    def _wait_ready(self):
        for _ in range(10):
            code, label = self.status()
            if code == "0":
                return
            if code != "1":
                raise RuntimeError("Machine : " + label)
            time.sleep(.25)
        raise RuntimeError("La machine ne revient pas à l'état prêt.")

    def small_move_test(self, report=print):
        """For a physically cleared machine, from near origin only. No tool lowering."""
        if not self.firmware:
            raise RuntimeError("Identifier la machine d'abord.")
        self._wait_ready()
        initial = self.position()
        report(f"Position initiale : {initial[:2]}")
        if not all(-2 <= value <= 5 for value in initial[:2]):
            raise RuntimeError("Position initiale inattendue : aucun mouvement envoyé.")
        self.link.write(b"M100,100" + ETX)
        self.link.flush()
        time.sleep(.4)
        self._wait_ready()
        arrived = self.position()
        report(f"Position mesurée : {arrived[:2]}")
        if not all(abs(value - 100) <= 3 for value in arrived[:2]):
            raise RuntimeError("Position inattendue : test arrêté avant le retour.")
        self.link.write(b"M0,0" + ETX)
        self.link.flush()
        time.sleep(.4)
        self._wait_ready()
        final = self.position()
        report(f"Retour : {final[:2]}")
        if not all(abs(value) <= 3 for value in final[:2]):
            raise RuntimeError("Retour à l'origine non confirmé.")
        return initial, arrived, final

    def trace_empty(self, paths, report=print, cancelled=lambda:False):
        """Only for an empty machine, small reference geometry, in GP-GL units.

        Paths use (x,y) coordinates (20 units/mm); D may lower an empty holder.
        No force, depth, tool selection, or firmware commands are sent.
        """
        if not self.firmware:
            raise RuntimeError("Identifier la machine d'abord.")
        if not paths or sum(len(p) for p in paths)>24:
            raise ValueError("Le test à vide est limité à 24 sommets.")
        if any(len(p)<3 for p in paths) or any(not(60<=x<=400 and 60<=y<=400) for p in paths for x,y in p):
            raise ValueError("Les tracés de test doivent rester entre 3 et 20 mm de l'origine.")
        self._wait_ready()
        initial=self.position()
        if not all(-2<=v<=5 for v in initial[:2]):
            raise RuntimeError("Position initiale inattendue : aucun tracé envoyé.")
        def segment(command,x,y):
            if cancelled():raise RuntimeError("Test interrompu entre deux segments.")
            self.link.write(f"{command}{y},{x}".encode("ascii")+ETX)
            self.link.flush();time.sleep(.4);self._wait_ready()
            actual=self.position()
            report(f"{command} {x/20:.2f}, {y/20:.2f} mm → position {actual[:2]}")
            if abs(actual[0]-y)>3 or abs(actual[1]-x)>3:
                raise RuntimeError("Position inattendue : aucun autre mouvement envoyé.")
        for path in paths:
            segment("M",*path[0])
            for point in path[1:]+path[:1]:segment("D",*point)
        segment("M",0,0)
        return self.position()

