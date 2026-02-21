import requests
import sys

SERVER = 'http://127.0.0.1:5000'


def send_message(client_id, msg_id, payload=None):
    payload = payload or {}
    msg = {'client_id': client_id, 'msg_id': msg_id, 'payload': payload}
    r = requests.post(f"{SERVER}/handle_request", json=msg)
    r.raise_for_status()
    return r.json()


def repl(client_id):
    print(f"Client agent running as {client_id}. Commands: login <Name> <License> <Birthdate>, query, start <VIN>, close <VIN>, end <VIN>, exit")
    while True:
        try:
            s = input('> ').strip()
        except EOFError:
            break
        if not s:
            continue
        parts = s.split()
        cmd = parts[0].lower()
        if cmd == 'login':
            if len(parts) < 3:
                print('Usage: login <Name> <License> <Birthdate YYYY-MM-DD>')
                continue
            name = parts[1]
            license_num = parts[2]
            if len(parts) >= 4:
                birthdate = parts[3]
            else:
                birthdate = input('Birthdate (YYYY-MM-DD): ').strip()
            resp = send_message(client_id, 0, {'personal_details': {'name': name, 'license': license_num, 'birthdate': birthdate}})
            print(resp)
        elif cmd == 'query':
            resp = send_message(client_id, 1)
            print(resp)
        elif cmd == 'start':
            if len(parts) < 2:
                print('Usage: start <VIN>')
                continue
            vin = parts[1]
            resp = send_message(client_id, 2, {'vin': vin})
            print(resp)
        elif cmd == 'close':
            # User action: set doors closed and lights off for a VIN
            if len(parts) < 2:
                print('Usage: close <VIN>')
                continue
            vin = parts[1]
            try:
                r = requests.post(f"{SERVER}/car/state", json={'vin': vin, 'state': {'doors_closed': True, 'lights_off': True}, 'client_id': client_id})
                print(r.json())
            except Exception as e:
                print('Error updating car state:', e)
        elif cmd == 'end':
            if len(parts) < 2:
                print('Usage: end <VIN>')
                continue
            vin = parts[1]
            resp = send_message(client_id, 3, {'vin': vin})
            print(resp)
        elif cmd == 'exit':
            break
        else:
            print('Unknown command')


def main():
    if len(sys.argv) < 2:
        print('Usage: python3 client_agent.py CLIENT_ID')
        return
    client_id = sys.argv[1]
    repl(client_id)


if __name__ == '__main__':
    main()
