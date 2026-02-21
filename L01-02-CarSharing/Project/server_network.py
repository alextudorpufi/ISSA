from flask import Flask, request, jsonify
from datetime import date, datetime
from threading import Lock
import re

app = Flask(__name__)
MIN_DRIVING_AGE = 18

# In-memory state
cars = {}             # vin -> {location, is_rented, state, commands, renter}
clients = {}          # client_id -> personal details
client_sessions = {}  # client_id -> {logged_in, has_queried, active_rental_vin, ...}
license_sessions = {} # license -> client_id (prevent same user logging in on multiple terminals)
state_lock = Lock()


def success_response(client_id, data=None, info=None):
    payload = {'ok': True}
    if data is not None:
        payload['data'] = data
    if info is not None:
        payload['info'] = info
    return jsonify({'client_id': client_id, 'msg_id': 4, 'payload': payload})


def error_response(client_id, code, message, recommended_action=None):
    error = {'code': code, 'message': message}
    if recommended_action is not None:
        error['recommended_action'] = recommended_action
    return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'ok': False, 'error': error}})


def is_logged_in(client_id):
    session = client_sessions.get(client_id)
    return bool(session and session.get('logged_in'))


def compute_age(birthdate_str):
    try:
        birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None
    today = date.today()
    if birthdate > today:
        return None
    return today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))


def is_valid_license(license_num):
    if not isinstance(license_num, str):
        return False
    value = license_num.strip()
    if len(value) < 6:
        return False
    return bool(re.fullmatch(r'[A-Za-z0-9-]+', value))


@app.route('/register_car', methods=['POST'])
def register_car():
    data = request.get_json() or {}
    vin = data.get('vin')
    location = data.get('location')
    if not vin:
        return jsonify({'error': 'vin required'}), 400

    with state_lock:
        cars[vin] = {
            'location': location,
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': [],
            'renter': None
        }

    return jsonify({'ok': True, 'vin': vin})


@app.route('/car/commands/<vin>', methods=['GET'])
def get_car_commands(vin):
    with state_lock:
        car = cars.get(vin)
        if not car:
            return jsonify({'error': 'Unknown VIN'}), 404
        # return and clear queued commands
        cmds = list(car['commands'])
        car['commands'].clear()
    return jsonify({'commands': cmds})


@app.route('/car/state', methods=['POST'])
def update_car_state():
    data = request.get_json() or {}
    vin = data.get('vin')
    state = data.get('state')
    is_rented = data.get('is_rented')
    client_id = data.get('client_id')
    source = data.get('source')
    if not vin or state is None:
        return jsonify({'error': 'vin and state required'}), 400

    with state_lock:
        car = cars.get(vin)
        if not car:
            return jsonify({'error': 'Unknown VIN'}), 404

        # Accept state updates from either the current renter (client app)
        # or the car telematics process itself.
        can_update = True
        if car.get('is_rented') and car.get('renter'):
            is_renter_update = (car.get('renter') == client_id)
            is_car_agent_update = (source == 'car_agent')
            can_update = is_renter_update or is_car_agent_update
        if not can_update:
            return jsonify({'error': 'Only renter can update car state.'}), 403

        car['state'] = state
        if is_rented is not None:
            car['is_rented'] = bool(is_rented)

    return jsonify({'ok': True})


