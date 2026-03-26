from pathlib import Path
import argparse

import cv2

import object_socket


def _resolve_video_path(video_arg: str | None) -> Path:
    if video_arg:
        candidate = Path(video_arg).expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"Video path from --video does not exist: {candidate}")

    script_dir = Path(__file__).resolve().parent
    candidates = [
        script_dir / "data" / "Venice_10.mp4",
        script_dir.parent / "L03-07-LaneAssist" / "Lane_Detection_Test_Video_01.mp4",
        script_dir / "data" / "Lane_Detection_Test_Video_01.mp4",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    checked = "\n".join(str(path) for path in candidates)
    raise FileNotFoundError(f"Could not find an input video. Checked:\n{checked}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read video frames and send them via object_socket.")
    parser.add_argument("--ip", default="127.0.0.1", help="Receiver IP")
    parser.add_argument("--port", type=int, default=5000, help="Receiver port")
    parser.add_argument("--video", default=None, help="Optional absolute or relative path to .mp4")
    args = parser.parse_args()

    video_path = _resolve_video_path(args.video)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open video file: {video_path}")

    sender = object_socket.ObjectSenderSocket(
        args.ip,
        args.port,
        print_when_awaiting_receiver=True,
        print_when_sending_object=False,
    )

    frame_count = 0
    while True:
        ret, frame = cap.read()
        sender.send_object((ret, frame))

        if not ret:
            break

        frame_count += 1

    cap.release()
    sender.close()
    print(f"Sent {frame_count} frames from {video_path}")


if __name__ == "__main__":
    main()
