from Server import CompanyBackend
from Client import PhoneApplication
from CarTelematics import CarTelematics

if __name__ == "__main__":

    # 1. Setup the system
    backend = CompanyBackend()
    car1 = CarTelematics(vin="VIN12345", location="Strada Palat, Iasi")
    car2 = CarTelematics(vin="VIN98765", location="Copou, Iasi")
    backend.register_car(car1)
    backend.register_car(car2)

    app = PhoneApplication(client_id="User_001", backend=backend)

    # 2. Execute Use Cases
    
    # Use Case 1: Login [cite: 46]
    app.login("John Doe", "B123456")

    # Use Case 2: Query Cars [cite: 50]
    app.query_cars()

    # Use Case 3: Start Rental [cite: 55]
    app.start_rental("VIN12345")

    # Use Case 4: End Rental (Failed Attempt - Doors are still open from unlocking) [cite: 67, 68]
    # The user forgot to close the door!
    app.end_rental("VIN12345")

    # User performs recommended action (closing the door) and tries again [cite: 68]
    print("\n[USER ACTION] User closes the car doors...")
    car1.doors_closed = True 
    
    # End Rental (Successful Attempt) [cite: 66]
    app.end_rental("VIN12345")