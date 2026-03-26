import argparse

import cv2

import object_socket


def main() -> None:
    parser = argparse.ArgumentParser(description="Receive processed frames and display final output.")
    parser.add_argument("--ip", default="127.0.0.1", help="Processor IP")
    parser.add_argument("--port", type=int, default=5001, help="Processor port")
    args = parser.parse_args()

    receiver = object_socket.ObjectReceiverSocket(
        args.ip,
        args.port,
        print_when_connecting_to_sender=True,
        print_when_receiving_object=False,
    )

    while True:
        ret, frame = receiver.recv_object()
        if not ret:
            break

        cv2.imshow("Exercise 11 - Final", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    receiver.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
