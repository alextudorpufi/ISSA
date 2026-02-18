from Message import Message

class PhoneApplication:
    def __init__(self, client_id, backend):
        self.client_id = client_id
        self.backend = backend
        self.is_logged_in = False
        self.queried_cars = []

    def login(self, name, license_number):
        print("\n--- APP: Attempting Login ---")
        details = {"name": name, "license": license_number}
        msg = Message(self.client_id, 0, {"personal_details": details})
        response = self.backend.handle_request(msg)
        
        if response.msg_id == 4: # Success
            self.is_logged_in = True
            print("APP: Login Success!")
        else:
            print(f"APP: Login Failed - {response.payload.get('error')}")

    def query_cars(self):
        print("\n--- APP: Querying Available Cars ---")
        if not self.is_logged_in:
            print("APP: Error - You must be logged in to query cars.") # Precondition check
            return

        msg = Message(self.client_id, 1)
        response = self.backend.handle_request(msg)
        
        if response.msg_id == 4:
            self.queried_cars = response.payload.get("available_cars")
            print(f"APP: Cars available near you: {self.queried_cars}")
        else:
            print(f"APP: Query Failed - {response.payload.get('error')}")

    def start_rental(self, vin):
        print(f"\n--- APP: Attempting to Start Rental for {vin} ---")
        if vin not in self.queried_cars:
            print("APP: Error - You must query and select a valid car first.") # Precondition check
            return
            
        msg = Message(self.client_id, 2, {"vin": vin})
        response = self.backend.handle_request(msg)
        
        if response.msg_id == 4:
            print(f"APP: Success! {response.payload.get('info')}")
        else:
            print(f"APP: Denied - {response.payload.get('error')}")

    def end_rental(self, vin):
        print(f"\n--- APP: Attempting to End Rental for {vin} ---")
        msg = Message(self.client_id, 3, {"vin": vin})
        response = self.backend.handle_request(msg)
        
        if response.msg_id == 4:
            print(f"APP: Success! {response.payload.get('info')}")
        else:
            print(f"APP: Denied - {response.payload.get('error')}")
            print("APP: Please do the recommended action and restart the end rental flow.")

    def close_car(self, vin):
        """User action: request to set car doors closed and lights off.
        Sends a Message to the backend so the backend can enforce authorization.
        """
        msg = Message(self.client_id, 6, {"vin": vin, "state": {"doors_closed": True, "lights_off": True}})
        response = self.backend.handle_request(msg)
        if response.msg_id == 4:
            print(f"APP: {response.payload.get('info')}")
        else:
            print(f"APP: Error - {response.payload.get('error')}")