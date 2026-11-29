"""Bluetooth discovery and physical ECDH commissioning."""
import asyncio
import logging
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS
from .protocol import DOMAIN,UUID,metadata,PROFILES
from .transport import exchange,propose_pair

_LOGGER=logging.getLogger(__name__)
class BTHPFlow(ConfigFlow,domain=DOMAIN):
    VERSION=1
    address=None
    profile=None

    async def async_step_bluetooth(self,discovery_info):
        report=metadata(discovery_info.service_data.get(UUID))
        if report is None:
            return self.async_abort(reason="not_supported")
        self.address=discovery_info.address.upper()
        self.profile=report.profile
        await self.async_set_unique_id(self.address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"]={"name":PROFILES[self.profile]["name"]}
        return await self.async_step_pair()

    async def async_step_user(self,user_input=None):
        found={}
        configured=self._async_current_ids()
        for info in bluetooth.async_discovered_service_info(self.hass,True):
            report=metadata(info.service_data.get(UUID))
            if report and info.address.upper() not in configured:
                found[info.address.upper()]=report.profile
        if not found:
            return self.async_abort(reason="no_devices_found")
        if user_input is not None and user_input[CONF_ADDRESS] in found:
            self.address=user_input[CONF_ADDRESS];self.profile=found[self.address]
            await self.async_set_unique_id(self.address)
            self._abort_if_unique_id_configured()
            self.context["title_placeholders"]={"name":PROFILES[self.profile]["name"]}
            return await self.async_step_pair()
        return self.async_show_form(step_id="user",data_schema=vol.Schema({vol.Required(CONF_ADDRESS):vol.In(found)}))


    async def async_step_pair(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                async with asyncio.timeout(60):
                    key=getattr(self,"_key",None)
                    if key is not None:
                        try:
                            await exchange(self.hass,self.address,key)
                        except Exception:
                            pass
                        else:
                            return self._finish_pair(key)
                    key=await propose_pair(self.hass,self.address,self._remember_key)
                    return self._finish_pair(key)
            except Exception as exc:
                _LOGGER.warning("BTHP commissioning failed: %s: %s",type(exc).__name__,str(exc))
                errors["base"]="cannot_connect"
        return self.async_show_form(step_id="pair",data_schema=vol.Schema({}),errors=errors)

    def _remember_key(self,key):
        self._key=key

    def _finish_pair(self,key):
        encoded=key.hex()
        self._key=None
        return self.async_create_entry(title=f"{PROFILES[self.profile]['name']} {self.address[-5:]}",data={"address":self.address,"profile":self.profile,"bindkey":encoded})
