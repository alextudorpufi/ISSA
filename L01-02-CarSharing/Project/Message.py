class Message:
    def __init__(self, client_id, msg_id, payload=None):
        self.client_id = client_id
        self.msg_id = msg_id  # 0=Login, 1=Query, 2=Start, 3=End, 4=Success, 5=Error
        self.payload = payload if payload is not None else {}

    def __str__(self):
        return f"Message(ClientID: {self.client_id}, MsgID: {self.msg_id}, Payload: {self.payload})"