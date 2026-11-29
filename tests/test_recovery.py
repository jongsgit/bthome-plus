"""Recovery decisions must use live state and not stale HA candidates."""
import importlib
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch,AsyncMock

ROOT=Path(__file__).resolve()
while not (ROOT/"custom_components"/"bthome_plus"/"transport.py").exists():
    ROOT=ROOT.parent
    if ROOT==ROOT.parent: raise RuntimeError("repository root not found")
package=types.ModuleType("_bthp_test")
package.__path__=[str(ROOT/"custom_components"/"bthome_plus")]
bleak=types.ModuleType("bleak_retry_connector")
bleak.BleakClientWithServiceCache=object
bleak.establish_connection=AsyncMock()
ha=types.ModuleType("homeassistant")
components=types.ModuleType("homeassistant.components")
components.bluetooth=types.SimpleNamespace(async_ble_device_from_address=lambda *a,**kw:object())
with patch.dict(sys.modules,{"_bthp_test":package,"bleak_retry_connector":bleak,"homeassistant":ha,"homeassistant.components":components}):
    t=importlib.import_module("_bthp_test.transport")

class Recovery(unittest.IsolatedAsyncioTestCase):
    def test_states(self):
        key=bytes(16)
        self.assertEqual(t.pairing_action(bytes([1,1,31,0x41]),key),"new")
        self.assertEqual(t.pairing_action(bytes([1,1,31,0x42]),key),"recover")
        self.assertEqual(t.pairing_action(bytes([1,1,31,0xc0]),key),"recover")
        self.assertEqual(t.pairing_action(bytes([1,1,31,0xc1]),None),"new")
        for state,code in [(0x42,"pending"),(0xc0,"already_paired"),(0x01,"unsupported_firmware")]:
            with self.assertRaises(t.CommissioningError) as cm:
                t.pairing_action(bytes([1,1,31,state]),None)
            self.assertEqual(cm.exception.code,code)
    async def test_reboot_stale_candidate_and_cleanup_failure(self):
        client=types.SimpleNamespace(read_gatt_char=AsyncMock(return_value=bytes([1,1,31,0x41])),disconnect=AsyncMock(side_effect=RuntimeError("cleanup")))
        old=bytes(16);new=bytes([1])*16;remember=unittest.mock.Mock()
        with patch.object(t,"establish_connection",AsyncMock(return_value=client)) as connect,patch.object(t,"_pair_new",AsyncMock(return_value=new)) as pair,patch.object(t,"_commission_ping",AsyncMock()) as ping:
            self.assertEqual(await t.propose_pair(None,"device",remember,old),new)
            connect.assert_awaited_once()
            pair.assert_awaited_once()
            ping.assert_not_awaited()
            remember.assert_called_once_with(None)
    async def test_pending_candidate_recovery(self):
        client=types.SimpleNamespace(read_gatt_char=AsyncMock(return_value=bytes([1,1,31,0x42])),disconnect=AsyncMock())
        key=bytes(16)
        with patch.object(t,"establish_connection",AsyncMock(return_value=client)),patch.object(t,"_commission_ping",AsyncMock()) as ping,patch.object(t,"_pair_new",AsyncMock()) as pair:
            self.assertEqual(await t.propose_pair(None,"device",lambda k:None,key),key)
            ping.assert_awaited_once_with(client,"device",key)
            pair.assert_not_awaited()
    async def test_stage_failure(self):
        with self.assertRaises(t.CommissioningError) as cm:
            await t._step("device","read fragment 4",AsyncMock(side_effect=RuntimeError("GATT 133")))
        self.assertEqual(cm.exception.stage,"read fragment 4")
