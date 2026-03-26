import socket
import select
import pickle
import datetime

from typing import *


class ObjectSocketParams:
    """Constants used for object socket communication configuration.

    Attributes:
        OBJECT_HEADER_SIZE_BYTES: Number of bytes used to encode the payload size.
        DEFAULT_TIMEOUT_S: Default timeout in seconds for receiving operations.
        CHUNK_SIZE_BYTES: Maximum number of bytes to read from the socket in one go.
    """
    OBJECT_HEADER_SIZE_BYTES = 4
    DEFAULT_TIMEOUT_S = 1
    CHUNK_SIZE_BYTES = 1024


class ObjectSenderSocket:
    """A socket wrapper designed to send Python objects over a TCP connection.

    This server-side class binds to a given IP and port, awaits a single 
    receiver to connect, and allows sending arbitrary pickle-serializable objects.

    Attributes:
        ip: The IP address the socket is bound to.
        port: The port number the socket is bound to.
        sock: The underlying server socket listening for connections.
        conn: The socket connection to the connected receiver.
        print_when_awaiting_receiver: Flag to enable connection status logs.
        print_when_sending_object: Flag to enable object sending logs.
    """
    ip: str
    port: int
    sock: socket.socket
    conn: socket.socket
    print_when_awaiting_receiver: bool
    print_when_sending_object: bool

    def __init__(self, ip: str, port: int,
                 print_when_awaiting_receiver: bool = False,
                 print_when_sending_object: bool = False):
        """Initializes the sender socket, binds it, and blocks until a receiver connects.

        Args:
            ip: The IP address to bind to (e.g., '127.0.0.1').
            port: The port number to bind to.
            print_when_awaiting_receiver: If True, prints status while waiting for a client.
            print_when_sending_object: If True, prints the byte size of sent objects.
        """
        self.ip = ip
        self.port = port

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        # Pro-tip applied: Allow immediate port reuse if the script restarts quickly
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.ip, self.port))
        
        self.conn = None

        self.print_when_awaiting_receiver = print_when_awaiting_receiver
        self.print_when_sending_object = print_when_sending_object

        self.await_receiver_conection()

    def await_receiver_conection(self):
        """Listens for and accepts a single incoming connection from a receiver."""
        if self.print_when_awaiting_receiver:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] awaiting receiver connection...')

        self.sock.listen(1)
        self.conn, _ = self.sock.accept()

        if self.print_when_awaiting_receiver:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] receiver connected')

    def close(self):
        """Closes the active connection to the receiver."""
        self.conn.close()
        self.conn = None

    def is_connected(self) -> bool:
        """Checks if there is an active connection to a receiver.

        Returns:
            True if connected, False otherwise.
        """
        return self.conn is not None

    def send_object(self, obj: Any):
        """Serializes and sends a Python object to the connected receiver.

        The protocol sends a fixed-size header containing the payload size, 
        followed by the pickled object payload itself.

        Args:
            obj: Any Python object that can be serialized by the `pickle` module.
        """
        data = pickle.dumps(obj)
        data_size = len(data)
        data_size_encoded = data_size.to_bytes(ObjectSocketParams.OBJECT_HEADER_SIZE_BYTES, 'little')
        self.conn.sendall(data_size_encoded)
        self.conn.sendall(data)
        
        if self.print_when_sending_object:
            print(f'[{datetime.datetime.now()}][ObjectSenderSocket/{self.ip}:{self.port}] Sent object of size {data_size} bytes.')



