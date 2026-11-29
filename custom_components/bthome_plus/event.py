from homeassistant.components.event import EventEntity,EventDeviceClass
from .entity import NodeEntity
async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([TagButton(entry.runtime_data)])
class TagButton(NodeEntity,EventEntity):
    _attr_device_class=EventDeviceClass.BUTTON
    _attr_event_types=["press"]
    def __init__(self,node):super().__init__(node,"button","Button")
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.node.events.add(self.press)
        self.async_on_remove(lambda:self.node.events.discard(self.press))
    def press(self,count):
        self._trigger_event("press",{"press_count":count})
        self.async_write_ha_state()
