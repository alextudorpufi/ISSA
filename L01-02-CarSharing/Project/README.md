# CarSharing Networked Project

Backend-server, client app agent, and car telematics agent for a message-driven car-sharing flow.

## Project Files

- `server_network.py`: Flask backend (message protocol + car state/rental rules).
- `client_agent.py`: CLI phone app agent (`login`, `query`, `start`, `end`, `close`).
- `car_agent.py`: Telematics agent (registers car and applies queued lock/unlock commands).
- `automated_test.py`: HTTP integration tests for protocol/constraints.
- `requirements.txt`: Python dependencies.

## Message Protocol

Every `/handle_request` message includes:

- `client_id`
- `msg_id`
- `payload` (JSON object)

`msg_id` mapping:

- `0`: register/login
- `1`: query cars available
- `2`: start rental
- `3`: end rental
- `4`: success response
- `5`: error response

Response schema is consistent:

- Success (`msg_id=4`): `payload = { "ok": true, "data": {...} }` or `payload = { "ok": true, "info": "..." }`
- Error (`msg_id=5`): `payload = { "ok": false, "error": { "code": "...", "message": "...", "recommended_action": "..."? } }`

## Setup

### Windows (PowerShell)

```powershell
cd c:\ISSA\ISSA\L01-02-CarSharing\Project
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### macOS (zsh/bash)

```bash
cd /path/to/ISSA/L01-02-CarSharing/Project
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Run End-to-End (3 processes)

Open 3 terminals in `L01-02-CarSharing/Project`.

1. Start backend:

```bash
python3 server_network.py
```

Expected startup line:
`Starting network backend on http://127.0.0.1:5000`

2. Start car telematics:

```bash
python3 car_agent.py VIN12345 "Campus Parking"
```

Expected line:
`Car agent running for VIN12345. Polling for commands...`

3. Start client phone app:

```bash
python3 client_agent.py Client_001
```

## Demo Script (required chain)

In client REPL:

1. `login Alice A123456 2000-01-01`
2. `query`
3. `start VIN12345`
4. `end VIN12345`  
Expected: `msg_id=5`, `error.code=CAR_STATE_INVALID`, and `error.recommended_action`
5. `close VIN12345`  
This simulates user fixing state (`doors_closed=true`, `lights_off=true`).
6. `end VIN12345`  
Expected: `msg_id=4` success.

## Automated Tests

Keep server running, then execute:

```bash
python3 automated_test.py
```

Coverage includes:

- register/login validation (adult, underage, invalid birthdate, invalid license)
- start rental denied if no prior query
- end rental denied for non-renter
- end rental returns `msg_id=5` with `recommended_action` when state is unsafe
- successful flow returns `msg_id=4`

`login` accepts:

- `login <Name> <License> <Birthdate YYYY-MM-DD>`
- Backward-compatible: `login <Name> <License>` then prompted for birthdate.

## Troubleshooting

- If `requests` is missing: `python -m pip install requests`
- If `flask` is missing: `python -m pip install flask`
- If port `5000` is busy, stop old server processes and rerun.
