
import os, re, time, requests
from bs4 import BeautifulSoup

TERM = "202701"

TARGETS = [
    {
        "course": "CMSC330",
        "subject": "CMSC",
        "prof": "Anwar",
        "sections": None,  # Monitor all Anwar sections
        "label": "Anwar Mamat",
    },
    {
        "course": "MATH401",
        "subject": "MATH",
        "prof": "Tamas Darvas",
        "sections": {"0313"},  # Only 11 AM discussion section
        "label": "Tamas Darvas (11 AM discussion)",
    },
]

TG_TOKEN = os.environ.get("TG_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")
DRY_RUN = not (TG_TOKEN and TG_CHAT_ID)

RUN_SECONDS = int(os.environ.get("RUN_SECONDS", "0"))
START = time.time()

HEADERS = {"User-Agent": "Mozilla/5.0"}


def check(target):
    course = target["course"]
    subject = target["subject"]

    url = f"https://app.testudo.umd.edu/soc/{TERM}/{subject}/{course}"

    response = requests.get(url, timeout=15, headers=HEADERS)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    out = {}

    for sec in soup.select(".section"):
        text = sec.get_text(" ", strip=True)

        if target["prof"].lower() not in text.lower():
            continue

        sid_element = sec.select_one(".section-id")
        if not sid_element:
            continue

        sid = sid_element.get_text(strip=True)

        # Restrict to specified sections, if provided
        if target["sections"] and sid not in target["sections"]:
            continue

        m = re.search(r"Open:\s*(\d+)", text)

        d = re.search(
            r"(F\s+\d+:\d+\w+\s*-\s*\d+:\d+\w+)",
            text
        )

        if m:
            out[sid] = (
                int(m.group(1)),
                d.group(1) if d else ""
            )

    return out


def notify(msg, silent=False):
    if DRY_RUN:
        print("WOULD NOTIFY:", msg, flush=True)
        return

    r = requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        data={
            "chat_id": TG_CHAT_ID,
            "text": msg,
            "disable_notification": silent,
        },
        timeout=15,
    )

    r.raise_for_status()


# Track notifications independently for each course/section
notified = set()
fails = 0


while not RUN_SECONDS or time.time() - START < RUN_SECONDS:
    try:
        for target in TARGETS:
            course = target["course"]
            label = target["label"]

            res = check(target)

            if not res:
                print(
                    f"WARNING: No matching sections parsed for {course}",
                    flush=True
                )

            for sid, (n, disc) in res.items():
                key = (course, sid)

                if n > 0 and key not in notified:
                    msg = (
                        f"{course}-{sid} ({label}) has {n} open seat(s)! "
                        f"Discussion: {disc}. Go to Testudo NOW!"
                    )

                    notify(msg)
                    notified.add(key)

                elif n == 0:
                    notified.discard(key)

            print(
                time.strftime("%H:%M:%S"),
                course,
                {k: v[0] for k, v in res.items()},
                flush=True
            )

        fails = 0

    except Exception as e:
        fails += 1
        print("error:", e, flush=True)

        if fails == 10:
            try:
                notify(
                    "Seat watcher has failed 10 times in a row. Check it!"
                )
            except Exception as e2:
                print("failure alert also failed:", e2, flush=True)

    time.sleep(60)
