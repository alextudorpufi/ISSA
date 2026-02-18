# CarSharing Demo (Networked)

Small demo showing a backend, car agents and client agents for a car-sharing flow.

Files added in this demo:

- `server_network.py` — Flask-based network backend (pre-seeds multiple cars/clients).
- `car_agent.py` — car telematics agent; registers with server and polls commands.
- `client_agent.py` — interactive client REPL to send messages to the server.
- `requirements.txt` — Flask + requests.
- `presentation_commands.txt` — ready-to-run commands for demos.
- `automated_test.py` — automated checks for session and concurrency errors.

Quick setup

1. Open a terminal in the project folder:

```bash
cd /Users/alextudor/Desktop/work/ISSA/L01-02-CarSharing/Project
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Running the demo (recommended, separate terminals)

- Terminal 1: Start the network backend (it seeds several cars)

```bash
python3 server_network.py
```

- Terminal 2: Start a car agent (example VIN12345)

```bash
python3 car_agent.py VIN12345 "Strada Palat, Iasi"
```

- Terminal 3/4: Start client agents (interactive)

```bash
python3 client_agent.py Client_001
python3 client_agent.py Client_002
# REPL commands: login <Name> <License>, query, start <VIN>, end <VIN>
```

Automated tests

1. Ensure the server is running.
2. Run:

```bash
python3 automated_test.py
```

This script checks two behaviors:

- same license cannot be logged in from two different client IDs (error: "User already in use.")
- same car cannot be rented concurrently (error: "Car already in use.")

Presentation commands
See `presentation_commands.txt` for a step-by-step sequence and extra test case instructions.

Notes / Behavior changes

- The server tracks sessions by license number to prevent duplicate physical-user logins.
- The server returns clearer errors for attempted double-rentals and session conflicts.
- You can run multiple `car_agent.py` instances to simulate multiple active cars.

Troubleshooting

- If `pip install` fails on macOS due to an externally-managed Python, create and use a virtualenv as shown above.
- Server runs at `http://127.0.0.1:5000` by default.

If you want, I can add a `make test` or `tmux` script to run the server + agents + tests with one command.
