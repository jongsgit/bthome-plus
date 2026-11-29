from homeassistant.components.sensor import SensorEntity,SensorDeviceClass,SensorStateClass
from .entity import NodeEntity
SENSORS=(
 ("temperature","Temperature",SensorDeviceClass.TEMPERATURE,"°C"),
 ("humidity","Humidity",SensorDeviceClass.HUMIDITY,"%"),
 ("pressure","Pressure",SensorDeviceClass.PRESSURE,"hPa"),
 ("voltage","Supply voltage",SensorDeviceClass.VOLTAGE,"V"),
 ("acceleration","Acceleration magnitude",None,"m/s²"),
)
async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([TagSensor(entry.runtime_data,*desc) for desc in SENSORS])
class TagSensor(NodeEntity,SensorEntity):
    _attr_state_class=SensorStateClass.MEASUREMENT
    def __init__(self,node,key,name,device_class,unit):
        super().__init__(node,key,name);self.key=key
        self._attr_device_class=device_class;self._attr_native_unit_of_measurement=unit
    @property
    def available(self):return super().available and self.key in self.node.values
    @property
    def native_value(self):return self.node.values.get(self.key)
