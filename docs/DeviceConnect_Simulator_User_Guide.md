# DeviceConnect Simulator User Guide

DeviceConnect Simulator is a desktop tool for testing medical device integration flows. It can receive ASTM messages from a device or test tool, manually send ACK responses, transmit ASTM sessions as an initiator, and test over TCP, UDP, Serial, or REST.

This guide focuses on the current executable apps:

- `DeviceConnect_Simulator.exe`
- `DeviceConnect_Dummy_Device.exe`

## 1. Applications

### DeviceConnect Simulator

Main integration simulator.

Use it when you want to:

- Listen like an LIS/interface engine.
- Connect to a medical device.
- Read ENQ, ASTM frames, and EOT.
- Manually send ACK after checking received data.
- Send an ASTM session to a device in initiator mode.
- Download session logs.
- Clear logs for a new session.

### DeviceConnect Dummy Device

Simple test sender for validating Simulator Acceptor mode.

Use it when you want to test the simulator without a real medical device. It sends:

```text
ENQ -> wait ACK
STX frame -> wait ACK
STX frame -> wait ACK
EOT
```

The dummy app waits up to 120 seconds for each ACK, so you have time to click `Send ACK` manually in DeviceConnect Simulator.

## 2. Main Concepts

### Initiator

Initiator means this app starts the connection and can send data first.

Typical flow:

```text
Simulator -> connects to device
Simulator -> ENQ
Device -> ACK
Simulator -> STX...checksum
Device -> ACK
Simulator -> EOT
```

Use `Send Session` for this mode.

### Acceptor

Acceptor means this app listens and waits for another system/device to connect.

Typical flow:

```text
Device -> connects to simulator
Device -> ENQ
Simulator -> ACK when you click Send ACK
Device -> STX...checksum
Simulator -> ACK when you click Send ACK
Device -> EOT
Simulator -> no ACK after EOT
```

Use this mode when a medical device or sender tool pushes data to your PC.

## 3. Protocol Modes

### TCP

Most common mode for ASTM device integration.

- Initiator: simulator connects to device IP/port.
- Acceptor: simulator listens on local IP/port.

For Acceptor, use `0.0.0.0` if you want to listen on all network adapters.

### UDP

Datagram-based communication.

- Initiator sends to a configured remote IP/port.
- Acceptor learns the peer address from the first received packet.

### Serial

Serial mode uses the same input controls differently:

- `IP address` field becomes serial port, for example `COM3`.
- `Port` field becomes baud rate, for example `9600`.

### REST

REST mode accepts HTTP POST bodies in Acceptor mode.

The REST endpoint returns response bytes in the HTTP response body. For example, if Auto ACK is enabled or a response is queued during a REST request, ACK bytes can be returned as the HTTP response.

## 4. Acceptor Workflow With Manual ACK

Use this when a device or dummy sender will send data to the simulator.

1. Open `DeviceConnect_Simulator.exe`.
2. Set `Mode` to `Acceptor (server)`.
3. Set `Protocol mode` to `TCP`.
4. Set `IP address` to `0.0.0.0`.
5. Set `Port` to the listening port, for example `9021`.
6. Click `Connect`.
7. Wait for the device or dummy sender to connect.
8. When the simulator reads `ENQ`, click `Send ACK`.
9. When the simulator reads each `STX...` frame, click `Send ACK`.
10. When the simulator reads `EOT`, do not send ACK.
11. Click `Download logs` if you want to save the session.
12. Click `Clear logs` to reset the table/logs for the next session.

Default behavior is manual ACK. `Auto ACK` is unchecked by default.

## 5. Optional Auto ACK

Check `Auto ACK` only when you want the simulator to reply automatically.

When `Auto ACK` is checked:

```text
Read: ENQ
Write: ACK
Read: STX...
Write: ACK
Read: EOT
```

When `Auto ACK` is unchecked:

```text
Read: ENQ
ACK pending for ENQ. Click Send ACK to respond.
```

Manual ACK is better for step-by-step handshake testing.

## 6. Initiator Send Session Workflow

Use this when the simulator must connect to a device and send data first.

