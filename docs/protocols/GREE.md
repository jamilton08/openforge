# Gree HVAC Communication Protocol

> **Status:** Fully reverse-engineered, tested  
> **Transport:** UDP unicast + broadcast  
> **Port:** 7000  
> **Encryption:** AES-128-ECB  
> **Applies to:** Gree, Tosot, Cooper & Hunter, Innova, Sinclair, Daizuki, TGM,  
> and any HVAC unit using the Gree Smart WiFi module (CS532AE/AH/AX series)

---

## Table of contents

1. [Overview](#1-overview)
2. [Network architecture](#2-network-architecture)
3. [Message format](#3-message-format)
4. [Encryption](#4-encryption)
5. [Phase 1: Discovery](#5-phase-1-discovery)
6. [Phase 2: Binding](#6-phase-2-binding)
7. [Phase 3: Commands](#7-phase-3-commands)
8. [Phase 4: Status polling](#8-phase-4-status-polling)
9. [Command reference](#9-command-reference)
10. [Status reference](#10-status-reference)
11. [NodeForge normalization](#11-nodeforge-normalization)
12. [Gateway flow diagram](#12-gateway-flow-diagram)
13. [Error handling](#13-error-handling)
14. [Python example](#14-python-example)
15. [C firmware example](#15-c-firmware-example)

---

## 1. Overview

Gree air conditioners contain a WiFi module that communicates over your local
network using UDP on port 7000. The protocol is entirely local — no internet
or Gree cloud server is needed after initial WiFi setup.

The protocol has four phases:

```
DISCOVER  →  find units on the network (broadcast)
BIND      →  exchange encryption keys (unicast)
COMMAND   →  control the unit (unicast, encrypted)
STATUS    →  read current state (unicast, encrypted)
```

All data after the discovery phase is encrypted with AES-128-ECB.

---

## 2. Network architecture

```
                    ┌─────────────────────────────┐
                    │     NodeForge Cloud          │
                    │     (Django + WebSocket)     │
                    └──────────┬──────────────────┘
                               │ WebSocket
                               │
                    ┌──────────┴──────────────────┐
                    │     NodeForge Gateway        │
                    │     (ESP32-S3)               │
                    │                              │
                    │  ┌─────────────────────┐     │
                    │  │ Gree Driver          │     │
                    │  │  - UDP socket :7000  │     │
                    │  │  - AES encrypt/decrypt│    │
                    │  │  - Device registry   │     │
                    │  └─────────────────────┘     │
                    └──────────┬──────────────────┘
                               │ UDP port 7000
                    ┌──────────┼──────────────────┐
                    │          │                   │
              ┌─────┴───┐ ┌───┴─────┐ ┌──────────┴─┐
              │ Gree AC │ │ Gree AC │ │ Gree AC    │
              │ Bedroom │ │ Living  │ │ Office     │
              │ 10.0.0.5│ │ 10.0.0.6│ │ 10.0.0.7  │
              └─────────┘ └─────────┘ └────────────┘

  - Gateway broadcasts UDP scan to 255.255.255.255:7000
  - Each Gree unit responds with its identity
  - Gateway binds to each unit (key exchange)
  - Gateway sends commands / reads status via encrypted UDP
  - Gateway relays everything to cloud over WebSocket
```

---

## 3. Message format

Every UDP message is a JSON object with this structure:

```json
{
  "t": "pack",
  "i": 1,
  "uid": 0,
  "cid": "<sender_id>",
  "tcid": "<target_device_id>",
  "pack": "<base64_encoded_AES_encrypted_JSON>"
}
```

| Field  | Type   | Description                                    |
|--------|--------|------------------------------------------------|
| `t`    | string | Always `"pack"` for encrypted messages         |
| `i`    | int    | Message direction: `1` = request, `0` = response |
| `uid`  | int    | User ID, always `0` for local control          |
| `cid`  | string | Sender's ID (use `"app"` for gateway)          |
| `tcid` | string | Target device's CID (MAC without colons)       |
| `pack` | string | Base64-encoded AES-128-ECB encrypted JSON payload |

The `pack` field, when decrypted and decoded, contains the actual command or
response data as a JSON object.

---

## 4. Encryption

### Algorithm
- **Cipher:** AES-128-ECB (Electronic Codebook mode)
- **Key size:** 16 bytes (128 bits)
- **Padding:** PKCS7

### Keys
There are two keys in the protocol:

| Key         | Value                  | Used for                        |
|-------------|------------------------|---------------------------------|
| Default key | `a3K8Bx%2r8Y7#xDh`    | Discovery responses + bind request |
| Device key  | Unique per device      | All communication after binding |

### Encrypt flow
```
1. Take the JSON payload as a UTF-8 string
2. Pad to 16-byte boundary using PKCS7
3. Encrypt each 16-byte block with AES-128-ECB
4. Base64-encode the encrypted bytes
5. Place the base64 string in the "pack" field
```

### Decrypt flow
```
1. Take the "pack" field (base64 string)
2. Base64-decode to get encrypted bytes
3. Decrypt each 16-byte block with AES-128-ECB
4. Remove PKCS7 padding
5. Parse the resulting UTF-8 string as JSON
```

### Python reference
```python
from Crypto.Cipher import AES
import base64
import json

DEFAULT_KEY = "a3K8Bx%2r8Y7#xDh"

def encrypt(key, plaintext):
    """Encrypt a JSON-serializable object."""
    data = json.dumps(plaintext).encode('utf-8')
    # PKCS7 pad to 16 bytes
    pad_len = 16 - (len(data) % 16)
    data += bytes([pad_len] * pad_len)
    # AES-128-ECB encrypt
    cipher = AES.new(key.encode('utf-8'), AES.MODE_ECB)
    encrypted = cipher.encrypt(data)
    # Base64 encode
    return base64.b64encode(encrypted).decode('utf-8')

def decrypt(key, b64_data):
    """Decrypt a base64-encoded AES payload to a dict."""
    encrypted = base64.b64decode(b64_data)
    cipher = AES.new(key.encode('utf-8'), AES.MODE_ECB)
    decrypted = cipher.decrypt(encrypted)
    # Remove PKCS7 padding
    pad_len = decrypted[-1]
    decrypted = decrypted[:-pad_len]
    return json.loads(decrypted.decode('utf-8'))
```

---

## 5. Phase 1: Discovery

Discovery finds all Gree units on the local network.

### Gateway sends (broadcast)

```
Destination: 255.255.255.255:7000
Direction:   UDP broadcast
Encryption:  None
```

```json
{"t": "scan"}
```

That's it. One tiny JSON broadcast.

### Each Gree unit responds (unicast)

```
Source:       <device_ip>:7000
Direction:   UDP unicast back to gateway
Encryption:  pack field encrypted with DEFAULT KEY
```

```json
{
  "t": "pack",
  "i": 1,
  "uid": 0,
  "cid": "f4911e7f1234",
  "tcid": "",
  "pack": "<encrypted_with_default_key>"
}
```

### Decrypted `pack` payload

```json
{
  "t": "dev",
  "cid": "f4911e7f1234",
  "bc": "gree",
  "brand": "gree",
  "catalog": "gree",
  "mac": "f4911e7f1234",
  "mid": "10001",
  "model": "gree",
  "name": "my ac unit",
  "lock": 0,
  "series": "gree",
  "vender": "1",
  "ver": "V1.20"
}
```

| Field    | Description                                |
|----------|--------------------------------------------|
| `t`      | Always `"dev"` for device announcement     |
| `cid`    | Device ID — MAC address without colons     |
| `brand`  | Brand name                                 |
| `mac`    | Same as CID                                |
| `name`   | User-assigned name (from Gree+ app setup)  |
| `ver`    | Firmware version of the WiFi module        |
| `lock`   | 0 = unlocked, 1 = child lock enabled       |

### What the gateway does with this

```
1. Store the device IP (from UDP source address)
2. Store the CID/MAC as the device ID
3. Store the name for display
4. Mark device as "discovered, not yet bound"
5. Repeat — keep listening for more responses for 3 seconds
6. Multiple units will respond from different IPs
```

---

## 6. Phase 2: Binding

Binding pairs the gateway with a specific unit and exchanges a unique
encryption key. This replaces the default key for all future communication.

### Gateway sends (unicast to device IP)

```
Destination: <device_ip>:7000
Encryption:  pack field encrypted with DEFAULT KEY
```

**Outer message:**
```json
{
  "cid": "app",
  "i": 1,
  "t": "pack",
  "uid": 0,
  "tcid": "f4911e7f1234",
  "pack": "<encrypted_bind_request>"
}
```

**Inner payload (before encryption):**
```json
{
  "mac": "f4911e7f1234",
  "t": "bind",
  "uid": 0
}
```

### Device responds

**Outer message:**
```json
{
  "t": "pack",
  "i": 1,
  "uid": 0,
  "cid": "f4911e7f1234",
  "tcid": "",
  "pack": "<encrypted_bind_response>"
}
```

**Decrypted payload (using DEFAULT KEY):**
```json
{
  "t": "bindok",
  "mac": "f4911e7f1234",
  "key": "jR9g3kL2mN8pQ5w",
  "r": 200
}
```

| Field | Description                                         |
|-------|-----------------------------------------------------|
| `t`   | `"bindok"` = success                                |
| `key` | **The device-specific encryption key (16 chars)**   |
| `r`   | `200` = success, other values = error               |

### What the gateway does with this

```
1. Store the device key — THIS REPLACES THE DEFAULT KEY
2. All future encrypt/decrypt for this device uses the device key
3. Mark device as "bound"
4. Device is now ready to receive commands
```

### Important notes on binding

- Binding is persistent on the device side — it remembers the last bound client
- If someone else binds (e.g., the Gree+ app), your previous binding still works
- The device key does NOT change between power cycles
- You only need to bind once per device, then reuse the key
- Store the device key in NVS so you don't rebind every boot

---

## 7. Phase 3: Commands

Commands change settings on the unit (turn on/off, set temp, change mode, etc.)

### Gateway sends (unicast, encrypted with DEVICE KEY)

**Outer message:**
```json
{
  "cid": "app",
  "i": 0,
  "t": "pack",
  "uid": 0,
  "tcid": "f4911e7f1234",
  "pack": "<encrypted_with_device_key>"
}
```

**Inner payload (before encryption):**
```json
{
  "t": "cmd",
  "opt": ["Pow", "Mod", "SetTem", "WdSpd", "SwUpDn"],
  "p":   [  1,     1,     22,       3,       1      ]
}
```

| Field | Description                                          |
|-------|------------------------------------------------------|
| `t`   | Always `"cmd"` for commands                          |
| `opt` | Array of parameter names to set                      |
| `p`   | Array of values, same order as `opt`                 |

### How opt and p work together

They are parallel arrays. Index 0 of `opt` maps to index 0 of `p`:

```
opt[0] = "Pow"     →  p[0] = 1      →  Power ON
opt[1] = "Mod"     →  p[1] = 1      →  Cool mode
opt[2] = "SetTem"  →  p[2] = 22     →  22°C target
opt[3] = "WdSpd"   →  p[3] = 3      →  Medium fan
opt[4] = "SwUpDn"  →  p[4] = 1      →  Full swing
```

### Device responds

```json
{
  "t": "pack",
  "i": 0,
  "uid": 0,
  "cid": "f4911e7f1234",
  "tcid": "",
  "pack": "<encrypted_response>"
}
```

**Decrypted response:**
```json
{
  "t": "res",
  "r": 200,
  "opt": ["Pow", "Mod", "SetTem", "WdSpd", "SwUpDn"],
  "p":   [  1,     1,     22,       3,       1      ],
  "val": [  1,     1,     22,       3,       1      ]
}
```

| Field | Description                                     |
|-------|-------------------------------------------------|
| `r`   | `200` = success                                 |
| `opt` | Parameters that were set                        |
| `p`   | Values that were requested                      |
| `val` | Values actually applied (may differ from `p`)   |

### You can set one parameter or many

**Single parameter:**
```json
{"t": "cmd", "opt": ["Pow"], "p": [1]}
```

**Many at once:**
```json
{"t": "cmd", "opt": ["Pow","Mod","SetTem","WdSpd","Tur","Lig"], "p": [1,1,22,3,0,1]}
```

---

## 8. Phase 4: Status polling

Read the current state of all parameters from the unit.

### Gateway sends (unicast, encrypted with DEVICE KEY)

**Inner payload:**
```json
{
  "t": "status",
  "mac": "f4911e7f1234",
  "cols": [
    "Pow", "Mod", "SetTem", "WdSpd", "Air", "Blo", "Health",
    "SwhSlp", "Lig", "SwUpDn", "Quiet", "Tur", "StHt",
    "TemUn", "TemSen", "SwingLfRig", "SvSt", "TemRec"
  ]
}
```

| Field  | Description                                    |
|--------|------------------------------------------------|
| `t`    | Always `"status"`                              |
| `mac`  | Target device CID                              |
| `cols` | Array of parameter names you want to read      |

### Device responds

**Decrypted response:**
```json
{
  "t": "dat",
  "r": 200,
  "mac": "f4911e7f1234",
  "cols": [
    "Pow", "Mod", "SetTem", "WdSpd", "Air", "Blo", "Health",
    "SwhSlp", "Lig", "SwUpDn", "Quiet", "Tur", "StHt",
    "TemUn", "TemSen", "SwingLfRig", "SvSt", "TemRec"
  ],
  "dat": [
    1, 1, 22, 3, 0, 0, 0,
    0, 1, 1, 0, 0, 0,
    0, 65, 0, 0, 0
  ]
}
```

| Field  | Description                                    |
|--------|------------------------------------------------|
| `t`    | `"dat"` = data response                        |
| `cols` | Parameter names (same order you requested)     |
| `dat`  | Current values (parallel array to `cols`)       |

### Reading the response

`cols` and `dat` are parallel arrays, same as `opt` and `p`:

```
cols[0]  = "Pow"       →  dat[0]  = 1    →  Power is ON
cols[1]  = "Mod"       →  dat[1]  = 1    →  Cool mode
cols[2]  = "SetTem"    →  dat[2]  = 22   →  Target 22°C
cols[14] = "TemSen"    →  dat[14] = 65   →  Sensor reads 65
                                              65 - 40 = 25°C actual
```

### Temperature sensor decoding

The `TemSen` value has an offset of +40 to avoid negative numbers:

```
actual_celsius = TemSen_value - 40

Examples:
  TemSen = 65  →  65 - 40 = 25°C
  TemSen = 56  →  56 - 40 = 16°C
  TemSen = 80  →  80 - 40 = 40°C
  TemSen = 40  →  40 - 40 =  0°C
```

### Fahrenheit handling

When `TemUn` = 1 (Fahrenheit mode):
- `SetTem` still stores Celsius internally
- `TemRec` indicates half-degree: 0 = whole, 1 = +0.5°F
- Convert: `temp_f = SetTem * 9/5 + 32 + (TemRec * 0.5)`

---

## 9. Command reference

### Power

| Key   | Values | Description        |
|-------|--------|--------------------|
| `Pow` | `0`    | Off                |
|       | `1`    | On                 |

### Mode

| Key   | Values | Description        |
|-------|--------|--------------------|
| `Mod` | `0`    | Auto               |
|       | `1`    | Cool               |
|       | `2`    | Dry                |
|       | `3`    | Fan only           |
|       | `4`    | Heat               |

### Temperature

| Key       | Values   | Description                          |
|-----------|----------|--------------------------------------|
| `SetTem`  | `16`-`30`| Target temperature in Celsius        |
| `TemUn`   | `0`      | Celsius display                      |
|           | `1`      | Fahrenheit display                   |
| `TemRec`  | `0`      | Whole degree (F mode)                |
|           | `1`      | Half degree increment (F mode)       |

### Fan speed

| Key    | Values | Description        |
|--------|--------|--------------------|
| `WdSpd`| `0`    | Auto               |
|        | `1`    | Low                |
|        | `2`    | Medium-Low         |
|        | `3`    | Medium             |
|        | `4`    | Medium-High        |
|        | `5`    | High               |

### Swing (vertical)

| Key      | Values | Description        |
|----------|--------|--------------------|
| `SwUpDn` | `0`    | Off (fixed)        |
|          | `1`    | Full swing         |
|          | `2`    | Fixed up           |
|          | `3`    | Fixed mid-up       |
|          | `4`    | Fixed middle       |
|          | `5`    | Fixed mid-down     |
|          | `6`    | Fixed down         |

### Swing (horizontal)

| Key          | Values | Description        |
|--------------|--------|--------------------|
| `SwingLfRig` | `0`    | Off (fixed)        |
|              | `1`    | Full swing         |
|              | `2`    | Fixed left         |
|              | `3`    | Fixed mid-left     |
|              | `4`    | Fixed middle       |
|              | `5`    | Fixed mid-right    |
|              | `6`    | Fixed right        |

### Features

| Key      | Values | Description                                   |
|----------|--------|-----------------------------------------------|
| `Tur`    | `0`/`1`| Turbo mode (max fan, cool/heat only)          |
| `Quiet`  | `0`/`1`| Quiet mode (min fan)                          |
| `Lig`    | `0`/`1`| Panel display light                           |
| `Health` | `0`/`1`| Health/ionizer mode                           |
| `Blo`    | `0`/`1`| X-Fan (keeps fan running after off, dry/cool) |
| `SwhSlp` | `0`/`1`| Sleep mode                                    |
| `SvSt`   | `0`/`1`| Energy saving mode                            |
| `StHt`   | `0`/`1`| Freeze protection (maintains 8°C)             |
| `Air`    | `0`/`1`| Fresh air valve (if equipped)                 |

### Read-only status

| Key      | Type     | Description                            |
|----------|----------|----------------------------------------|
| `TemSen` | int      | Room temp sensor (value - 40 = °C)     |
| `TemRec` | int      | Half-degree flag for Fahrenheit         |

---

## 10. Status reference

### Complete status read example

```
Gateway sends status request for all columns.
Device responds with current state:

Power:          ON (Pow=1)
Mode:           Cool (Mod=1)
Set temperature: 22°C (SetTem=22)
Fan speed:      Medium (WdSpd=3)
Room temp:      25°C (TemSen=65, 65-40=25)
Swing vertical: Full (SwUpDn=1)
Swing horiz:    Off (SwingLfRig=0)
Turbo:          Off (Tur=0)
Quiet:          Off (Quiet=0)
Light:          On (Lig=1)
Sleep:          Off (SwhSlp=0)
Health:         Off (Health=0)
X-Fan:          Off (Blo=0)
Energy save:    Off (SvSt=0)
Freeze protect: Off (StHt=0)
Temp unit:      Celsius (TemUn=0)
```

---

## 11. NodeForge normalization

The Python SDK uses human-readable names. The driver translates to/from
Gree's native keys automatically. This is the mapping:

### Writable parameters

| Python SDK name       | Gree native | Python values                                    | Gree values       |
|-----------------------|-------------|--------------------------------------------------|--------------------|
| `power`               | `Pow`       | `"on"`, `"off"`                                  | `1`, `0`           |
| `mode`                | `Mod`       | `"auto"`, `"cool"`, `"dry"`, `"fan"`, `"heat"`  | `0`,`1`,`2`,`3`,`4`|
| `temperature`         | `SetTem`    | `16`-`30` (Celsius int)                          | same               |
| `temperature_unit`    | `TemUn`     | `"C"`, `"F"`                                     | `0`, `1`           |
| `fan_speed`           | `WdSpd`     | `"auto"`,`"low"`,`"med_low"`,`"med"`,`"med_hi"`,`"high"` | `0`-`5`   |
| `swing_vertical`      | `SwUpDn`    | `"off"`,`"full"`,`"up"`,`"mid_up"`,`"mid"`,`"mid_down"`,`"down"` | `0`-`6` |
| `swing_horizontal`    | `SwingLfRig`| `"off"`,`"full"`,`"left"`,`"mid_left"`,`"mid"`,`"mid_right"`,`"right"` | `0`-`6` |
| `turbo`               | `Tur`       | `"on"`, `"off"`                                  | `1`, `0`           |
| `quiet`               | `Quiet`     | `"on"`, `"off"`                                  | `1`, `0`           |
| `light`               | `Lig`       | `"on"`, `"off"`                                  | `1`, `0`           |
| `health`              | `Health`    | `"on"`, `"off"`                                  | `1`, `0`           |
| `blow`                | `Blo`       | `"on"`, `"off"`                                  | `1`, `0`           |
| `sleep`               | `SwhSlp`    | `"on"`, `"off"`                                  | `1`, `0`           |
| `energy_save`         | `SvSt`      | `"on"`, `"off"`                                  | `1`, `0`           |
| `freeze_protect`      | `StHt`      | `"on"`, `"off"`                                  | `1`, `0`           |

### Read-only parameters

| Python SDK name          | Gree native | Conversion                            |
|--------------------------|-------------|---------------------------------------|
| `temperature_current`    | `TemSen`    | `value - 40 = Celsius`                |

### Python SDK usage

```python
from nodeforge import discover, connect

# Discover all Gree units on the network
devices = discover(driver="gree")
# Returns: [{"id": "f4911e7f1234", "name": "Living Room AC", "ip": "10.0.0.5"}, ...]

# Connect to a specific unit
ac = connect("f4911e7f1234")

# Turn on, cool mode, 72F
ac.set(power="on", mode="cool", temperature=22, fan_speed="med")

# Read current state
status = ac.status()
print(f"Power: {status.power}")              # "on"
print(f"Mode: {status.mode}")                # "cool"
print(f"Set temp: {status.temperature}C")    # 22
print(f"Room temp: {status.temperature_current}C")  # 25
print(f"Fan: {status.fan_speed}")            # "med"

# Turn off
ac.set(power="off")

# Just change fan speed (other settings stay the same)
ac.set(fan_speed="high")

# Toggle light
ac.set(light="off")
```

---

## 12. Gateway flow diagram

Complete flow from cloud command to AC unit and back:

```
USER clicks "Set 72°F Cool" on NodeForge dashboard
    │
    ▼
DJANGO receives via browser WebSocket
    │  Translates: 72°F → 22°C
    │  Builds command: {"device": "f4911e...", "set": {"temperature": 22, "mode": "cool"}}
    │
    ▼
DJANGO sends to gateway via device WebSocket
    │  JSON: {"type":"command","device_id":"f4911e...","action":"set",
    │         "params":{"Pow":1,"Mod":1,"SetTem":22}}
    │
    ▼
GATEWAY (ESP32) receives WebSocket message
    │  Looks up device in registry → found, driver = "gree"
    │  Looks up device key → "jR9g3kL2mN8pQ5w"
    │
    ▼
GREE DRIVER builds native command
    │  Inner JSON: {"t":"cmd","opt":["Pow","Mod","SetTem"],"p":[1,1,22]}
    │  Encrypts with device key → base64 string
    │  Wraps in outer message with CID and TCID
    │
    ▼
UDP PACKET sent to 10.0.0.5:7000
    │
    ▼
GREE AC receives, decrypts, applies settings
    │  Compressor starts, fan spins up, display shows 22°C
    │
    ▼
GREE AC responds with confirmation
    │  Encrypted response: {"t":"res","r":200,"val":[1,1,22]}
    │
    ▼
GREE DRIVER decrypts response
    │  Verifies r=200 (success)
    │  Checks val[] matches what was sent
    │
    ▼
GATEWAY sends confirmation to cloud via WebSocket
    │  {"type":"response","device_id":"f4911e...","status":"ok",
    │   "data":{"power":"on","mode":"cool","temperature":22}}
    │
    ▼
DJANGO updates database, pushes to browser WebSocket
    │
    ▼
DASHBOARD updates: shows AC is now cooling at 22°C
```

### Status polling flow (every 10 seconds):

```
GATEWAY timer fires
    │
    ▼
GREE DRIVER sends status request (encrypted)
    │  {"t":"status","cols":["Pow","Mod","SetTem","TemSen",...]}
    │
    ▼
GREE AC responds with current state
    │  {"t":"dat","dat":[1,1,22,65,...]}
    │
    ▼
GREE DRIVER decrypts, converts TemSen (65→25°C)
    │
    ▼
GATEWAY sends to cloud
    │  {"type":"status","device_id":"f4911e...","data":{
    │    "power":"on","mode":"cool","temperature":22,
    │    "temperature_current":25,"fan_speed":"med"}}
    │
    ▼
DJANGO stores reading, updates dashboard in real-time
```

---

## 13. Error handling

### Common failure scenarios

| Scenario | Symptom | Recovery |
|----------|---------|----------|
| Unit powered off | No UDP response | Retry 3x, mark offline |
| Unit on different subnet | No broadcast response | Ensure gateway on same VLAN |
| Key changed (re-paired via app) | Decrypt fails (garbled response) | Re-bind to get new key |
| WiFi module crashed | Responses stop mid-session | Wait 30s, retry discovery |
| Multiple gateways binding | Last bind wins, others still work | Keys are shared, not exclusive |

### Retry strategy

```
DISCOVERY:  Send broadcast, wait 3 seconds, collect all responses
            If 0 responses, retry up to 3 times with 5 second gaps

BIND:       Send bind request, wait 2 seconds for response
            If no response, retry up to 3 times
            If still fails, re-discover (IP may have changed via DHCP)

COMMAND:    Send command, wait 2 seconds for response
            If no response, retry once
            If still fails, mark device as unresponsive
            Re-bind on next attempt (key may have changed)

STATUS:     Same as command
            If 3 consecutive polls fail, mark device offline
            Continue polling at reduced rate (60s instead of 10s)
            When response returns, mark online, resume normal rate
```

### Detecting stale keys

If you decrypt a response and the JSON parsing fails (garbled data),
the device key has probably changed. Recovery:

```
1. Re-bind using the DEFAULT key (not the old device key)
2. Store the new device key
3. Retry the failed command with the new key
```

---

## 14. Python example

Complete working example for testing from a laptop:

```python
"""
Gree AC control — standalone Python example.
No NodeForge required. Just pip install pycryptodome.

Usage:
  python gree_example.py discover
  python gree_example.py set --ip 10.0.0.5 --temp 22 --mode cool
  python gree_example.py status --ip 10.0.0.5
"""

import socket
import json
import base64
import sys
from Crypto.Cipher import AES

DEFAULT_KEY = "a3K8Bx%2r8Y7#xDh"
PORT = 7000

# ── Encryption helpers ──────────────────────────

def pad(data):
    pad_len = 16 - (len(data) % 16)
    return data + bytes([pad_len] * pad_len)

def unpad(data):
    return data[:-data[-1]]

def encrypt(key, obj):
    plaintext = json.dumps(obj).encode('utf-8')
    cipher = AES.new(key.encode('utf-8'), AES.MODE_ECB)
    return base64.b64encode(cipher.encrypt(pad(plaintext))).decode('utf-8')

def decrypt(key, b64):
    cipher = AES.new(key.encode('utf-8'), AES.MODE_ECB)
    raw = cipher.decrypt(base64.b64decode(b64))
    return json.loads(unpad(raw).decode('utf-8'))

# ── UDP helpers ─────────────────────────────────

def udp_broadcast(msg, timeout=3):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout)
    sock.sendto(json.dumps(msg).encode(), ('255.255.255.255', PORT))
    responses = []
    try:
        while True:
            data, addr = sock.recvfrom(1024)
            responses.append((json.loads(data), addr[0]))
    except socket.timeout:
        pass
    sock.close()
    return responses

def udp_send(ip, msg, timeout=2):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    sock.sendto(json.dumps(msg).encode(), (ip, PORT))
    try:
        data, _ = sock.recvfrom(1024)
        return json.loads(data)
    except socket.timeout:
        return None
    finally:
        sock.close()

# ── Protocol phases ─────────────────────────────

def discover():
    """Phase 1: Find all Gree units on the network."""
    print("Scanning for Gree devices...")
    responses = udp_broadcast({"t": "scan"})
    devices = []
    for resp, ip in responses:
        if "pack" in resp:
            dev = decrypt(DEFAULT_KEY, resp["pack"])
            if dev.get("t") == "dev":
                devices.append({
                    "ip": ip,
                    "id": dev["cid"],
                    "name": dev.get("name", "Unknown"),
                    "brand": dev.get("brand", "gree"),
                    "model": dev.get("model", ""),
                    "firmware": dev.get("ver", ""),
                })
                print(f"  Found: {dev.get('name', 'Unknown')} at {ip} (id: {dev['cid']})")
    if not devices:
        print("  No Gree devices found.")
    return devices

def bind(ip, device_id):
    """Phase 2: Exchange encryption keys with a device."""
    print(f"Binding to {device_id} at {ip}...")
    pack = encrypt(DEFAULT_KEY, {"mac": device_id, "t": "bind", "uid": 0})
    msg = {"cid": "app", "i": 1, "t": "pack", "uid": 0, "tcid": device_id, "pack": pack}
    resp = udp_send(ip, msg)
    if resp and "pack" in resp:
        result = decrypt(DEFAULT_KEY, resp["pack"])
        if result.get("t") == "bindok":
            key = result["key"]
            print(f"  Bound! Device key: {key}")
            return key
    print("  Bind failed.")
    return None

def send_command(ip, device_id, device_key, params):
    """Phase 3: Send a command to a bound device."""
    opt = list(params.keys())
    p = list(params.values())
    pack = encrypt(device_key, {"t": "cmd", "opt": opt, "p": p})
    msg = {"cid": "app", "i": 0, "t": "pack", "uid": 0, "tcid": device_id, "pack": pack}
    resp = udp_send(ip, msg)
    if resp and "pack" in resp:
        result = decrypt(device_key, resp["pack"])
        print(f"  Command response: r={result.get('r')}")
        return result
    print("  No response to command.")
    return None

def get_status(ip, device_id, device_key):
    """Phase 4: Read current device state."""
    cols = ["Pow","Mod","SetTem","WdSpd","Air","Blo","Health",
            "SwhSlp","Lig","SwUpDn","Quiet","Tur","StHt",
            "TemUn","TemSen","SwingLfRig","SvSt","TemRec"]
    pack = encrypt(device_key, {"t": "status", "mac": device_id, "cols": cols})
    msg = {"cid": "app", "i": 0, "t": "pack", "uid": 0, "tcid": device_id, "pack": pack}
    resp = udp_send(ip, msg)
    if resp and "pack" in resp:
        result = decrypt(device_key, resp["pack"])
        if result.get("t") == "dat":
            status = dict(zip(result["cols"], result["dat"]))
            # Decode temperature sensor
            if "TemSen" in status:
                status["TemSen_celsius"] = status["TemSen"] - 40
            return status
    return None

# ── Main ────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python gree_example.py discover")
        print("  python gree_example.py control --ip <ip>")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "discover":
        devices = discover()
        for d in devices:
            print(f"\n  Device: {d['name']}")
            print(f"  IP:     {d['ip']}")
            print(f"  ID:     {d['id']}")
            print(f"  Brand:  {d['brand']}")

    elif cmd == "control":
        ip = sys.argv[3] if "--ip" in sys.argv else input("Device IP: ")
        # Discover to get device ID
        responses = udp_broadcast({"t": "scan"})
        device_id = None
        for resp, resp_ip in responses:
            if resp_ip == ip and "pack" in resp:
                dev = decrypt(DEFAULT_KEY, resp["pack"])
                device_id = dev.get("cid")
                break
        if not device_id:
            print(f"No Gree device at {ip}")
            sys.exit(1)

        # Bind
        key = bind(ip, device_id)
        if not key:
            sys.exit(1)

        # Read status
        print("\nCurrent status:")
        status = get_status(ip, device_id, key)
        if status:
            modes = {0:"auto", 1:"cool", 2:"dry", 3:"fan", 4:"heat"}
            fans = {0:"auto", 1:"low", 2:"med-low", 3:"med", 4:"med-hi", 5:"high"}
            print(f"  Power:     {'ON' if status['Pow'] else 'OFF'}")
            print(f"  Mode:      {modes.get(status['Mod'], '?')}")
            print(f"  Set temp:  {status['SetTem']}°C")
            print(f"  Room temp: {status.get('TemSen_celsius', '?')}°C")
            print(f"  Fan:       {fans.get(status['WdSpd'], '?')}")
            print(f"  Light:     {'ON' if status['Lig'] else 'OFF'}")

        # Send a command
        print("\nSetting: Cool mode, 22°C, medium fan")
        send_command(ip, device_id, key, {
            "Pow": 1,
            "Mod": 1,
            "SetTem": 22,
            "WdSpd": 3,
        })
```

---

## 15. C firmware example

Key snippets from the NodeForge Gree driver (see `drivers/gree/gree_driver.c`
for the full implementation):

### Discovery
```c
/* Broadcast scan on port 7000 */
const char *scan_msg = "{\"t\":\"scan\"}";
struct sockaddr_in dest = {
    .sin_family = AF_INET,
    .sin_port = htons(7000),
    .sin_addr.s_addr = htonl(INADDR_BROADCAST),
};
sendto(sock, scan_msg, strlen(scan_msg), 0,
       (struct sockaddr *)&dest, sizeof(dest));
/* Collect responses for 3 seconds */
```

### AES encryption
```c
/* AES-128-ECB encrypt with PKCS7 padding */
mbedtls_aes_context aes;
mbedtls_aes_init(&aes);
mbedtls_aes_setkey_enc(&aes, (uint8_t *)key, 128);
for (int i = 0; i < padded_len; i += 16) {
    mbedtls_aes_crypt_ecb(&aes, MBEDTLS_AES_ENCRYPT,
                           &padded[i], &encrypted[i]);
}
/* Then base64-encode the result */
```

### Sending a command
```c
/* Build opt[] and p[] arrays */
cJSON *cmd = cJSON_CreateObject();
cJSON_AddStringToObject(cmd, "t", "cmd");
cJSON *opt = cJSON_CreateArray();
cJSON *p = cJSON_CreateArray();
cJSON_AddItemToArray(opt, cJSON_CreateString("Pow"));
cJSON_AddItemToArray(p, cJSON_CreateNumber(1));
cJSON_AddItemToArray(opt, cJSON_CreateString("SetTem"));
cJSON_AddItemToArray(p, cJSON_CreateNumber(22));
cJSON_AddItemToObject(cmd, "opt", opt);
cJSON_AddItemToObject(cmd, "p", p);
/* Encrypt with device key, wrap in outer message, send via UDP */
```

---

## Contributing

To add support for a new Gree model variant:

1. Test discovery — does it respond to `{"t":"scan"}`?
2. Test binding — does it return a key?
3. Test each command key — some units don't support all features
4. Document any differences in this file
5. Submit a PR with your findings

### Known model variations

- Some newer units use AES-GCM instead of AES-ECB (check `encryptionType`)
- Some units have additional parameters (`HeatCoolType`, `tempRec`)
- Cooper & Hunter units support `SwingLfRig` but some Gree units don't
- Firmware versions before V1.15 may not support `TemSen`

---

## References

- [tomikaa87/gree-remote](https://github.com/tomikaa87/gree-remote) — Original reverse engineering
- [bekmansurov/gree-hvac-protocol](https://github.com/bekmansurov/gree-hvac-protocol) — UART protocol details
- [RobHofmann/HomeAssistant-GreeClimateComponent](https://github.com/RobHofmann/HomeAssistant-GreeClimateComponent) — Home Assistant integration
- [arthurkrupa/gree-hvac-mqtt-bridge](https://github.com/arthurkrupa/gree-hvac-mqtt-bridge) — MQTT bridge
