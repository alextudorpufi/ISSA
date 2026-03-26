import cv2
import numpy as np
import object_socket
import os


s = object_socket.ObjectSenderSocket('127.0.0.1', 5000, print_when_awaiting_receiver=True, print_when_sending_object=True)

base_dir = os.path.dirname(os.path.abspath(__file__))
video_path = os.path.join(base_dir, 'data', 'Venice_10.mp4')
video = cv2.VideoCapture(video_path)

if not video.isOpened():
    raise FileNotFoundError(f'Could not open video file: {video_path}')

while True:
    ret, frame = video.read()
    s.send_object((ret, frame))

    if not ret:
        break

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video.release()

#
# for i in range(5):
#     a = np.random.randint(1, 9, (3, 3))
#     s.send(a)
#
#     print(f'\n--- {i} ---\n')
#     print(a)







