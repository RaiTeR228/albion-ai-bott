# python start.py --model runs\train\albion_yolo9\weights\best.pt  --cam 0 --conf 0.35 --imgsz 960 --show-fps
import argparse
import time
import sys
from typing import Optional, Tuple

import cv2
import numpy as np
from ultralytics import YOLO


def parse_args():
    ap = argparse.ArgumentParser(
        description="Real-time YOLO detection from OBS Virtual Camera (or any webcam)."
    )
    ap.add_argument("--model", type=str, required=True,
                    help="Path to YOLO model (.pt), e.g. best.pt")
    ap.add_argument("--cam", type=str, default="0",
                    help="Camera source. Use integer index like '0'/'1' or a video device path (Linux: /dev/video2). "
                         "Default: 0")
    ap.add_argument("--conf", type=float, default=0.35, help="Confidence threshold")
    ap.add_argument("--imgsz", type=int, default=960, help="Inference image size (square)")
    ap.add_argument("--device", type=str, default="", help="Torch device: '', 'cpu', '0' (GPU 0), etc.")
    ap.add_argument("--classes", type=str, default="",
                    help="Filter classes by names or ids, comma-separated. Example: 'resource,mob' or '0,2'")
    ap.add_argument("--show-fps", action="store_true", help="Draw FPS counter")
    ap.add_argument("--names", action="store_true", help="Print class names from the model and exit")
    return ap.parse_args()


def parse_cam_arg(cam_arg: str):
    # If it's an int string -> return index, else return path/url
    try:
        return int(cam_arg)
    except ValueError:
        return cam_arg


def build_class_filter(arg: str, model_names: dict):
    if not arg:
        return None
    parts = [p.strip() for p in arg.split(",") if p.strip()]
    ids = []
    for p in parts:
        if p.isdigit():
            ids.append(int(p))
        else:
            # map name -> id
            inv = {v: k for k, v in model_names.items()}
            if p in inv:
                ids.append(inv[p])
            else:
                print(f"[WARN] class name '{p}' not found in model names.")
    return sorted(set(ids))


def open_capture(src) -> Tuple[cv2.VideoCapture, Optional[str]]:
    # Try DirectShow on Windows for reliable webcam opening
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else 0
    cap = cv2.VideoCapture(src, backend)
    if not cap or not cap.isOpened():
        # second try without backend hint
        cap = cv2.VideoCapture(src)
    ok = cap.isOpened()
    return cap, None if ok else "Failed to open camera source"


def draw_fps(img, fps: float):
    text = f"FPS: {fps:.1f}"
    cv2.rectangle(img, (8, 8), (140, 38), (0, 0, 0), -1)
    cv2.putText(img, text, (14, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)


def main():
    args = parse_args()

    # Load model
    model = YOLO(args.model)

    if args.names:
        print("== Model classes ==")
        for k, v in model.names.items():
            print(f"{k}: {v}")
        return

    class_filter = build_class_filter(args.classes, model.names)

    # Open camera
    src = parse_cam_arg(args.cam)
    cap, err = open_capture(src)
    if err:
        print(f"[ERROR] {err}. Try another --cam index or device path.")
        sys.exit(1)

    # Optional: set a reasonable frame size (depends on virtual cam output)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    prev_t = time.time()
    fps = 0.0
    smooth = 0.9  # FPS EMA smoothing

    print("[INFO] Press 'q' to quit, 'p' to pause/resume.")
    paused = False

    while True:
        if not paused:
            ret, frame = cap.read()
            if not ret:
                print("[WARN] Empty frame. Reconnecting...")
                time.sleep(0.1)
                continue

            # Inference
            results = model.predict(
                frame,
                conf=args.conf,
                imgsz=args.imgsz,
                device=args.device if args.device else None,
                classes=class_filter
            )

            # Render annotated frame (Ultralytics has built-in plotting)
            annotated = results[0].plot()

            # FPS
            now = time.time()
            inst = 1.0 / max(1e-6, (now - prev_t))
            prev_t = now
            fps = fps * smooth + inst * (1 - smooth)

            if args.show_fps:
                draw_fps(annotated, fps)

            cv2.imshow("Albion YOLO (OBS Virtual Cam)", annotated)
        else:
            # still need to poll imshow for window events
            cv2.imshow("Albion YOLO (OBS Virtual Cam)", np.zeros((200, 600, 3), dtype=np.uint8))

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('p'):
            paused = not paused

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main() 