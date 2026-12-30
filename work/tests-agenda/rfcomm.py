"""Direct Windows RFCOMM transport (experimental; requires a paired device).

No protocol commands are sent by this module. Uses the RFCOMM protocol UUID and BT_PORT_ANY observed in Studio; no arbitrary channels are probed.
"""
import ctypes
import re
import select
import socket
import struct
import time
import uuid

RFCOMM_PROTOCOL = uuid.UUID("00000003-0000-1000-8000-00805f9b34fb")
BT_PORT_ANY = 0xffffffff

def native_address(address):
    """Observed in Studio 5.0.574 BluetoothIO.dll, verified against Curio 2."""
    return struct.pack("<HQ16sI", int(socket.AF_BLUETOOTH),
                       int(address.replace(":", ""), 16), RFCOMM_PROTOCOL.bytes_le, BT_PORT_ANY)


class RFCOMM:
    def __init__(self, address, timeout=3, connect_timeout=15):
        if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", address):
            raise ValueError("Invalid Bluetooth address")
        self.timeout = timeout
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM,
                                  socket.BTPROTO_RFCOMM)
        self._buffer = bytearray()
        try:
            self.sock.setblocking(False)
            # SOCKADDR_BTH matches the verified official application route.
            addr = native_address(address)
            ws = ctypes.WinDLL("ws2_32")
            ws.connect.argtypes = [ctypes.c_size_t, ctypes.c_void_p, ctypes.c_int]
            ws.connect.restype = ctypes.c_int
            ws.WSAGetLastError.restype = ctypes.c_int
            native = ctypes.create_string_buffer(addr)
            rc = ws.connect(self.sock.fileno(), native, len(addr))
            if rc != 0:
                error = ws.WSAGetLastError()
                if error not in (10035, 10036, 10037):
                    raise OSError(error, "RFCOMM connect failed")
                _, writable, exceptional = select.select([], [self.sock], [self.sock], connect_timeout)
                if not (writable or exceptional):
                    raise TimeoutError("RFCOMM connect timed out")
                error = self.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if error:
                    raise OSError(error, "RFCOMM connect failed")
            self.sock.settimeout(timeout)
        except BaseException:
            self.close()
            raise

    def write(self, data):
        self.sock.sendall(data)
        return len(data)

    def flush(self):
        pass

    def read_until(self, delimiter=b"\x03", size=256):
        deadline = time.monotonic() + self.timeout
        try:
            while True:
                index = self._buffer.find(delimiter)
                if index >= 0 and index + len(delimiter) <= size:
                    length = index + len(delimiter)
                    result = bytes(self._buffer[:length])
                    del self._buffer[:length]
                    return result
                if len(self._buffer) >= size:
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self.sock.settimeout(remaining)
                try:
                    chunk = self.sock.recv(size - len(self._buffer))
                except socket.timeout:
                    break
                if not chunk:
                    raise ConnectionError("RFCOMM peer closed connection")
                self._buffer.extend(chunk)
            result = bytes(self._buffer[:size])
            del self._buffer[:size]
            return result
        finally:
            self.sock.settimeout(self.timeout)

    def reset_input_buffer(self):
        self._buffer.clear()
        self.sock.setblocking(False)
        try:
            for _ in range(16):
                try:
                    chunk = self.sock.recv(4096)
                except BlockingIOError:
                    break
                if not chunk:
                    raise ConnectionError("RFCOMM peer closed connection")
        finally:
            self.sock.settimeout(self.timeout)

    def close(self):
        self.sock.close()
