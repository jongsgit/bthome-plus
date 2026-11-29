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
                async with asyncio.timeout(45):
                    self._key,self._colors=await propose_pair(self.hass,self.address)
            except Exception as exc:
                _LOGGER.warning("BTHP pairing proposal failed: %s",type(exc).__name__)
                errors["base"]="cannot_connect"
            else:
                return await self.async_step_confirm()
        return self.async_show_form(step_id="pair",data_schema=vol.Schema({}),errors=errors)

    async def async_step_confirm(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                async with asyncio.timeout(45):
                    await exchange(self.hass,self.address,self._key)
            except Exception as exc:
                _LOGGER.warning("BTHP pairing confirmation failed: %s",type(exc).__name__)
                errors["base"]="not_confirmed"
            else:
                key=self._key.hex()
                self._key=None
                return self.async_create_entry(title=f"{PROFILES[self.profile]['name']} {self.address[-5:]}",data={"address":self.address,"profile":self.profile,"bindkey":key})
        return self.async_show_form(step_id="confirm",data_schema=vol.Schema({}),errors=errors,
            description_placeholders={"colors":" → ".join(self._colors)})
