"""Experimental BTHP v1, separate from official BTHome v2."""
import hashlib
import hmac
import struct
from dataclasses import dataclass

DOMAIN = "bthome_plus"
UUID = "5eaf1000-7652-4e8a-9f02-b3cb3d8b5120"
SCHEMA = "5eaf1001-7652-4e8a-9f02-b3cb3d8b5120"
CHALLENGE = "5eaf1002-7652-4e8a-9f02-b3cb3d8b5120"
COMMAND = "5eaf1003-7652-4e8a-9f02-b3cb3d8b5120"
RESPONSE = "5eaf1004-7652-4e8a-9f02-b3cb3d8b5120"
BTHOME = "0000fcd2-0000-1000-8000-00805f9b34fb"
COLORS = ("off","red","green","yellow","blue","magenta","cyan","white")
PROFILES = {1: {"name": "nRF54L15 Tag", "properties": {1: COLORS}}}
@dataclass(frozen=True)
class Metadata:
    profile: int
    boot: int
    presses: int
    color: int
    caps: int

def metadata(data):
    if data is None or len(data)!=10 or data[0]!=1:
        return None
    version,profile,boot,presses,color,caps=struct.unpack("<BBIHBB",data)
    if profile not in PROFILES or color>=len(COLORS):
        return None
    return Metadata(profile,boot,presses,color,caps)

OBJECTS = {
    0: ("packet_id",1,False,1), 2: ("temperature",2,True,100),
    3: ("humidity",2,False,100), 4: ("pressure",3,False,100),
    0x0c: ("voltage",2,False,1000), 0x3a: ("button",1,False,1),
    0x51: ("acceleration",2,False,1000),
}
def telemetry(data):
    if not data or data[0]!=0x40:
        return None
    out={};i=1
    while i<len(data):
        obj=data[i];i+=1
        if obj not in OBJECTS:
            return None
        name,n,signed,scale=OBJECTS[obj]
        if i+n>len(data) or name in out:
            return None
        val=int.from_bytes(data[i:i+n],"little",signed=signed);i+=n
        out[name]=val if scale==1 else val/scale
    return out if "packet_id" in out else None

def tag(key,nonce,kind,body):
    return hmac.new(key,nonce+kind+body,hashlib.sha256).digest()[:8]

def command(key,nonce,op,prop,tx,value=b""):
    if len(key)!=16 or len(nonce)!=16 or len(value)>4:
        raise ValueError("Invalid command size")
    body=struct.pack("<BBBBI4s",1,op,prop,len(value),tx,value.ljust(4,b"\0"))
    return body+tag(key,nonce,b"C",body)

def reply(key,nonce,data,prop,tx):
    if len(data)!=20 or not hmac.compare_digest(data[12:],tag(key,nonce,b"R",data[:12])):
        raise ValueError("Invalid authenticated response")
    version,status,property_id,n,transaction,value=struct.unpack("<BBBBI4s",data[:12])
    if version!=1 or property_id!=prop or transaction!=tx or n>4 or status:
        raise ValueError("Device rejected command or invalid reply")
    return value[:n]

PAIR_WRITE="5eaf1005-7652-4e8a-9f02-b3cb3d8b5120"
PAIR_READS=tuple(f"5eaf100{i}-7652-4e8a-9f02-b3cb3d8b5120" for i in range(6,10))
PAIR_COMMIT="5eaf100a-7652-4e8a-9f02-b3cb3d8b5120"
def commitment(public):
    if len(public)!=65 or public[0]!=4:
        raise ValueError("Invalid uncompressed P-256 public key")
    return hashlib.sha256(public).digest()[:16]
def derive_pair(shared,ha_public,tag_public):
    if len(shared)!=32 or len(ha_public)!=65 or len(tag_public)!=65:
        raise ValueError("Invalid ECDH material")
    derived=hmac.new(shared,b"BTHP commissioning v1"+ha_public+tag_public,hashlib.sha256).digest()
    v=int.from_bytes(derived[16:19],"little")
    colors=[]
    for _ in range(6):
        colors.append(COLORS[1+v%7]);v//=7
    return derived[:16],tuple(colors)
