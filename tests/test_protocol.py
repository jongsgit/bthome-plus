import importlib.util
import sys
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("protocol",Path(__file__).parents[1]/"custom_components/bthome_plus/protocol.py")
p=importlib.util.module_from_spec(spec);sys.modules[spec.name]=p;spec.loader.exec_module(p)
class TestProtocol(unittest.TestCase):
    def test_meta(self):
        self.assertEqual(p.metadata(bytes.fromhex("0101785634120201051f")),p.Metadata(1,0x12345678,258,5,31))
        self.assertIsNone(p.metadata(b"invalid"))
    def test_bthome(self):
        d=p.telemetry(bytes.fromhex("4000070285ff03d71104138a010c020c3a01515226"))
        self.assertEqual(d,{"packet_id":7,"temperature":-1.23,"humidity":45.67,"pressure":1008.83,"voltage":3.074,"button":1,"acceleration":9.81})
        self.assertIsNone(p.telemetry(bytes.fromhex("40000702ff")))
    def test_command(self):
        key=bytes(range(16));nonce=bytes(range(16,32));tx=0x04030201
        cmd=p.command(key,nonce,1,1,tx,b"\x05")
        self.assertEqual(cmd[:12].hex(),"010101010102030405000000")
        body=bytes.fromhex("010001010102030405000000")
        response=body+p.tag(key,nonce,b"R",body)
        self.assertEqual(p.reply(key,nonce,response,1,tx),b"\x05")
        with self.assertRaises(ValueError):p.reply(key,nonce,response[:-1]+bytes([response[-1]^1]),1,tx)
        with self.assertRaises(ValueError):p.reply(key,nonce,response,1,tx+1)
    def test_commissioning_derivation(self):
        shared=bytes(range(32));ha=b"\x04"+bytes(range(64));tag=b"\x04"+bytes(range(64,128))
        key,colors=p.derive_pair(shared,ha,tag)
        self.assertEqual(len(key),16)
        self.assertEqual(len(colors),6)
        self.assertNotIn("off",colors)
        self.assertNotEqual(p.derive_pair(shared,tag,ha)[0],key)
        self.assertNotEqual(p.derive_pair(bytes(32),ha,tag)[0],key)
        self.assertEqual(len(p.commitment(ha)),16)
        self.assertNotEqual(p.commitment(ha),p.commitment(tag))
        with self.assertRaises(ValueError):p.derive_pair(b"",ha,tag)
        with self.assertRaises(ValueError):p.commitment(b"invalid")
if __name__=="__main__":unittest.main()