1. Open `DeviceConnect_Simulator.exe`.
2. Set `Mode` to `Initiator (client)`.
3. Set `Protocol mode` to `TCP`.
4. Enter the device IP and port.
5. Click `Connect`.
6. Paste ASTM record lines in the command box, or leave it empty to use the built-in sample.
7. Click `Send Session`.

For one raw command, use `Send` instead of `Send Session`. The manual `Send` button accepts:

- Raw text, sent exactly as entered
- Tokens such as `<CR>`, `<LF>`, `\r`, `\n`, `\04`, `\00`, `\0b`, and `\7f`
- Mixed ASCII/binary device payload lines such as `*2A\04\r`
- A single `.Transmit "..." & CR & LF` expression

Example raw command:

```text
.Transmit "SLE6000,V2.0,0,70,20,-,76BE" & CR & LF
```

This sends the text between quotes followed by real `CR LF` bytes.

Existing raw payload style is still supported. For example:

```text
*2A\04\r
\00\00\00\01\00\02\7f|\r
```

These are sent as real bytes. You do not need to convert stored payloads to `BIN16:` or `BINHEX:`.

### Generic Binary Frames

This is an optional helper when you want the simulator to pack values and calculate delimiter/checksum bytes for you. It does not replace raw `\04` style payloads.

Supported command forms:

```text
BIN16: 0..2
BINHEX: 00 00 00 01 00 02
```

`BIN16:` packs each value as two bytes. Ranges are supported with `..`.

`BINHEX:` uses the supplied bytes as the payload.

By default, the simulator appends:

```text
7F + raw XOR checksum byte
```

Options are supported:

```text
BIN16: 1 2 3 | ORDER=LE | END=0D 0A | CHECKSUM=SUM8
BINHEX: 01 02 03 | END=NONE | CHECKSUM=NONE
```

Available options:

- `ORDER=BE` or `ORDER=LE` for `BIN16`
- `END=<hex bytes>` or `END=NONE`
- `CHECKSUM=XOR`, `CHECKSUM=SUM8`, or `CHECKSUM=NONE`
- `CHECKSUM_OVER=FRAME` or `CHECKSUM_OVER=PAYLOAD`

Only append `EOT`, `CR`, or ASCII checksum text when the target protocol explicitly expects those bytes.

Example for a driver that requests 3, 9, and 20 two-byte values:

```text
3-value response:  BIN16: 0..2
9-value response:  BIN16: 8..16
20-value response: BIN16: 16..35
```

### Request-Aware Binary Responses

Use this when the device or driver first sends a request listing item/channel IDs, and the response must contain the same number of values.

The simulator remembers received ASCII requests by leading prefix. For a request shaped like:

```text
PREFIX + item IDs + two-character checksum + EOT
```

you can send a dynamic response with:

```text
BIN16: @PREFIX START=n
```

Defaults:

- `WIDTH=3` means each requested item ID is 3 characters
- `REQUEST_CS=2` means strip the last 2 request characters before counting items
- output values are 16-bit big-endian
- output trailer is `7F + raw XOR checksum`

Example:

```text
Received request:
SDADB10010110210310410510610710869

Response command:
BIN16: @SDADB START=8
```

This sends 9 two-byte values, from `00 08` through `00 10`, followed by `7F` and the raw XOR checksum byte.

Useful command forms:

```text
BIN16: @SDADS START=1
BIN16COUNT: SDADB START=8
REQ16: SDADL START=16
COUNT16: SDADA FILL=0
```

Options:

- `WIDTH=3` changes the request item width
- `REQUEST_CS=0` keeps the full request body when there is no trailing checksum text
- `COUNT=20` uses an explicit count without reading a previous request
- `START=`, `STEP=`, and `FILL=` control generated values
- `ORDER=`, `END=`, `CHECKSUM=`, and `CHECKSUM_OVER=` work the same as normal `BIN16`

For ASTM `Send Session`, the simulator sends:

```text
ENQ
wait ACK
STX + record + CR + ETX + checksum + CR + LF
wait ACK
...
EOT
```

## 7. Send Session Payload Format

Paste only ASTM record lines.

This section applies to `Send Session`. For a one-shot `.Transmit "..." & CR & LF` command, use the `Send` button.

