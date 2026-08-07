# DeviceConnect Simulator

A desktop simulator for ASTM E1394 (LIS) protocol communication with medical lab devices.

Full documentation: [DeviceConnect Simulator User Guide](docs/DeviceConnect_Simulator_User_Guide.md)

---

## Features

- Protocol modes: TCP, UDP, Serial, and REST
- ASTM read/write flow: ENQ -> ACK, records -> ACK, EOT
- Checksum (CS) calculated per frame per ASTM spec
- Single-screen Config and Test workflow
- Live frame-by-frame table - rows appear as session runs
- Manual ACK response for ENQ and ASTM frames
- Optional Auto ACK toggle
- Manual command send and Send ACK controls
- Initiator Send Session flow: ENQ -> wait ACK -> ASTM frames -> wait ACK -> EOT

---

## Setup

### 1. Install Python 3.10+
Download from https://www.python.org/downloads/

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run
```bash
python main.py
```

---

## Project structure

```
deviceconnect_simulator/
├── main.py                  ← Entry point
├── requirements.txt
├── core/
│   ├── astm.py              ← ASTM protocol: frames, checksum, session builder
│   └── tcp_client.py        ← Transport worker (runs in background thread)
└── ui/
    ├── config_tab.py        ← IP, port, mode, connect/disconnect, session log
    ├── test_tab.py          ← Command box, Send ACK, frame table, test log, download
    └── main_window.py       ← Main window, stylesheet, signal wiring
```

---

## Usage

### Single screen
1. Enter the **IP address** and **Port** of the medical device
2. Select **Mode**:
   - **Initiator (client)** - your PC connects to the device
   - **Acceptor (server)** - your PC listens; device connects to you
3. Select **Protocol mode**:
   - **TCP** - stream socket communication
   - **UDP** - datagram communication; acceptor learns the device address from the first packet
   - **Serial** - use **IP address** as the COM port, for example `COM3`; use **Port** as baud rate
   - **REST** - acceptor listens for HTTP POST bodies and returns ACK in the HTTP response
4. Click **Connect**
5. Wait for the medical device to send data
6. Incoming ASTM data is read automatically:
   - ENQ -> wait for you to click **Send ACK**
   - STX record ETX+CS -> wait for you to click **Send ACK**
   - EOT -> session end
7. The simulator does not write ACK after EOT
8. In **Initiator (client)** mode, use **Send Session** to transmit records first
9. Check **Auto ACK** only if you want the app to respond automatically
10. Watch reads and writes appear live in the table and test log
11. Click **Download logs** to save a .txt session log
12. Click **Clear logs** to reset the table/logs for a new session

### Manual Send input
- Use **Send** for one raw command or payload
- Raw text and mixed ASCII/binary notation are sent as entered
- Control tokens like `<CR>`, `<LF>`, `\r`, `\n`, `\04`, `\00`, and `\7f` are converted to real bytes
- Existing device payload lines such as `*2A\04\r` remain supported; no conversion to another format is required
- A single `.Transmit "..." & CR & LF` expression is accepted and converted to the same raw bytes
- Full script flows with `.WaitForString` are not supported in the manual command box

### Send Session input
- Leave the command box empty to send the built-in sample session
- Or enter one ASTM record per line, without STX/ETX/checksum
- Legacy ASTM script lines like `.Transmit STX & "record" & CR & ETX & "CS" & CR & LF` are accepted
- Legacy script blocks starting with `.Transmit ENQ` and ending with `.Transmit EOT` are accepted
- Record lines with trailing `& CR & ETX & "CS" & CR & LF` are also cleaned automatically
- Clicking **Send** with a structured ASTM block auto-runs the same ASTM session flow
- The app wraps each record as `STX + record + CR + ETX + CS + CR + LF`

<<<<<<< Updated upstream
=======
### HL7 Send Session input
- Paste one HL7 segment per line, or paste tokenized text using `<VT>`, `<CR>`, and optional `<FS>`
- Payloads starting with `MSH|` are auto-detected as HL7
- The app wraps the message as `VT + HL7 message + CR + FS + CR`
- The app waits for an HL7 ACK message with `MSA|AA` or `MSA|CA`

>>>>>>> Stashed changes
### Dummy device sender
Run the dummy sender:

```bash
python dummy_device_sender.py
```

To test Acceptor mode:

1. Start DeviceConnect Simulator
2. Set **Mode** to **Acceptor (server)**
3. Set **Protocol mode** to **TCP**
4. Set **IP address** to `0.0.0.0` and **Port** to `9021`
5. Click **Connect**
6. Start DeviceConnect Dummy Device
7. Set **Simulator IP** to `127.0.0.1` if testing on the same PC
8. Click **Send Payload**
9. In DeviceConnect Simulator, click **Send ACK** after each received ENQ/frame, or check **Auto ACK** before testing
10. The dummy sender waits up to 120 seconds for each ACK

---

## Notes

- Incoming ENQ and ASTM frames require manual ACK unless **Auto ACK** is checked
- Logs directory is created automatically for saved logs
- To package as .exe: `pip install pyinstaller` then `pyinstaller --onefile --windowed main.py`
