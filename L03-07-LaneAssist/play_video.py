import cv2
import numpy as np
import time
from pathlib import Path

video_path = Path(__file__).with_name("Lane_Detection_Test_Video_01.mp4")
cam = cv2.VideoCapture(str(video_path))

if not cam.isOpened():
    raise FileNotFoundError(f"Could not open video file: {video_path}")

resize_scale = 0.5

line_thickness = 3
smoothing_alpha = 0.25
max_step_px = 30

prev_left_top_x = None
prev_left_bottom_x = None
prev_right_top_x = None
prev_right_bottom_x = None

previous_time = time.perf_counter()
smoothed_fps = 0.0


def _smooth_x(previous_x, candidate_x):
    if previous_x is None:
        return int(round(candidate_x))

    clamped_x = np.clip(candidate_x, previous_x - max_step_px, previous_x + max_step_px)
    blended_x = (1.0 - smoothing_alpha) * previous_x + smoothing_alpha * clamped_x
    return int(round(blended_x))

while True:
    ret, frame = cam.read()

    if ret is False:
        break

    height, width = frame.shape[:2]
    resized_width = int(width * resize_scale)
    resized_height = int(height * resize_scale)
    frame2 = cv2.resize(frame, (resized_width, resized_height))

    b_channel, g_channel, r_channel = cv2.split(frame2)
    frame3 = (0.6 * g_channel + 0.3 * r_channel + 0.1 * b_channel).astype("uint8")

    h, w = frame3.shape
    trapezoid_frame = np.zeros(frame3.shape, dtype=np.uint8)

    pt1 = (int(w * 0.58), int(h * 0.75))  # upper right
    pt2 = (int(w * 0.42), int(h * 0.75))  # upper left
    pt3 = (int(w * 0.00), int(h * 1.00))  # lower left
    pt4 = (int(w * 1.00), int(h * 1.00))  # lower right

    trapezoid_points = np.array([pt1, pt2, pt3, pt4], dtype=np.int32)
    cv2.fillConvexPoly(trapezoid_frame, trapezoid_points, 1)

    frame4 = frame3 * trapezoid_frame

    source_bounds = np.float32(trapezoid_points)
    destination_bounds = np.float32(
        [
            (w - 1, 0),      # upper right
            (0, 0),          # upper left
            (0, h - 1),      # lower left
            (w - 1, h - 1),  # lower right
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
                prev_left_top_x = _smooth_x(prev_left_top_x, left_top_x_candidate)
            if np.isfinite(left_bottom_x_candidate) and abs(left_bottom_x_candidate) <= 1e8:
                prev_left_bottom_x = _smooth_x(prev_left_bottom_x, left_bottom_x_candidate)

    if right_xs.size >= 20 and right_ys.size >= 20:
        right_c, right_m = np.polynomial.polynomial.polyfit(right_ys, right_xs, deg=1)
        if np.isfinite(right_m) and np.isfinite(right_c):
            right_top_x_candidate = right_m * right_top_y + right_c
            right_bottom_x_candidate = right_m * right_bottom_y + right_c

            if np.isfinite(right_top_x_candidate) and abs(right_top_x_candidate) <= 1e8:
                prev_right_top_x = _smooth_x(prev_right_top_x, right_top_x_candidate)
            if np.isfinite(right_bottom_x_candidate) and abs(right_bottom_x_candidate) <= 1e8:
                prev_right_bottom_x = _smooth_x(prev_right_bottom_x, right_bottom_x_candidate)

    if prev_left_top_x is None:
        prev_left_top_x = int(w * 0.35)
    if prev_left_bottom_x is None:
        prev_left_bottom_x = int(w * 0.20)
    if prev_right_top_x is None:
        prev_right_top_x = int(w * 0.65)
    if prev_right_bottom_x is None:
        prev_right_bottom_x = int(w * 0.80)

    prev_left_top_x = int(np.clip(prev_left_top_x, 0, w - 1))
    prev_left_bottom_x = int(np.clip(prev_left_bottom_x, 0, w - 1))
    prev_right_top_x = int(np.clip(prev_right_top_x, 0, w - 1))
    prev_right_bottom_x = int(np.clip(prev_right_bottom_x, 0, w - 1))

    left_top = (prev_left_top_x, left_top_y)
    left_bottom = (prev_left_bottom_x, left_bottom_y)
    right_top = (prev_right_top_x, right_top_y)
    right_bottom = (prev_right_bottom_x, right_bottom_y)

    frame10 = cv2.cvtColor(frame9, cv2.COLOR_GRAY2BGR)
    cv2.line(frame10, left_top, left_bottom, (200, 0, 0), 5)
    cv2.line(frame10, right_top, right_bottom, (100, 0, 0), 5)
    cv2.line(frame10, (mid_x, 0), (mid_x, h - 1), (255, 0, 0), 1)

    left_line_topdown = np.zeros((h, w), dtype=np.uint8)
    right_line_topdown = np.zeros((h, w), dtype=np.uint8)
    cv2.line(left_line_topdown, left_top, left_bottom, 255, 100)
    cv2.line(right_line_topdown, right_top, right_bottom, 255, line_thickness)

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
    frame_duration = current_time - previous_time
    previous_time = current_time
    if frame_duration > 0:
        instant_fps = 1.0 / frame_duration
        if smoothed_fps == 0.0:
            smoothed_fps = instant_fps
        else:
            smoothed_fps = 0.9 * smoothed_fps + 0.1 * instant_fps

    cv2.putText(
        frame11,
        f"FPS: {smoothed_fps:.1f}",
        (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )

    # cv2.imshow("Exercise 1 - Original", frame)
    # cv2.imshow("Exercise 2 - Resized", frame2)
    # cv2.imshow("Exercise 3 - Grayscale", frame3)
    # cv2.imshow("Exercise 4 - Trapezoid", frame4)
    # cv2.imshow("Exercise 5 - Stretched", frame5)
    cv2.imshow("Exercise 6 - Blur", frame6)
    cv2.imshow("Exercise 7 - Sobel", frame7)
    cv2.imshow("Exercise 8 - Binarized", frame8)
    cv2.imshow("Exercise 10 - Lane Lines", frame10)
    cv2.imshow("Exercise 11 - Final", frame11)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cam.release()
cv2.destroyAllWindows()
