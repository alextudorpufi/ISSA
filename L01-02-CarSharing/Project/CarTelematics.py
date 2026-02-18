class CarTelematics:
    def __init__(self, vin, location):
        self.vin = vin
        self.location = location
        self.is_rented = False
        # Physical states for the End Rental check
        self.doors_closed = True
        self.lights_off = True

    def unlock_car(self):
        print(f"[CAR {self.vin}] Telematics: Unlocking doors...")
        self.doors_closed = False

    def lock_car(self):
        print(f"[CAR {self.vin}] Telematics: Locking doors...")
        self.doors_closed = True

    def get_state(self):
        # The backend uses this to decide if it can approve the end rental
        return {
            "doors_closed": self.doors_closed,
            "lights_off": self.lights_off
        }