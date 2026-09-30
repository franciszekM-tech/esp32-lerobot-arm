import os, csv, cv2, numpy as np
from lerobot.datasets.lerobot_dataset import LeRobotDataset

DATA_DIR = "dane"
REPO_ID = "franc/ramie_klocek"
FPS = 30
OUT_W, OUT_H = 320, 240          # zmniejszamy z 720p - oszczedza VRAM
TASK = "pick up the block and put it in the container"

STAWY = ["baza", "bark", "lokiec", "nadgarstek", "chwytak"]

features = {
    "observation.images.top": {
        "dtype": "video",
        "shape": (OUT_H, OUT_W, 3),
        "names": ["height", "width", "channel"],
    },
    "observation.state": {
        "dtype": "float32",
        "shape": (5,),
        "names": STAWY,
    },
    "action": {
        "dtype": "float32",
        "shape": (5,),
        "names": STAWY,
    },
}

root = os.path.abspath("lerobot_dane")
ds = LeRobotDataset.create(
    repo_id=REPO_ID,
    fps=FPS,
    features=features,
    root=root,
    use_videos=True,
)

epizody = sorted(d for d in os.listdir(DATA_DIR) if d.startswith("ep_"))
print(f"Znaleziono {len(epizody)} epizodow")

for ep in epizody:
    d = os.path.join(DATA_DIR, ep)
    with open(os.path.join(d, "stan.csv")) as f:
        rows = list(csv.reader(f))[1:]

    if len(rows) < 2:
        print(f"  {ep}: za malo klatek, pomijam")
        continue

    katy = [[float(v) for v in r[2:7]] for r in rows]
    n = 0

    for i, r in enumerate(rows):
        sciezka = os.path.join(d, "img", f"{int(r[0]):05d}.jpg")
        img = cv2.imread(sciezka)
        if img is None:
            continue

        img = cv2.resize(img, (OUT_W, OUT_H))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        stan = np.array(katy[i], dtype=np.float32)
        akcja = np.array(katy[min(i + 1, len(katy) - 1)], dtype=np.float32)

        ds.add_frame(
            {
                "observation.images.top": img,
                "observation.state": stan,
                "action": akcja,
                "task": TASK,
            }
        )
        n += 1

    ds.save_episode()
    print(f"  {ep}: {n} klatek")

ds.finalize()
print(f"\nGotowe. Dataset w: {root}")