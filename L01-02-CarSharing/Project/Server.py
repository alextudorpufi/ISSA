from Message import Message

class CompanyBackend:
    def __init__(self):
        self.cars = {}      # Dictionary of VIN -> CarTelematics objects
        self.clients = {}   # Dictionary of ClientID -> Personal Details
        self.active_sessions = {}  # license -> client_id (to prevent same user logging in twice)
        self.renters = {}   # VIN -> client_id (who currently rented the car)
        
    def register_car(self, car):
        self.cars[car.vin] = car

    def handle_request(self, message):
        print(f"\n[BACKEND] Received {message}")
        msg_id = message.msg_id
        client_id = message.client_id
        payload = message.payload

        # 0 - Login / Register Client
        if msg_id == 0:
            details = payload.get("personal_details") or {}
            license_num = details.get('license')
            # Prevent same physical user (by license) logging in on multiple terminals
            if license_num and license_num in self.active_sessions and self.active_sessions[license_num] != client_id:
                return Message(client_id, 5, {"error": "User already in use."})

            # Register client and mark session active
            self.clients[client_id] = details
            if license_num:
                self.active_sessions[license_num] = client_id
            return Message(client_id, 4, {"info": "Login successful."})

        # Precondition check for following actions
        if client_id not in self.clients:
            return Message(client_id, 5, {"error": "Client not logged in."})

        # 1 - Query cars available for rental
        elif msg_id == 1:
            available_cars = [vin for vin, car in self.cars.items() if not car.is_rented]
            return Message(client_id, 4, {"available_cars": available_cars})

        # 2 - Start Rental
        elif msg_id == 2:
            vin = payload.get("vin")
            car = self.cars.get(vin)
            
            if car and not car.is_rented:
                car.is_rented = True
                self.renters[vin] = client_id
                car.unlock_car() # Inform the car to unlock
                return Message(client_id, 4, {"info": f"Rental started for {vin}. Car is unlocked."})
            else:
                # Provide clearer feedback when car is already rented vs invalid VIN
                if car and car.is_rented:
                    return Message(client_id, 5, {"error": "Car already in use."})
                return Message(client_id, 5, {"error": "Car not available or invalid VIN."})

        # 3 - End Rental
        elif msg_id == 3:
            vin = payload.get("vin")
            car = self.cars.get(vin)
            
            if car and car.is_rented:
                state = car.get_state()
                # Check criteria: are doors closed? are lights off?
                if state["doors_closed"] and state["lights_off"]:
                    car.is_rented = False
                    car.lock_car() # Inform the car to lock
                    # clear renter record
                    if vin in self.renters:
                        del self.renters[vin]
                    return Message(client_id, 4, {"info": f"Rental ended for {vin}. Car is locked."})
                else:
                    return Message(client_id, 5, {
                        "error": "Cannot end rental. Please ensure doors are closed and lights are off."
                    })
            else:
                return Message(client_id, 5, {"error": "No active rental found for this VIN."})

        # 6 - Close car (user action: close doors & lights)
        elif msg_id == 6:
            vin = payload.get("vin")
            state = payload.get('state') or {}
            car = self.cars.get(vin)
            if not car:
                return Message(client_id, 5, {"error": "Unknown VIN."})

            # If car is rented, only the renter can change its state
            if car.is_rented:
                renter = self.renters.get(vin)
                if renter and renter != client_id:
                    return Message(client_id, 5, {"error": "Only renter can update car state."})

            # Apply state
            if 'doors_closed' in state:
                car.doors_closed = bool(state['doors_closed'])
            if 'lights_off' in state:
                car.lights_off = bool(state['lights_off'])
            return Message(client_id, 4, {"info": f"Car state updated for {vin}."})
                
        return Message(client_id, 5, {"error": "Unknown Message ID."})