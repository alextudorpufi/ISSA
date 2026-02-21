import requests
import time
import sys

SERVER = 'http://127.0.0.1:5000'


def register(vin, location):
    r = requests.post(f"{SERVER}/register_car", json={'vin': vin, 'location': location})
    r.raise_for_status()
    print(f"Registered car {vin} at {location}")


def poll_commands(vin):
    r = requests.get(f"{SERVER}/car/commands/{vin}")
    if r.status_code == 200:
        return r.json().get('commands', [])
    return []


def update_state(vin, state, is_rented=None):
    payload = {'vin': vin, 'state': state, 'source': 'car_agent'}
    if is_rented is not None:
        payload['is_rented'] = is_rented
    requests.post(f"{SERVER}/car/state", json=payload)


def main():
    if len(sys.argv) < 3:
        print('Usage: python3 car_agent.py VIN "Location"')
        return
    vin = sys.argv[1]
    location = sys.argv[2]

    register(vin, location)
    state = {'doors_closed': True, 'lights_off': True}
    is_rented = False
    update_state(vin, state, is_rented)

    print(f"Car agent running for {vin}. Polling for commands...")
    try:
        while True:
            cmds = poll_commands(vin)
            for cmd in cmds:
                if cmd == 'unlock':
                    print(f"[CAR {vin}] Telematics: Unlocking doors...")
                    state['doors_closed'] = False
                    is_rented = True
                    update_state(vin, state, is_rented)
                elif cmd == 'lock':
                    print(f"[CAR {vin}] Telematics: Locking doors...")
                    state['doors_closed'] = True
                    is_rented = False
                    update_state(vin, state, is_rented)
                else:
                    print(f"[CAR {vin}] Unknown command: {cmd}")
            time.sleep(1)
    except KeyboardInterrupt:
        print('Car agent stopped')


if __name__ == '__main__':
    main()