@app.route('/handle_request', methods=['POST'])
def handle_request():
    data = request.get_json() or {}
    client_id = data.get('client_id')
    msg_id = data.get('msg_id')
    payload = data.get('payload') or {}

    print(f"[NETWORK BACKEND] Received: {data}")

    # 0 - Login / Register Client
    if msg_id == 0:
        details = payload.get('personal_details') or {}
        name = details.get('name')
        license_num = details.get('license')
        birthdate = details.get('birthdate')
        if not isinstance(name, str) or not name.strip() or not isinstance(license_num, str) or not license_num.strip() or not isinstance(birthdate, str) or not birthdate.strip():
            return error_response(client_id, 'MISSING_FIELDS', 'name, license, and birthdate are required.')

        age = compute_age(birthdate)
        if age is None:
            return error_response(client_id, 'INVALID_BIRTHDATE', 'birthdate must be in YYYY-MM-DD format.')
        if age < MIN_DRIVING_AGE:
            return error_response(
                client_id,
                'UNDERAGE',
                f'Driver must be at least {MIN_DRIVING_AGE} years old.',
                recommended_action='Use a driver with age >= 18.'
            )
        if not is_valid_license(license_num):
            return error_response(
                client_id,
                'INVALID_LICENSE',
                'License identifier is invalid.',
                recommended_action='Provide a valid license identifier.'
            )

        details = {
            'name': name.strip(),
            'license': license_num.strip(),
            'birthdate': birthdate.strip()
        }
        license_num = details['license']

        # Prevent same physical user (by license) logging in on multiple terminals
        with state_lock:
            if license_num and license_num in license_sessions and license_sessions[license_num] != client_id:
                return error_response(client_id, 'LICENSE_ALREADY_IN_USE', 'User already in use.')

            clients[client_id] = details
            client_sessions[client_id] = {
                'logged_in': True,
                'has_queried': False,
                'active_rental_vin': None,
                'user_id': details.get('license'),
                'username': details.get('name')
            }
            if license_num:
                license_sessions[license_num] = client_id
        return success_response(client_id, info='Login successful.')

    # Precondition check for following actions
    if not is_logged_in(client_id):
        return error_response(client_id, 'NOT_LOGGED_IN', 'Client not logged in.')

    # 1 - Query cars available for rental
    if msg_id == 1:
        with state_lock:
            available_cars = [vin for vin, car in cars.items() if not car['is_rented']]
            client_sessions[client_id]['has_queried'] = True
        return success_response(client_id, data={'available_cars': available_cars})

    # 2 - Start Rental
    if msg_id == 2:
        vin = payload.get('vin')
        with state_lock:
            session = client_sessions.get(client_id, {})
            if not session.get('has_queried'):
                return error_response(
                    client_id,
                    'QUERY_REQUIRED',
                    'Query available cars before starting rental.'
                )
            if session.get('active_rental_vin'):
                return error_response(
                    client_id,
                    'RENTAL_ALREADY_ACTIVE',
                    'Client already has an active rental.'
                )

            car = cars.get(vin)
            if car and not car['is_rented']:
                car['is_rented'] = True
                car['renter'] = client_id
                car['commands'].append('unlock')
                client_sessions[client_id]['active_rental_vin'] = vin
                return success_response(client_id, info=f'Rental started for {vin}. Car is unlocking.')
            else:
                # clearer error when car is already rented vs invalid VIN
                if car and car['is_rented']:
                    return error_response(client_id, 'CAR_ALREADY_IN_USE', 'Car already in use.')
                return error_response(client_id, 'CAR_NOT_AVAILABLE', 'Car not available or invalid VIN.')

    # 3 - End Rental
    if msg_id == 3:
        vin = payload.get('vin')
        with state_lock:
            session = client_sessions.get(client_id, {})
            if session.get('active_rental_vin') != vin:
                return error_response(
                    client_id,
                    'NO_ACTIVE_RENTAL_FOR_CLIENT',
                    'No active rental found for this client and VIN.'
                )

            car = cars.get(vin)
            if not car or not car['is_rented']:
                return error_response(client_id, 'NO_ACTIVE_RENTAL_FOR_VIN', 'No active rental found for this VIN.')
            if car.get('renter') != client_id:
                return error_response(
                    client_id,
                    'RENTER_MISMATCH',
                    'Only current renter can end rental.',
                    recommended_action='Use the client_id that started this rental.'
                )

            state = car.get('state', {})
            doors_closed = bool(state.get('doors_closed'))
            lights_off = bool(state.get('lights_off'))
            if not doors_closed or not lights_off:
                actions = []
                if not doors_closed:
                    actions.append('close doors')
                if not lights_off:
                    actions.append('turn off lights')
                return error_response(
                    client_id,
                    'CAR_STATE_INVALID',
                    'Cannot end rental. Car state is not safe.',
                    recommended_action=' and '.join(actions).capitalize() + '.'
                )

            car['is_rented'] = False
            car['commands'].append('lock')
            car['renter'] = None
            client_sessions[client_id]['active_rental_vin'] = None
            return success_response(client_id, info=f'Rental ended for {vin}. Car is locking.')

    return error_response(client_id, 'UNKNOWN_MSG_ID', 'Unknown Message ID.')


if __name__ == '__main__':
    # Pre-register several rentable cars so you can run multiple clients/agents
    with state_lock:
        cars.setdefault('VIN12345', {
            'location': 'Strada Palat, Iasi',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': [],
            'renter': None
        })
        cars.setdefault('VIN98765', {
            'location': 'Copou, Iasi',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': [],
            'renter': None
        })
        cars.setdefault('VIN22222', {
            'location': 'Broadway, DemoCity',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': [],
            'renter': None
        })
        cars.setdefault('VIN33333', {
            'location': 'Main Square, DemoTown',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': [],
            'renter': None
        })

    print('Starting network backend on http://127.0.0.1:5000')
    app.run(host='127.0.0.1', port=5000, threaded=True)
