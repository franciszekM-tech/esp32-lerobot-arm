import serial
import cv2
import time
import os
import json
import csv
import shutil

PORT = "COM3"
FPS = 30
DATA_DIR = "dane"
HOME = [90.0, 90.0, 90.0, 90.0, 90.0]
KROK_POWROTU = 1.5

ser = serial.Serial(PORT, 115200, timeout=1)
time.sleep(2)
ser.reset_input_buffer()

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

os.makedirs(DATA_DIR, exist_ok=True)

def next_episode_id():
    existing = [d for d in os.listdir(DATA_DIR) if d.startswith("ep_")]
    nums = [int(d.split("_")[1]) for d in existing if d.split("_")[1].isdigit()]
    return max(nums) + 1 if nums else 0

def wyslij(a):
    ser.write(("A:" + ",".join(f"{v:.1f}" for v in a) + "\n").encode())

def czytaj_katy(stare):
    line = None
    while ser.in_waiting:
        line = ser.readline().decode("utf-8", errors="ignore").strip()
    if line and line.startswith("S:"):
        try:
            return [float(v) for v in line[2:].split(",")]
        except ValueError:
            pass
    return stare

def powrot(biezace):
    if not biezace:
        return
    ser.write(b"MODE:AUTO\n")
    cel = list(biezace)
    while True:
        ruch = False
        for i in range(5):
            d = HOME[i] - cel[i]
            if abs(d) > KROK_POWROTU:
                cel[i] += KROK_POWROTU if d > 0 else -KROK_POWROTU
                ruch = True
            else:
                cel[i] = HOME[i]
        wyslij(cel)
        ret, fr = cap.read()
        if ret:
            cv2.putText(fr, "POWROT DO POZYCJI STARTOWEJ", (10, 700),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 140, 255), 3)
            cv2.imshow("nagrywarka", fr)
            cv2.waitKey(1)
        if not ruch:
            break
        time.sleep(1.0 / FPS)
    ser.write(b"MODE:MANUAL\n")

recording = False
ep_dir = None
csv_file = None
csv_writer = None
frame_idx = 0
angles = None
next_tick = 0.0

print("SPACJA - start/stop nagrywania")
print("R      - powrot do pozycji startowej")
print("X      - odrzuc biezacy epizod")
print("Q      - wyjscie")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    angles = czytaj_katy(angles)

    now = time.time()
    if recording and angles and now >= next_tick:
        cv2.imwrite(os.path.join(ep_dir, "img", f"{frame_idx:05d}.jpg"), frame)
        csv_writer.writerow([frame_idx, round(now - t_start, 4)] + angles)
        frame_idx += 1
        next_tick = now + 1.0 / FPS

    view = frame.copy()
    if angles:
        txt = " ".join(f"{a:6.1f}" for a in angles)
        cv2.putText(view, txt, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

    if recording:
        cv2.circle(view, (1230, 40), 14, (0, 0, 255), -1)
        cv2.putText(view, f"REC ep{ep_num}  klatek: {frame_idx}", (10, 700),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    else:
        cv2.putText(view, "gotowy - R pozycja startowa, SPACJA nagrywanie", (10, 700),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 0), 2)

    cv2.imshow("nagrywarka", view)
    key = cv2.waitKey(1) & 0xFF

    if key == ord(" "):
        if not recording:
            ep_num = next_episode_id()
            ep_dir = os.path.join(DATA_DIR, f"ep_{ep_num:04d}")
            os.makedirs(os.path.join(ep_dir, "img"), exist_ok=True)
            csv_file = open(os.path.join(ep_dir, "stan.csv"), "w", newline="")
            csv_writer = csv.writer(csv_file)
            csv_writer.writerow(["klatka", "czas", "baza", "bark", "lokiec", "nadgarstek", "chwytak"])
            frame_idx = 0
            t_start = time.time()
            next_tick = t_start
            recording = True
            print(f"START epizod {ep_num}")
        else:
            recording = False
            csv_file.close()
            with open(os.path.join(ep_dir, "info.json"), "w") as f:
                json.dump({"klatek": frame_idx, "fps": FPS,
                           "dlugosc_s": round(time.time() - t_start, 2)}, f, indent=2)
            print(f"STOP  epizod {ep_num}: {frame_idx} klatek")

    elif key == ord("r") and not recording:
        powrot(angles)
        angles = czytaj_katy(angles)
        print("pozycja startowa")

    elif key == ord("x") and recording:
        recording = False
        csv_file.close()
        shutil.rmtree(ep_dir)
        print(f"ODRZUCONO epizod {ep_num}")

    elif key == ord("q"):
        if recording:
            csv_file.close()
        break

cap.release()
cv2.destroyAllWindows()
ser.close()