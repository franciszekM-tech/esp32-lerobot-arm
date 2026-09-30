import torch, serial, cv2, time, numpy as np
from lerobot.policies.act.modeling_act import ACTPolicy
from lerobot.policies.factory import make_pre_post_processors

CKPT = "wyniki/act_160ep/checkpoints/050000/pretrained_model"
PORT = "COM3"
OUT_W, OUT_H = 320, 240
FPS = 30
HOME = [90.0, 90.0, 90.0, 90.0, 90.0]
KROK_POWROTU = 1.5

policy = ACTPolicy.from_pretrained(CKPT)
policy.to("cuda")
policy.eval()

preprocess, postprocess = make_pre_post_processors(
    policy.config,
    pretrained_path=CKPT,
    preprocessor_overrides={"device_processor": {"device": "cuda"}},
)

ser = serial.Serial(PORT, 115200, timeout=1)
time.sleep(2)
ser.reset_input_buffer()

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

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
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 140, 255), 3)
            cv2.imshow("polityka", fr)
            cv2.waitKey(1)
        if not ruch:
            break
        time.sleep(1.0 / FPS)
    ser.write(b"MODE:MANUAL\n")

angles = None
auto = False
next_tick = 0.0

print("A - sterowanie modelem")
print("M - joysticki")
print("R - powrot do pozycji startowej")
print("Q - wyjscie")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    angles = czytaj_katy(angles)

    now = time.time()
    if auto and angles and now >= next_tick:
        img = cv2.resize(frame, (OUT_W, OUT_H))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_t = torch.from_numpy(img).permute(2, 0, 1).float().div(255)
        st_t = torch.tensor(angles, dtype=torch.float32)

        obs = {
            "observation.images.top": img_t,
            "observation.state": st_t,
        }

        with torch.inference_mode():
            batch = preprocess(obs)
            akcja = policy.select_action(batch)
            akcja = postprocess(akcja)

        wyslij(akcja.squeeze(0).cpu().numpy())
        next_tick = now + 1.0 / FPS

    view = frame.copy()
    stan_txt = " ".join(f"{x:6.1f}" for x in angles) if angles else "---"
    cv2.putText(view, stan_txt, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
    cv2.putText(view, "AUTO" if auto else "MANUAL", (10, 700),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                (0, 0, 255) if auto else (0, 200, 0), 3)
    cv2.imshow("polityka", view)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("a"):
        policy.reset()
        ser.write(b"MODE:AUTO\n")
        auto = True
        print("AUTO")
    elif key == ord("m"):
        ser.write(b"MODE:MANUAL\n")
        auto = False
        print("MANUAL")
    elif key == ord("r"):
        auto = False
        powrot(angles)
        angles = czytaj_katy(angles)
        print("pozycja startowa")
    elif key == ord("q"):
        ser.write(b"MODE:MANUAL\n")
        break

cap.release()
cv2.destroyAllWindows()
ser.close()