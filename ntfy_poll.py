# -*- coding: utf-8 -*-
"""从 ntfy 主题拉 HealthPush 推来的健康数据，存成 jsonl"""
import json
import os
import time
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = open(os.path.join(HERE, "ntfy_topic.txt"), encoding="utf-8").read().strip()
OUT = r"D:\小鱼的办公室\05_生活\健康"
SEEN = os.path.join(OUT, "_ntfy_seen.txt")
os.makedirs(OUT, exist_ok=True)


def load_seen():
    if os.path.exists(SEEN):
        return set(open(SEEN, encoding="utf-8").read().split())
    return set()


def main():
    seen = load_seen()
    while True:
        try:
            req = urllib.request.Request(f"https://ntfy.sh/{TOPIC}/json?poll=1&since=all",
                                         headers={"User-Agent": "dafeiyu-health-poller"})
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8", "ignore")
            for line in text.strip().splitlines():
                try:
                    m = json.loads(line)
                except Exception:
                    continue
                if m.get("event") != "message":
                    continue
                mid = m.get("id")
                if not mid or mid in seen:
                    continue
                seen.add(mid)
                msg = m.get("message", "")
                try:
                    d = json.loads(msg)
                except Exception:
                    d = {"raw": msg[:500]}
                d["_ntfy_id"] = mid
                d["_ntfy_time"] = m.get("time")
                day = datetime.fromtimestamp(m.get("time", time.time())).strftime("%Y-%m-%d")
                with open(os.path.join(OUT, f"health_{day}.jsonl"), "a", encoding="utf-8") as f:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
                print(f"[{datetime.now():%H:%M:%S}] got {str(d)[:200]}", flush=True)
            with open(SEEN, "w", encoding="utf-8") as f:
                f.write("\n".join(sorted(seen)))
        except Exception as e:
            print(f"[{datetime.now():%H:%M:%S}] poll err: {e}", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    main()
