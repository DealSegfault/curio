import struct, unittest, uuid, socket
from curio import Curio
from rfcomm import native_address

class Fake:
    def __init__(self, response): self.response=response; self.writes=[]; self.closed=False
    def write(self, data): self.writes.append(data)
    def flush(self): pass
    def read_until(self, *_): return self.response
    def close(self): self.closed=True

class TestConnection(unittest.TestCase):
    def test_exact_native_address(self):
        a, b, guid, port=struct.unpack("<HQ16sI",native_address("00:11:22:33:44:55"))
        self.assertEqual(a,socket.AF_BLUETOOTH)
        self.assertEqual(b,0x001122334455)
        self.assertEqual(uuid.UUID(bytes_le=guid),uuid.UUID("00000003-0000-1000-8000-00805f9b34fb"))
        self.assertEqual(port,0xffffffff)
    def test_fresh_position(self):
        d=Curio();link=Fake(b"162,332,10\x03");d.link=link;d.firmware="CURIO 2 V1.12"
        self.assertEqual(d.position(),(162,332,10))
        self.assertIsNotNone(d.last_response_at)
        self.assertEqual(link.writes,[b"G\x03"])
    def test_timeout_disables_connection(self):
        d=Curio();link=Fake(b"");d.link=link;d.firmware="CURIO 2 V1.12";d.last_response_at=1
        with self.assertRaises(RuntimeError):d.position()
        self.assertTrue(link.closed);self.assertEqual(link.writes,[b"G\x03"])
        self.assertIsNone(d.link);self.assertEqual(d.firmware,"");self.assertIsNone(d.last_response_at)
    def test_wrong_reply_invalidated(self):
        d=Curio();link=Fake(b"CURIO 2 V1.12\x03");d.link=link;d.firmware="CURIO 2 V1.12"
        with self.assertRaises(RuntimeError):d.position()
        self.assertTrue(link.closed);self.assertEqual(d.firmware,"")

if __name__ == "__main__": unittest.main()