class ObjectReceiverSocket:
    """A socket wrapper designed to receive Python objects over a TCP connection.

    This client-side class connects to a given IP and port and allows 
    receiving arbitrary pickle-serializable objects.

    Attributes:
        ip: The target IP address to connect to.
        port: The target port number to connect to.
        conn: The active socket connection to the sender.
        print_when_connecting_to_sender: Flag to enable connection status logs.
        print_when_receiving_object: Flag to enable object receiving logs.
    """
    ip: str
    port: int
    conn: socket.socket
    print_when_connecting_to_sender: bool
    print_when_receiving_object: bool

    def __init__(self, ip: str, port: int,
                 print_when_connecting_to_sender: bool = False,
                 print_when_receiving_object: bool = False):
        """Initializes the receiver socket and connects to the sender.

        Args:
            ip: The IP address of the sender to connect to.
            port: The port number of the sender.
            print_when_connecting_to_sender: If True, prints status while connecting.
            print_when_receiving_object: If True, prints the byte size of received objects.
        """
        self.ip = ip
        self.port = port
        self.print_when_connecting_to_sender = print_when_connecting_to_sender
        self.print_when_receiving_object = print_when_receiving_object

        self.connect_to_sender()

    def connect_to_sender(self):
        """Establishes a TCP connection to the sender socket."""
        if self.print_when_connecting_to_sender:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] connecting to sender...')

        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.connect((self.ip, self.port))

        if self.print_when_connecting_to_sender:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] connected to sender')

    def close(self):
        """Closes the active connection to the sender."""
        self.conn.close()
        self.conn = None

    def is_connected(self) -> bool:
        """Checks if there is an active connection to the sender.

        Returns:
            True if connected, False otherwise.
        """
        return self.conn is not None

    def recv_object(self) -> Any:
        """Receives and deserializes a Python object from the sender.

        Returns:
            The reconstructed Python object.
        """
        obj_size_bytes = self._recv_object_size()
        data = self._recv_all(obj_size_bytes)
        obj = pickle.loads(data)
        
        if self.print_when_receiving_object:
            print(f'[{datetime.datetime.now()}][ObjectReceiverSocket/{self.ip}:{self.port}] Received object of size {obj_size_bytes} bytes.')
        return obj

    def _recv_with_timeout(self, n_bytes: int, timeout_s: float = ObjectSocketParams.DEFAULT_TIMEOUT_S) -> Optional[bytes]:
        """Attempts to receive a specific number of bytes within a timeout period.

        Args:
            n_bytes: The maximum number of bytes to read.
            timeout_s: The maximum time to wait for data, in seconds.

        Returns:
            The received bytes, or None if the timeout elapsed before data arrived.
        """
        rlist, _1, _2 = select.select([self.conn], [], [], timeout_s)
        if rlist:
            data = self.conn.recv(n_bytes)
            return data
        else:
            return None  # Only returned on timeout

    def _recv_all(self, n_bytes: int, timeout_s: float = ObjectSocketParams.DEFAULT_TIMEOUT_S) -> bytes:
        """Reads an exact number of bytes from the socket in chunks.

        Args:
            n_bytes: The total number of bytes to receive.
            timeout_s: The timeout in seconds for each individual chunk.

        Returns:
            The complete byte sequence received.

        Raises:
            socket.error: If a timeout occurs before all required bytes are received.
        """
        data = []
        left_to_recv = n_bytes
        while left_to_recv > 0:
            desired_chunk_size = min(ObjectSocketParams.CHUNK_SIZE_BYTES, left_to_recv)
            chunk = self._recv_with_timeout(desired_chunk_size, timeout_s)
            
            if chunk is not None:
                data += [chunk]
                left_to_recv -= len(chunk)
            else:  # no more data incoming, timeout
                bytes_received = sum(map(len, data))
                raise socket.error(f'Timeout elapsed without any new data being received. '
                                   f'{bytes_received} / {n_bytes} bytes received.')
        data = b''.join(data)
        return data

    def _recv_object_size(self) -> int:
        """Reads the header to determine the size of the incoming object payload.

        Returns:
            The expected size of the pickled object in bytes.
        """
        data = self._recv_all(ObjectSocketParams.OBJECT_HEADER_SIZE_BYTES)
        obj_size_bytes = int.from_bytes(data, 'little')
        return obj_size_bytes