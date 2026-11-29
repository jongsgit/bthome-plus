"""Short authenticated GATT transactions through HA Bluetooth proxies."""
import asyncio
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
            except Exception as exc:
                _LOGGER.warning("BTHP %s disconnect failed: %s",address,type(exc).__name__)
            finally:
                _LOGGER.info("BTHP %s disconnect=%.0f ms",address,(monotonic()-before)*1000)

async def exchange_connected(client,key,op=0,prop=0,value=b""):
    # The profile is validated during commissioning. The authenticated reply
    # still validates the protocol version and transaction ID on every command.
    nonce=bytes(await client.read_gatt_char(CHALLENGE))
    tx=secrets.randbits(32)
    await client.write_gatt_char(COMMAND,command(key,nonce,op,prop,tx,value),response=True)
    return reply(key,nonce,bytes(await client.read_gatt_char(RESPONSE)),prop,tx)

class CommissioningError(Exception):
    def __init__(self,stage,detail,code="pairing_failed"):
        self.stage=stage
        self.code=code
        super().__init__(f"{stage}: {detail}")

def pairing_action(schema,candidate):
    """Select a recovery path from live state, never from an advertisement."""
    if len(schema)!=4 or schema[0]!=1 or schema[1]!=1 or not (schema[3]&0x40):
        raise CommissioningError("schema","Unsupported firmware","unsupported_firmware")
    state=schema[3]&0x3f
    paired=bool(schema[3]&0x80)
    if state==1:
        return "new"
    if state==2 and candidate is not None:
        return "recover"
    if state==2:
        raise CommissioningError("schema","Incomplete proposal pending","pending")
    if state==0 and paired and candidate is not None:
        return "recover"
    if state==0 and paired:
        raise CommissioningError("schema","Device already paired","already_paired")
    raise CommissioningError("schema",f"Unexpected state {state}","pairing_failed")

async def _step(address,name,operation,timeout=12,code="pairing_failed"):
    start=monotonic()
    try:
        async with asyncio.timeout(timeout):
            value=await operation()
    except Exception as exc:
        elapsed=(monotonic()-start)*1000
        _LOGGER.warning("BTHP %s stage=%s failed after %.0f ms: %s: %s",address,name,elapsed,type(exc).__name__,str(exc))
        raise CommissioningError(name,f"{type(exc).__name__}: {exc}",code) from exc
    _LOGGER.info("BTHP %s stage=%s OK %.0f ms",address,name,(monotonic()-start)*1000)
    return value

async def _commission_ping(client,address,key):
    nonce=bytes(await _step(address,"challenge",lambda:client.read_gatt_char(CHALLENGE)))
    tx=secrets.randbits(32)
    await _step(address,"authenticated PING",lambda:client.write_gatt_char(COMMAND,command(key,nonce,0,0,tx,b""),response=True))
    response=bytes(await _step(address,"authenticated response",lambda:client.read_gatt_char(RESPONSE)))
    try:
        reply(key,nonce,response,0,tx)
    except ValueError as exc:
        raise CommissioningError("verify response",str(exc)) from exc

async def _pair_new(client,address,remember):
    import hmac
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    from .protocol import PAIR_WRITE,PAIR_READS,PAIR_COMMIT,commitment,derive_pair
    private=ec.generate_private_key(ec.SECP256R1())
    public=private.public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)
    await _step(address,"write commitment",lambda:client.write_gatt_char(PAIR_WRITE,b"\xff"+commitment(public),response=True))
    peer_commit=bytes(await _step(address,"read commitment",lambda:client.read_gatt_char(PAIR_COMMIT)))
    if len(peer_commit)!=16:
        raise CommissioningError("read commitment","Invalid length")
    for i in range(4):
        await _step(address,f"write public key {i+1}/4",lambda:client.write_gatt_char(PAIR_WRITE,bytes([i])+public[17*i:17*(i+1)],response=True))
    parts=[]
    for i,uuid in enumerate(PAIR_READS):
        parts.append(bytes(await _step(address,f"read public key {i+1}/4",lambda:client.read_gatt_char(uuid))))
    if [len(part) for part in parts]!=[17,17,17,14]:
        raise CommissioningError("public key","Invalid fragment lengths")
    peer=b"".join(parts)
    if not hmac.compare_digest(commitment(peer),peer_commit):
        raise CommissioningError("public key","Commitment mismatch")
    peer_key=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),peer)
    shared=private.exchange(ec.ECDH(),peer_key)
    key,_=derive_pair(shared,public,peer)
    remember(key)
    await _commission_ping(client,address,key)
    return key

async def propose_pair(hass,address,remember,candidate=None):
    def device_now():
        return bluetooth.async_ble_device_from_address(hass,address,connectable=True)
    device=device_now()
    if device is None:
        raise CommissioningError("connect","No connectable advertisement","link_failed")
    client=await _step(address,"connect",lambda:establish_connection(
        BleakClientWithServiceCache,device,"BTHome Plus",max_attempts=2,
        ble_device_callback=lambda:device_now() or device,
        use_services_cache=False),timeout=50,code="link_failed")
    try:
        schema=bytes(await _step(address,"schema",lambda:client.read_gatt_char(SCHEMA)))
        action=pairing_action(schema,candidate)
        _LOGGER.info("BTHP %s live schema=%s action=%s",address,schema.hex(),action)
        if action=="recover":
            await _commission_ping(client,address,candidate)
            return candidate
        # A new proposal supersedes a volatile candidate from a previous boot.
        remember(None)
        return await _pair_new(client,address,remember)
    finally:
        # Never replace a verified transaction or its original error with a
        # cleanup failure. Cancellation of the config flow itself still propagates.
        try:
            async with asyncio.timeout(8):
                await client.disconnect()
        except Exception as exc:
            _LOGGER.warning("BTHP %s disconnect failed: %s: %s",address,type(exc).__name__,str(exc))
