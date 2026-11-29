"""BTHome Plus: one config entry per device, passive telemetry and GATT control."""
import asyncio
from homeassistant.components import bluetooth
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from .protocol import DOMAIN,UUID,BTHOME,COLORS,metadata,telemetry
from .transport import exchange

PLATFORMS=[Platform.SENSOR,Platform.EVENT,Platform.SELECT]
class Node:
    def __init__(self,hass,entry):
        self.hass=hass;self.entry=entry;self.address=entry.data["address"]
        self.key=bytes.fromhex(entry.data["bindkey"])
        self.report=None;self.values={};self.available=False
        self.listeners=set();self.events=set();self.last_meta=-1;self.last_data=-1
        self.last_packet=None;self.color=None;self.lock=asyncio.Lock()
        self.last_write=-1;self.started=hass.loop.time()

    @callback
    def publish(self):
        for cb in tuple(self.listeners):cb()

    @callback
    def receive(self,info,change):
        self.available=True
        report=metadata(info.service_data.get(UUID))
        if report and info.time>self.last_meta:
            previous=self.report;self.report=report;self.last_meta=info.time
            if info.time>=self.last_write and (previous is None or previous.boot!=report.boot or previous.color!=report.color):
                self.color=report.color
            if previous and previous.boot==report.boot:
                delta=(report.presses-previous.presses)&0xffff
                if 0<delta<0x8000 and info.time>=self.started:
                    for cb in tuple(self.events):cb(delta)
            elif previous:
                self.last_packet=None
        data=telemetry(info.service_data.get(BTHOME))
        if data is not None and info.time>self.last_data and data["packet_id"]!=self.last_packet:
            self.last_packet=data["packet_id"];self.last_data=info.time
            self.values={k:v for k,v in data.items() if k not in ("packet_id","button")}
        self.publish()

    @callback
    def unavailable(self,_info):
        self.available=False;self.publish()

    async def set_rgb(self,color):
        if color not in COLORS:raise HomeAssistantError("Unknown RGB color")
        async with self.lock:
            try:
                async with asyncio.timeout(45):
                    value=await exchange(self.hass,self.address,self.key,1,1,bytes([COLORS.index(color)]))
                if len(value)!=1 or value[0]!=COLORS.index(color):raise ValueError("RGB acknowledgement mismatch")
            except Exception as exc:
                raise HomeAssistantError(f"Tag command failed: {type(exc).__name__}: {exc}") from exc
            self.color=value[0];self.last_write=self.hass.loop.time();self.publish()

async def async_setup_entry(hass,entry):
    node=Node(hass,entry);entry.runtime_data=node
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    entry.async_on_unload(bluetooth.async_register_callback(hass,node.receive,{"address":node.address},bluetooth.BluetoothScanningMode.PASSIVE))
    entry.async_on_unload(bluetooth.async_track_unavailable(hass,node.unavailable,node.address,connectable=True))
    return True

async def async_unload_entry(hass,entry):
    return await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
