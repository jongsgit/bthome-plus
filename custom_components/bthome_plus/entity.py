from homeassistant.helpers.entity import Entity,DeviceInfo
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH
from .protocol import DOMAIN
class NodeEntity(Entity):
    _attr_should_poll=False
    _attr_has_entity_name=True
    def __init__(self,node,key,name):
        self.node=node;self._attr_unique_id=f"{node.address}_{key}";self._attr_name=name
        self._attr_device_info=DeviceInfo(identifiers={(DOMAIN,node.address)},connections={(CONNECTION_BLUETOOTH,node.address)},name=node.entry.title,manufacturer="Nordic Semiconductor",model="nRF54L15 Tag (BTHP)")
    @property
    def available(self):return self.node.available
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.node.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda:self.node.listeners.discard(self.async_write_ha_state))