The simulator also accepts legacy ASTM paste formats:

```text
.Transmit ENQ
.Transmit STX & "1H|^&|||Laura XL|||||||P|E 1394-97|20150106142536" & CR & ETX & "F9" & CR & LF
.Transmit EOT
```

or:

```text
1H|^&|||Laura XL|||||||P|E 1394-97|20150106142536" & CR & ETX & "F9" & CR & LF
```

In both legacy cases, only the ASTM record is used. The old checksum text is ignored and the simulator calculates a fresh checksum for the transmitted frame.

If you click `Send` with one of these structured ASTM blocks, the simulator automatically runs the ASTM session flow. A single plain command still uses raw `Send`.

For preferred clean record entry, do not paste:

- `.WaitForString`
- `STX`
- `ETX`
- `CR`
- `LF`
- checksum
- `EOT`

Example:

```text
1H|\^&|||07046002^Luminex^3.1|||||||P|LIS2-A2|20190627194930
2P|1|practicePatient12345|laboratoryPatient12345
3O|1|spec123|1020041972|^^^RSP_IVD ^^|||||||||||||||||||||F
4R|1|^^^RSP_IVD^Adenovirus^result|Detected|||||F||user9|||Bay:4
5R|2|^^^RSP_IVD^Adenovirus^score|0.0|||||F||user9|||Bay:4
6R|3|^^^RSP_IVD^Adenovirus^significance|exceptional|||||F||user9|||Bay:4
7P|2|practicePatient123456|laboratoryPatient12345
0O|1|spec123|1020041973|^^^RSP_IVD ^^|||||||||||||||||||||F
1R|1|^^^RSP_IVD ^Bordetella holmesii^result|Not Detected|||||F||user8|||Bay:1
2R|2|^^^RSP_IVD ^Bordetella holmesii^score|0.0|||||F||user8|||Bay:1
3R|3|^^^RSP_IVD ^Bordetella  holmesii^significance|nominal|||||F||user8|||Bay:1
4L|1|N
```

The simulator automatically wraps each line as:

```text
STX + record + CR + ETX + checksum + CR + LF
```

<<<<<<< Updated upstream
## 8. Checksum Behavior
=======
## 8. HL7 MLLP Send Session

Use this when the simulator must send an HL7 v2 message as an initiator.

1. Open `DeviceConnect_Simulator.exe`.
2. Set `Mode` to `Initiator (client)`.
3. Set `Protocol mode` to `TCP`.
4. Enter the receiver IP and port.
5. Click `Connect`.
6. Paste one HL7 segment per line, or paste tokenized text using `<VT>`, `<CR>`, and optional `<FS>`.
7. Click `Send` or `Send Session`.

HL7 payloads starting with `MSH|` are auto-detected in the Test section. You can use either `Send` or `Send Session` for an HL7 MLLP message.

The simulator sends:

```text
VT + HL7 message + CR + FS + CR
```

Where:

- `VT` is `0x0B`
- HL7 segments are separated by carriage return `CR`
- `FS` is `0x1C`
- final `CR` is `0x0D`

The simulator then waits for an HL7 ACK message. Positive ACK codes are:

- `MSA|AA`
- `MSA|CA`

Example HL7 payload:

```text
MSH|^~\&|GE.CARESCAPE|MMS|||20260619103100||ORU^R01|20260619103100-459|P|2.3||||||UNICODE UTF-8
PID|||999999999^^^A^MR||U
PV1||E|STA_ENDOR12
OBR|1||||||20260619103100
OBX|1|ST|HR||54|/min|||||R
OBX|2|ST|CO2-EX||0|mm(hg)|||||R
OBX|3|ST|CO2-IN||0|mm(hg)|||||R
OBX|4|ST|CO2-RR||0|breaths/min|||||R
OBX|5|ST|O2-EX||20.8|%|||||R
OBX|6|ST|O2-IN||20.8|%|||||R
OBX|7|ST|SPO2-R||54|/min|||||R
OBX|8|ST|SPO2-%||100|%|||||R
```

Tokenized HL7 input is also accepted:

