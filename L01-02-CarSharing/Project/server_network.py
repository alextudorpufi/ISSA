from flask import Flask, request, jsonify
from threading import Lock

app = Flask(__name__)

# In-memory state
cars = {}       # vin -> {location, is_rented, state, commands, renter}
clients = {}    # client_id -> personal details
sessions = {}   # license -> client_id (prevent same user logging in on multiple terminals)
state_lock = Lock()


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
            'commands': []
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
    if not vin or state is None:
        return jsonify({'error': 'vin and state required'}), 400

    with state_lock:
        car = cars.get(vin)
        if not car:
            return jsonify({'error': 'Unknown VIN'}), 404
        # If car is rented, only the renter can update the state
        if car.get('is_rented') and car.get('renter') and car.get('renter') != client_id:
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
        license_num = details.get('license')
        # Prevent same physical user (by license) logging in on multiple terminals
        if license_num and license_num in sessions and sessions[license_num] != client_id:
            return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'User already in use.'}})

        clients[client_id] = details
        if license_num:
            sessions[license_num] = client_id
        return jsonify({'client_id': client_id, 'msg_id': 4, 'payload': {'info': 'Login successful.'}})

    # Precondition check for following actions
    if client_id not in clients:
        return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'Client not logged in.'}})

    # 1 - Query cars available for rental
    if msg_id == 1:
        with state_lock:
            available_cars = [vin for vin, car in cars.items() if not car['is_rented']]
        return jsonify({'client_id': client_id, 'msg_id': 4, 'payload': {'available_cars': available_cars}})

    # 2 - Start Rental
    if msg_id == 2:
        vin = payload.get('vin')
        with state_lock:
            car = cars.get(vin)
            if car and not car['is_rented']:
                car['is_rented'] = True
                car['renter'] = client_id
                car['commands'].append('unlock')
                return jsonify({'client_id': client_id, 'msg_id': 4, 'payload': {'info': f'Rental started for {vin}. Car is unlocking.'}})
            else:
                # clearer error when car is already rented vs invalid VIN
                if car and car['is_rented']:
                    return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'Car already in use.'}})
                return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'Car not available or invalid VIN.'}})

    # 3 - End Rental
    if msg_id == 3:
        vin = payload.get('vin')
        with state_lock:
            car = cars.get(vin)
            if car and car['is_rented']:
                state = car.get('state', {})
                if state.get('doors_closed') and state.get('lights_off'):
                    car['is_rented'] = False
                    car['commands'].append('lock')
                    car['renter'] = None
                    return jsonify({'client_id': client_id, 'msg_id': 4, 'payload': {'info': f'Rental ended for {vin}. Car is locking.'}})
                else:
                    return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'Cannot end rental. Please ensure doors are closed and lights are off.'}})
            else:
                return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'No active rental found for this VIN.'}})

    return jsonify({'client_id': client_id, 'msg_id': 5, 'payload': {'error': 'Unknown Message ID.'}})


if __name__ == '__main__':
    # Pre-register several rentable cars so you can run multiple clients/agents
    with state_lock:
        cars.setdefault('VIN12345', {
            'location': 'Strada Palat, Iasi',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': []
        })
        cars.setdefault('VIN98765', {
            'location': 'Copou, Iasi',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': []
        })
        cars.setdefault('VIN22222', {
            'location': 'Broadway, DemoCity',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': []
        })
        cars.setdefault('VIN33333', {
            'location': 'Main Square, DemoTown',
            'is_rented': False,
            'state': {'doors_closed': True, 'lights_off': True},
            'commands': []
        })

        # Pre-register some sample (not logged-in) clients for testing
        clients.setdefault('SampleClientA', {'name': 'Alice', 'license': 'A111111'})
        clients.setdefault('SampleClientB', {'name': 'Bob', 'license': 'B222222'})

    print('Starting network backend on http://127.0.0.1:5000')
    app.run(host='127.0.0.1', port=5000)
