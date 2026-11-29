from homeassistant.components.select import SelectEntity
from .entity import NodeEntity
from .protocol import COLORS
async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([TagRGB(entry.runtime_data)])
class TagRGB(NodeEntity,SelectEntity):
    _attr_options=list(COLORS)
    _attr_icon="mdi:led-on"
    def __init__(self,node):super().__init__(node,"rgb","RGB LED")
    @property
    def current_option(self):
        return COLORS[self.node.color] if self.node.color is not None else None
    async def async_select_option(self,option):await self.node.set_rgb(option)
