"""Short authenticated GATT transactions through HA Bluetooth proxies."""
import secrets
import logging
from time import monotonic

_LOGGER=logging.getLogger(__name__)
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from .protocol import SCHEMA,CHALLENGE,COMMAND,RESPONSE,command,reply

async def exchange(hass,address,key,op=0,prop=0,value=b""):
    device=bluetooth.async_ble_device_from_address(hass,address,connectable=True)
    if device is None:
        raise RuntimeError("Tag is not reachable via an active Bluetooth proxy")
    start=monotonic()
    client=None
    stage="connect"
    try:
        client=await establish_connection(BleakClientWithServiceCache,device,"BTHome Plus")
        connected=monotonic()
        stage="authenticated command"
        result=await exchange_connected(client,key,op,prop,value)
        done=monotonic()
        _LOGGER.info("BTHP %s op=%d connect=%.0f ms GATT=%.0f ms",address,op,(connected-start)*1000,(done-connected)*1000)
        return result
    except BaseException as exc:
        _LOGGER.warning("BTHP %s %s failed after %.0f ms: %s",address,stage,(monotonic()-start)*1000,type(exc).__name__)
        raise
    finally:
        if client is not None:
            before=monotonic()
            try:
                await client.disconnect()
            finally:
                _LOGGER.info("BTHP %s disconnect=%.0f ms",address,(monotonic()-before)*1000)

async def exchange_connected(client,key,op=0,prop=0,value=b""):
    # The profile is validated during commissioning. The authenticated reply
    # still validates the protocol version and transaction ID on every command.
    nonce=bytes(await client.read_gatt_char(CHALLENGE))
    tx=secrets.randbits(32)
    await client.write_gatt_char(COMMAND,command(key,nonce,op,prop,tx,value),response=True)
    return reply(key,nonce,bytes(await client.read_gatt_char(RESPONSE)),prop,tx)

async def propose_pair(hass,address,remember):
    import hmac
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    from .protocol import PAIR_WRITE,PAIR_READS,PAIR_COMMIT,commitment,derive_pair
    device=bluetooth.async_ble_device_from_address(hass,address,connectable=True)
    if device is None:raise RuntimeError("Tag not reachable")
    client=await establish_connection(BleakClientWithServiceCache,device,"BTHome Plus",use_services_cache=False)
    try:
        schema=bytes(await client.read_gatt_char(SCHEMA))
        if len(schema)!=4 or schema[0]!=1 or schema[1]!=1 or not (schema[3]&0x40):
            raise RuntimeError("Tag firmware v0.3.0 or newer required")
        if (schema[3]&0x3f)!=1:
            raise RuntimeError("Tag is paired or a proposal is pending")
        private=ec.generate_private_key(ec.SECP256R1())
        public=private.public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)
        await client.write_gatt_char(PAIR_WRITE,b"\xff"+commitment(public),response=True)
        peer_commit=bytes(await client.read_gatt_char(PAIR_COMMIT))
        if len(peer_commit)!=16:raise ValueError("Invalid Tag commitment")
        for i in range(4):
            await client.write_gatt_char(PAIR_WRITE,bytes([i])+public[17*i:17*(i+1)],response=True)
        parts=[bytes(await client.read_gatt_char(uuid)) for uuid in PAIR_READS]
        if [len(part) for part in parts]!=[17,17,17,14]:raise ValueError("Invalid Tag public key")
        peer=b"".join(parts)
        if not hmac.compare_digest(commitment(peer),peer_commit):raise ValueError("Tag commitment mismatch")
        peer_key=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),peer)
        shared=private.exchange(ec.ECDH(),peer_key)
        key,_=derive_pair(shared,public,peer)
        # Keep the candidate in the flow even if the final acknowledgement is lost.
        remember(key)
        await exchange_connected(client,key)
        return key
    finally:
        await client.disconnect()
