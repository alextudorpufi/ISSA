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


def payload_error(resp):
    return resp.get('payload', {}).get('error', {})


def expect(resp, expected_msg_id=None, expected_code=None):
    ok = True
    if expected_msg_id is not None and resp.get('msg_id') != expected_msg_id:
        ok = False
    if expected_code is not None and payload_error(resp).get('code') != expected_code:
        ok = False
    return ok


def test_query_required_before_start():
    print('Running: test_query_required_before_start')
    send({'client_id': 'Q_START_1', 'msg_id': 0, 'payload': {'personal_details': {'name': 'QA', 'license': 'QAL1234', 'birthdate': '2000-01-01'}}})
    r = send({'client_id': 'Q_START_1', 'msg_id': 2, 'payload': {'vin': 'VIN33333'}})
    print(' start without query ->', r)
    ok = expect(r, expected_msg_id=5, expected_code='QUERY_REQUIRED')
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_non_renter_cannot_end_rental():
    print('\nRunning: test_non_renter_cannot_end_rental')
    send({'client_id': 'OWN_A', 'msg_id': 0, 'payload': {'personal_details': {'name': 'OwnerA', 'license': 'OWNA111', 'birthdate': '1995-05-01'}}})
    send({'client_id': 'OWN_B', 'msg_id': 0, 'payload': {'personal_details': {'name': 'OwnerB', 'license': 'OWNB222', 'birthdate': '1996-05-01'}}})
    send({'client_id': 'OWN_A', 'msg_id': 1, 'payload': {}})
    r_start = send({'client_id': 'OWN_A', 'msg_id': 2, 'payload': {'vin': 'VIN22222'}})
    print(' OWN_A start ->', r_start)
    r_end_other = send({'client_id': 'OWN_B', 'msg_id': 3, 'payload': {'vin': 'VIN22222'}})
    print(' OWN_B end ->', r_end_other)
    ok = expect(r_end_other, expected_msg_id=5, expected_code='NO_ACTIVE_RENTAL_FOR_CLIENT')
    print(' Result:', 'PASS' if ok else 'FAIL')
    send({'client_id': 'OWN_A', 'msg_id': 3, 'payload': {'vin': 'VIN22222'}})
    return ok


def test_end_requires_safe_car_state_with_recommended_action():
    print('\nRunning: test_end_requires_safe_car_state_with_recommended_action')
    send({'client_id': 'STATE_C', 'msg_id': 0, 'payload': {'personal_details': {'name': 'StateC', 'license': 'STATEC9', 'birthdate': '1990-01-01'}}})
    send({'client_id': 'STATE_C', 'msg_id': 1, 'payload': {}})
    r_start = send({'client_id': 'STATE_C', 'msg_id': 2, 'payload': {'vin': 'VIN33333'}})
    print(' STATE_C start ->', r_start)

    # Simulate unsafe state from the renter side.
    requests.post(
        f"{SERVER}/car/state",
        json={
            'vin': 'VIN33333',
            'client_id': 'STATE_C',
            'state': {'doors_closed': False, 'lights_off': False},
            'is_rented': True
        },
        timeout=3
    )
    r_end = send({'client_id': 'STATE_C', 'msg_id': 3, 'payload': {'vin': 'VIN33333'}})
    print(' STATE_C end with bad state ->', r_end)
    err = payload_error(r_end)
    ok = (
        expect(r_end, expected_msg_id=5, expected_code='CAR_STATE_INVALID')
        and isinstance(err.get('recommended_action'), str)
        and len(err.get('recommended_action', '')) > 0
    )
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_success_flow_returns_msg4():
    print('\nRunning: test_success_flow_returns_msg4')
    c = 'OK_FLOW'
    send({'client_id': c, 'msg_id': 0, 'payload': {'personal_details': {'name': 'OK', 'license': 'OKFLOW1', 'birthdate': '1992-06-15'}}})
    r_query = send({'client_id': c, 'msg_id': 1, 'payload': {}})
    print(' query ->', r_query)
    r_start = send({'client_id': c, 'msg_id': 2, 'payload': {'vin': 'VIN12345'}})
    print(' start ->', r_start)
    # Make safe before ending.
    requests.post(
        f"{SERVER}/car/state",
        json={
            'vin': 'VIN12345',
            'client_id': c,
            'state': {'doors_closed': True, 'lights_off': True},
            'is_rented': True
        },
        timeout=3
    )
    r_end = send({'client_id': c, 'msg_id': 3, 'payload': {'vin': 'VIN12345'}})
    print(' end ->', r_end)
    ok = (
        expect(r_query, expected_msg_id=4)
        and expect(r_start, expected_msg_id=4)
        and expect(r_end, expected_msg_id=4)
    )
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_register_ok():
    print('\nRunning: test_register_ok')
    r = send({
        'client_id': 'REG_OK',
        'msg_id': 0,
        'payload': {'personal_details': {'name': 'Alice', 'license': 'A123456', 'birthdate': '2000-01-01'}}
    })
    print(' register ok ->', r)
    ok = expect(r, expected_msg_id=4)
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_register_underage():
    print('\nRunning: test_register_underage')
    r = send({
        'client_id': 'REG_UNDER',
        'msg_id': 0,
        'payload': {'personal_details': {'name': 'Teen', 'license': 'T123456', 'birthdate': '2010-01-01'}}
    })
    print(' register underage ->', r)
    err = payload_error(r)
    ok = (
        expect(r, expected_msg_id=5, expected_code='UNDERAGE')
        and isinstance(err.get('recommended_action'), str)
        and len(err.get('recommended_action', '')) > 0
    )
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_register_invalid_birthdate():
    print('\nRunning: test_register_invalid_birthdate')
    r = send({
        'client_id': 'REG_BDAY',
        'msg_id': 0,
        'payload': {'personal_details': {'name': 'BadDate', 'license': 'B123456', 'birthdate': '01-01-2000'}}
    })
    print(' register invalid birthdate ->', r)
    ok = expect(r, expected_msg_id=5, expected_code='INVALID_BIRTHDATE')
    print(' Result:', 'PASS' if ok else 'FAIL')
    return ok


def test_register_invalid_license():
    print('\nRunning: test_register_invalid_license')
    r = send({
        'client_id': 'REG_LIC',
        'msg_id': 0,
        'payload': {'personal_details': {'name': 'BadLic', 'license': 'AB12', 'birthdate': '1999-01-01'}}
    })
    print(' register invalid license ->', r)
    err = payload_error(r)
    ok = (
        expect(r, expected_msg_id=5, expected_code='INVALID_LICENSE')
        and isinstance(err.get('recommended_action'), str)
        and len(err.get('recommended_action', '')) > 0
    )
    print(' Result:', 'PASS' if ok else 'FAIL')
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
    all_ok &= test_register_ok()
    time.sleep(0.5)
    all_ok &= test_register_underage()
    time.sleep(0.5)
    all_ok &= test_register_invalid_birthdate()
    time.sleep(0.5)
    all_ok &= test_register_invalid_license()
    time.sleep(0.5)
    all_ok &= test_query_required_before_start()
    time.sleep(0.5)
    all_ok &= test_non_renter_cannot_end_rental()
    time.sleep(0.5)
    all_ok &= test_end_requires_safe_car_state_with_recommended_action()
    time.sleep(0.5)
    all_ok &= test_success_flow_returns_msg4()

    print('\nAll tests', 'PASS' if all_ok else 'FAIL')
    sys.exit(0 if all_ok else 1)


if __name__ == '__main__':
    main()
