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
- Send an ASTM or HL7 session to a device in initiator mode.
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

Use `Send Session` for ASTM or HL7 payloads in this mode.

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
6. Select payload type as `ASTM`.
7. Paste ASTM record lines in the command box, or leave it empty to use the built-in sample.
8. Click `Send Session`.

The simulator sends:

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

Do not paste:

- `.Transmit`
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

## 8. HL7 MLLP Send Session

Use this when the simulator must send an HL7 v2 message as an initiator.

1. Open `DeviceConnect_Simulator.exe`.
2. Set `Mode` to `Initiator (client)`.
3. Set `Protocol mode` to `TCP`.
4. Enter the receiver IP and port.
5. Click `Connect`.
6. Select payload type as `HL7 (MLLP)`.
7. Paste one HL7 segment per line, or paste tokenized text using `<VT>`, `<CR>`, and optional `<FS>`.
8. Click `Send Session`.

The simulator sends:

```text
VT + HL7 message + FS + CR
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

HL7 MLLP messages do not use ASTM checksums. The simulator sends the HL7 message with MLLP framing and waits for an HL7 ACK message.

## 10. Logs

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

## 11. Testing Acceptor Mode With Dummy Device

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

## 12. Common Errors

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

### HL7 Send Session Times Out Waiting For ACK

Cause:

The receiver did not return an HL7 ACK message.

Expected ACK format:

```text
VT
MSH|...
MSA|AA|...
FS
CR
```

Fix:

Confirm the receiving system is configured for HL7 MLLP ACKs and that the network port is correct.

### Device Cannot Connect

Check:

- Simulator is in Acceptor mode.
- Protocol mode is TCP.
- IP is `0.0.0.0` or the PC local IP.
- Port matches the sender configuration.
- Windows Firewall allows inbound connection.
- Another process is not already using the same port.

## 13. Build Commands

From the `astm_simulator` folder:

```bash
pyinstaller ASTM_LIS_Simulator.spec --noconfirm
pyinstaller DeviceConnect_Dummy_Device.spec --noconfirm
```

Output files:

```text
dist/DeviceConnect_Simulator.exe
dist/DeviceConnect_Dummy_Device.exe
```
