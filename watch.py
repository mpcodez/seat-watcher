import os, re, time, requests
from bs4 import BeautifulSoup

COURSE, PROF, TERM = "CMSC330", "Anwar", "202701"
TG_TOKEN = os.environ.get("TG_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")
DRY_RUN = not (TG_TOKEN and TG_CHAT_ID)
RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "0"))   # 0 = run forever
START = time.time()
URL = f"https://app.testudo.umd.edu/soc/{TERM}/CMSC/{COURSE}"
HEADERS = {"User-Agent": "Mozilla/5.0"}

def check():
    soup = BeautifulSoup(requests.get(URL, timeout=15, headers=HEADERS).text, "html.parser")
    out = {}
    for sec in soup.select(".section"):
        text = sec.get_text(" ", strip=True)
        if PROF.lower() not in text.lower():
            continue
        sid = sec.select_one(".section-id").get_text(strip=True)
        m = re.search(r"Open:\s*(\d+)", text)
        d = re.search(r"(F\s+\d+:\d+\w+\s*-\s*\d+:\d+\w+)", text)
        if m:
            out[sid] = (int(m.group(1)), d.group(1) if d else "")
    return out

def notify(msg, silent=False):
    if DRY_RUN:
        print("WOULD NOTIFY:", msg, flush=True)
        return
    r = requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        data={"chat_id": TG_CHAT_ID, "text": msg, "disable_notification": silent},
        timeout=15,
    )
    r.raise_for_status()   # a failed send raises, so the alert retries next loop

notified = set()
fails = 0

# Heartbeat: silent message each time a run starts
try:
    notify("Watcher run started", silent=True)
except Exception as e:
    print("heartbeat failed:", e, flush=True)

while not RUN_SECONDS or time.time() - START < RUN_SECONDS:
    try:
        res = check()
        fails = 0
        if not res:
            print("WARNING: parsed 0 sections, Testudo markup may have changed", flush=True)
        for sid, (n, disc) in res.items():
            if n > 0 and sid not in notified:
                notify(f"{COURSE}-{sid} (Mamat) has {n} open seat(s)! Discussion: {disc}. Go to Testudo NOW")
                notified.add(sid)   # only reached if notify succeeded
            elif n == 0:
                notified.discard(sid)
        print(time.strftime("%H:%M:%S"), {k: v[0] for k, v in res.items()}, flush=True)
    except Exception as e:
        fails += 1
        print("error:", e, flush=True)
        if fails == 10:
            try:
                notify("Seat watcher has failed 10 times in a row, check it")
            except Exception as e2:
                print("failure alert also failed:", e2, flush=True)
    time.sleep(60)
