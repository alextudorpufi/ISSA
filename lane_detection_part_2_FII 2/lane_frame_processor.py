import argparse
import time

import cv2
import numpy as np

import object_socket


class LaneProcessor:
    def __init__(self) -> None:
        self.resize_scale = 0.5
        self.line_thickness = 3
        self.smoothing_alpha = 0.25
        self.max_step_px = 30

        self.prev_left_top_x = None
        self.prev_left_bottom_x = None
        self.prev_right_top_x = None
        self.prev_right_bottom_x = None

        self.previous_time = time.perf_counter()
        self.smoothed_fps = 0.0

    def _smooth_x(self, previous_x, candidate_x):
        if previous_x is None:
            return int(round(candidate_x))

        clamped_x = np.clip(candidate_x, previous_x - self.max_step_px, previous_x + self.max_step_px)
        blended_x = (1.0 - self.smoothing_alpha) * previous_x + self.smoothing_alpha * clamped_x
        return int(round(blended_x))

    def process(self, frame):
        height, width = frame.shape[:2]
        resized_width = int(width * self.resize_scale)
        resized_height = int(height * self.resize_scale)
        frame2 = cv2.resize(frame, (resized_width, resized_height))

        b_channel, g_channel, r_channel = cv2.split(frame2)
        frame3 = (0.6 * g_channel + 0.3 * r_channel + 0.1 * b_channel).astype("uint8")

        h, w = frame3.shape
        trapezoid_frame = np.zeros(frame3.shape, dtype=np.uint8)

        pt1 = (int(w * 0.58), int(h * 0.75))
        pt2 = (int(w * 0.42), int(h * 0.75))
        pt3 = (int(w * 0.00), int(h * 1.00))
        pt4 = (int(w * 1.00), int(h * 1.00))

        trapezoid_points = np.array([pt1, pt2, pt3, pt4], dtype=np.int32)
        cv2.fillConvexPoly(trapezoid_frame, trapezoid_points, 1)

        frame4 = frame3 * trapezoid_frame

        source_bounds = np.float32(trapezoid_points)
        destination_bounds = np.float32(
            [
                (w - 1, 0),
                (0, 0),
                (0, h - 1),
                (w - 1, h - 1),
            ]
        )

        perspective_matrix = cv2.getPerspectiveTransform(source_bounds, destination_bounds)
        frame5 = cv2.warpPerspective(frame4, perspective_matrix, (w, h))
        frame6 = cv2.blur(frame5, ksize=(5, 5))

        sobel_vertical = np.float32(
            [
                [-1, -2, -1],
                [0, 0, 0],
                [1, 2, 1],
            ]
        )
        sobel_horizontal = np.transpose(sobel_vertical)

        frame6_float32 = np.float32(frame6)
        sobel_vertical_result = cv2.filter2D(frame6_float32, -1, sobel_vertical)
        sobel_horizontal_result = cv2.filter2D(frame6_float32, -1, sobel_horizontal)
        sobel_combined = np.sqrt(sobel_vertical_result ** 2 + sobel_horizontal_result ** 2)

        frame7 = cv2.convertScaleAbs(sobel_combined)

        threshold = int(255 / 2)
        _, frame8 = cv2.threshold(frame7, threshold, 255, cv2.THRESH_BINARY)

        frame9 = frame8.copy()
        side_noise_width = int(w * 0.05)
        frame9[:, :side_noise_width] = 0
        frame9[:, w - side_noise_width:] = 0

        denoise_kernel = np.ones((3, 3), dtype=np.uint8)
        frame9 = cv2.morphologyEx(frame9, cv2.MORPH_OPEN, denoise_kernel)
        frame9 = cv2.morphologyEx(frame9, cv2.MORPH_CLOSE, denoise_kernel)

        mid_x = w // 2
        left_half = frame9[:, :mid_x]
        right_half = frame9[:, mid_x:]

        left_coordinates = np.argwhere(left_half == 255)
        right_coordinates = np.argwhere(right_half == 255)

        left_ys = left_coordinates[:, 0]
        left_xs = left_coordinates[:, 1]

        right_ys = right_coordinates[:, 0]
        right_xs = right_coordinates[:, 1] + mid_x

        left_top_y = 0
        left_bottom_y = h - 1
        right_top_y = 0
        right_bottom_y = h - 1

        if left_xs.size >= 20 and left_ys.size >= 20:
            left_c, left_m = np.polynomial.polynomial.polyfit(left_ys, left_xs, deg=1)
            if np.isfinite(left_m) and np.isfinite(left_c):
                left_top_x_candidate = left_m * left_top_y + left_c
                left_bottom_x_candidate = left_m * left_bottom_y + left_c

                if np.isfinite(left_top_x_candidate) and abs(left_top_x_candidate) <= 1e8:
                    self.prev_left_top_x = self._smooth_x(self.prev_left_top_x, left_top_x_candidate)
                if np.isfinite(left_bottom_x_candidate) and abs(left_bottom_x_candidate) <= 1e8:
                    self.prev_left_bottom_x = self._smooth_x(self.prev_left_bottom_x, left_bottom_x_candidate)

        if right_xs.size >= 20 and right_ys.size >= 20:
            right_c, right_m = np.polynomial.polynomial.polyfit(right_ys, right_xs, deg=1)
            if np.isfinite(right_m) and np.isfinite(right_c):
                right_top_x_candidate = right_m * right_top_y + right_c
                right_bottom_x_candidate = right_m * right_bottom_y + right_c

                if np.isfinite(right_top_x_candidate) and abs(right_top_x_candidate) <= 1e8:
                    self.prev_right_top_x = self._smooth_x(self.prev_right_top_x, right_top_x_candidate)
                if np.isfinite(right_bottom_x_candidate) and abs(right_bottom_x_candidate) <= 1e8:
                    self.prev_right_bottom_x = self._smooth_x(self.prev_right_bottom_x, right_bottom_x_candidate)

        if self.prev_left_top_x is None:
            self.prev_left_top_x = int(w * 0.35)
        if self.prev_left_bottom_x is None:
            self.prev_left_bottom_x = int(w * 0.20)
        if self.prev_right_top_x is None:
            self.prev_right_top_x = int(w * 0.65)
        if self.prev_right_bottom_x is None:
            self.prev_right_bottom_x = int(w * 0.80)

        self.prev_left_top_x = int(np.clip(self.prev_left_top_x, 0, w - 1))
        self.prev_left_bottom_x = int(np.clip(self.prev_left_bottom_x, 0, w - 1))
        self.prev_right_top_x = int(np.clip(self.prev_right_top_x, 0, w - 1))
        self.prev_right_bottom_x = int(np.clip(self.prev_right_bottom_x, 0, w - 1))

        left_top = (self.prev_left_top_x, left_top_y)
        left_bottom = (self.prev_left_bottom_x, left_bottom_y)
        right_top = (self.prev_right_top_x, right_top_y)
        right_bottom = (self.prev_right_bottom_x, right_bottom_y)

        left_line_topdown = np.zeros((h, w), dtype=np.uint8)
        right_line_topdown = np.zeros((h, w), dtype=np.uint8)
        cv2.line(left_line_topdown, left_top, left_bottom, 255, 100)
        cv2.line(right_line_topdown, right_top, right_bottom, 255, self.line_thickness)

        reverse_perspective_matrix = cv2.getPerspectiveTransform(destination_bounds, source_bounds)
        left_line_trapezoid = cv2.warpPerspective(left_line_topdown, reverse_perspective_matrix, (w, h))
        right_line_trapezoid = cv2.warpPerspective(right_line_topdown, reverse_perspective_matrix, (w, h))

        left_line_coordinates = np.argwhere(left_line_trapezoid == 255)
        right_line_coordinates = np.argwhere(right_line_trapezoid == 255)

        frame11 = frame2.copy()
        if left_line_coordinates.size > 0:
            frame11[left_line_coordinates[:, 0], left_line_coordinates[:, 1]] = (50, 50, 250)
        if right_line_coordinates.size > 0:
            frame11[right_line_coordinates[:, 0], right_line_coordinates[:, 1]] = (50, 250, 50)

        current_time = time.perf_counter()
        frame_duration = current_time - self.previous_time
        self.previous_time = current_time
        if frame_duration > 0:
            instant_fps = 1.0 / frame_duration
            if self.smoothed_fps == 0.0:
                self.smoothed_fps = instant_fps
            else:
                self.smoothed_fps = 0.9 * self.smoothed_fps + 0.1 * instant_fps

        cv2.putText(
            frame11,
            f"FPS: {self.smoothed_fps:.1f}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        return frame11


def main() -> None:
    parser = argparse.ArgumentParser(description="Receive frames, process lane detection, and forward final frames.")
    parser.add_argument("--input-ip", default="127.0.0.1", help="Producer IP")
    parser.add_argument("--input-port", type=int, default=5000, help="Producer port")
    parser.add_argument("--output-ip", default="127.0.0.1", help="Display listener IP")
    parser.add_argument("--output-port", type=int, default=5001, help="Display listener port")
    args = parser.parse_args()

    receiver = object_socket.ObjectReceiverSocket(
        args.input_ip,
        args.input_port,
        print_when_connecting_to_sender=True,
        print_when_receiving_object=False,
    )

    sender = object_socket.ObjectSenderSocket(
        args.output_ip,
        args.output_port,
        print_when_awaiting_receiver=True,
        print_when_sending_object=False,
    )

    processor = LaneProcessor()

    while True:
        ret, frame = receiver.recv_object()
        if not ret:
            sender.send_object((False, None))
            break

        frame11 = processor.process(frame)
        sender.send_object((True, frame11))

    receiver.close()
    sender.close()


if __name__ == "__main__":
    main()
