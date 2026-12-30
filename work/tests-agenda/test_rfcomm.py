"""Local transport-buffer tests. Does not connect to a Bluetooth device."""
import socket
import unittest
from rfcomm import RFCOMM


class TestFrames(unittest.TestCase):
    def setUp(self):
        left, self.peer = socket.socketpair()
        self.link = RFCOMM.__new__(RFCOMM)
        self.link.sock = left
        self.link.timeout = .05
        self.link._buffer = bytearray()

    def tearDown(self):
        self.link.close()
        self.peer.close()

    def test_multiple_frames_in_one_read(self):
        self.peer.sendall(b"0\x03CURIO 2 V1.12\x03")
        self.assertEqual(self.link.read_until(), b"0\x03")
        self.assertEqual(self.link.read_until(), b"CURIO 2 V1.12\x03")

    def test_read_timeout(self):
        self.assertEqual(self.link.read_until(), b"")
        self.peer.sendall(b"partial")
        self.assertEqual(self.link.read_until(), b"partial")

    def test_reset(self):
        self.peer.sendall(b"stale\x03")
        self.link.reset_input_buffer()
        self.assertEqual(self.link.read_until(), b"")

    def test_disconnect(self):
        self.peer.close()
        with self.assertRaises(ConnectionError):
            self.link.read_until()


if __name__ == "__main__":
    unittest.main()
