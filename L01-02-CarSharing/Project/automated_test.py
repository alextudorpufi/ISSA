import requests
import time
import sys

SERVER = 'http://127.0.0.1:5000'


def send(msg):
    try:
        r = requests.post(f"{SERVER}/handle_request", json=msg, timeout=3)
        return r.json()
    except Exception as e:
        print('ERROR: could not reach server:', e)
        sys.exit(2)


def expect(resp, expected_msg_id=None, expected_err=None):
    ok = True
    if expected_msg_id is not None and resp.get('msg_id') != expected_msg_id:
        ok = False
    if expected_err is not None and resp.get('payload', {}).get('error') != expected_err:
        ok = False
    return ok


def test_user_session_conflict():
    print('Running: test_user_session_conflict')
    # First login should succeed
    r1 = send({'client_id': 'T1', 'msg_id': 0, 'payload': {'personal_details': {'name': 'D', 'license': 'DUPLICATE'}}})
    print(' T1 login ->', r1)
    # Second login with same license should be rejected
    r2 = send({'client_id': 'T2', 'msg_id': 0, 'payload': {'personal_details': {'name': 'D', 'license': 'DUPLICATE'}}})
    print(' T2 login ->', r2)
    ok = expect(r2, expected_msg_id=5, expected_err='User already in use.')
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_car_concurrent_rental():
    print('\nRunning: test_car_concurrent_rental')
    # Ensure two different clients logged in
    send({'client_id': 'C1', 'msg_id': 0, 'payload': {'personal_details': {'name': 'Alice', 'license': 'L1'}}})
    send({'client_id': 'C2', 'msg_id': 0, 'payload': {'personal_details': {'name': 'Bob', 'license': 'L2'}}})

    # Make sure VIN22222 is available (server seeds it at startup)
    # Client C1 starts rental
    r_start1 = send({'client_id': 'C1', 'msg_id': 2, 'payload': {'vin': 'VIN22222'}})
    print(' C1 start ->', r_start1)
    # Client C2 attempts to start same VIN
    r_start2 = send({'client_id': 'C2', 'msg_id': 2, 'payload': {'vin': 'VIN22222'}})
    print(' C2 start ->', r_start2)
    ok = expect(r_start2, expected_msg_id=5, expected_err='Car already in use.')
    print(' Result:', 'PASS' if ok else 'FAIL')

    # Cleanup: end rental with C1 (attempt; if doors open, set state then end)
    r_end = send({'client_id': 'C1', 'msg_id': 3, 'payload': {'vin': 'VIN22222'}})
    print(' C1 end ->', r_end)
    return ok


def main():
    print('Automated tests against', SERVER)
    # quick server reachable check using car commands endpoint
    try:
        requests.get(f"{SERVER}/car/commands/VIN12345", timeout=2)
    except Exception as e:
        print('Server not reachable at', SERVER)
        sys.exit(2)

    all_ok = True
    all_ok &= test_user_session_conflict()
    time.sleep(0.5)
    all_ok &= test_car_concurrent_rental()

    print('\nAll tests', 'PASS' if all_ok else 'FAIL')
    sys.exit(0 if all_ok else 1)


if __name__ == '__main__':
    main()