```text
<VT>MSH|^~\&|GE.CARESCAPE|MMS|||20260618093200||ORU^R01|20260618093200-500|P|2.3||||||UNICODE UTF-8<CR>PID|||999999999^^^A^MR||U<CR>PV1||E|STA_ENDOR13<CR>OBR|1||||||20260618093200<CR>OBX|1|ST|HR||61|/min|||||R<CR>
```

When tokenized text is used, the simulator converts `<CR>` to HL7 segment separators and treats `<VT>` or `<FS>` as readable framing notation. The transmitted bytes still use real MLLP framing.

Leave the command box empty to send the built-in HL7 sample.

## 9. Checksum Behavior
>>>>>>> Stashed changes

### When sending

The simulator calculates checksum automatically for every frame sent by `Send Session`.

Checksum is calculated over:

```text
record + CR + ETX
```

It does not include:

- STX
- checksum itself
- final CR LF

Formula:

```text
checksum = sum(bytes from record through ETX) % 256
```

The value is converted to two-character uppercase hexadecimal.

Example:

```text
Record:
1H|\^&|||07046002^Luminex^3.1|||||||P|LIS2-A2|20190627194930

Calculated checksum:
57
```

### When receiving

The simulator displays the checksum sent by the device in the frame table. The current app reads and shows the checksum. It does not reject a bad checksum automatically.

## 9. Logs

### Session Log

The Session Log is connection-level information.

Examples:

```text
TCP connect -> 0.0.0.0:9021 [ACCEPTOR]
Listening...
Connected
Disconnected
Error: [WinError 10049]
```

Use it to diagnose connection status.

### Test Log

The Test Log is message/workflow information.

Examples:

```text
Read: ENQ
ACK pending for ENQ. Click Send ACK to respond.
Write: ACK
Read: STX...
Read: EOT
```

Use it to inspect ASTM handshake flow.

### Download Logs

`Download logs` saves:

- protocol
- endpoint
- mode
- timestamp
- frame table
- test log/session events

### Clear Logs

`Clear logs` clears the frame table and test log for a new session. Use it after downloading logs if you want a clean screen.

## 10. Testing Acceptor Mode With Dummy Device

### Simulator

1. Open `DeviceConnect_Simulator.exe`.
2. Set `Mode` to `Acceptor (server)`.
3. Set `Protocol mode` to `TCP`.
4. Set `IP address` to `0.0.0.0`.
5. Set `Port` to `9021`.
6. Click `Connect`.

### Dummy Device

1. Open `DeviceConnect_Dummy_Device.exe`.
2. Set `Simulator IP` to `127.0.0.1` if both apps are on the same PC.
3. Set `Port` to `9021`.
4. Click `Send Payload`.

### Manual ACK Test

In DeviceConnect Simulator:

1. Wait for `Read: ENQ`.
2. Click `Send ACK`.
3. Wait for `Read: STX...`.
4. Click `Send ACK`.
5. Repeat until `Read: EOT`.
6. Do not send ACK after EOT.

## 11. Common Errors

### WinError 10049

Message:

```text
[WinError 10049] The requested address is not valid in its context
```

Cause:

The IP address entered in Acceptor mode is not assigned to your PC.

Fix:

Use:

```text
0.0.0.0
```

or use your actual local adapter IP from `ipconfig`.

### Dummy Device Times Out Waiting For ACK

Cause:

The simulator received a message but ACK was not sent.

Fix:

Click `Send ACK` in DeviceConnect Simulator, or enable `Auto ACK` before starting the test.

### Device Cannot Connect

Check:

- Simulator is in Acceptor mode.
- Protocol mode is TCP.
- IP is `0.0.0.0` or the PC local IP.
- Port matches the sender configuration.
- Windows Firewall allows inbound connection.
- Another process is not already using the same port.

## 12. Build Commands

From the `deviceconnect_simulator` folder:

```bash
pyinstaller ASTM_LIS_Simulator.spec --noconfirm
pyinstaller DeviceConnect_Dummy_Device.spec --noconfirm
```

Output files:

```text
dist/DeviceConnect_Simulator.exe
dist/DeviceConnect_Dummy_Device.exe
```

