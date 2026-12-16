#!/usr/bin/env python3
"""pool.py — the car-pool file tool for the Mac (used by the hourly used-car monitor).

The pool lives in cars.json in the car-pool GitHub repo, encrypted with a PIN
(PBKDF2-SHA256 -> AES-256-GCM, same format as the web page uses).

Setup once:   pip3 install cryptography
              git clone https://github.com/mohdaw95/car-pool ~/car-pool
              echo <PIN> > ~/.carpool_pin           (the PIN Mohammed was given; or export CARPOOL_PIN=...)

Commands (run from anywhere; the repo path defaults to ~/car-pool, override with CARPOOL_REPO):
  pool.py list                         list cars (id, title, price, status, found_at)
  pool.py export                       print the whole decrypted pool as JSON
  pool.py get <id>                     print one car
  pool.py add  <file.json | ->         upsert cars from a JSON object {id: {...}} or list [{id:..., ...}]
                                       (found_at is set to now if missing; existing fields are merged)
  pool.py set  <id> key=value ...      set fields (numbers/true/false/null/JSON are parsed; "-key" deletes)
  pool.py log  <id> <event> [note]     append to history: price <n>, reply "<text>", sent, contacted <phone>, gone, bought [price]
  pool.py init <plain.json>            create cars.json from a plain {cars:{...}} payload (first time only)
  pool.py ping                         check in: write the run time to status.json (no PIN needed). Run it at the
                                       end of EVERY hourly run, even when nothing new was found; the GitHub
                                       watchdog sends a WhatsApp warning when the check-ins stop.
Every writing command re-reads the latest file (git pull --rebase), writes, commits and pushes.
"""
import base64, json, os, subprocess, sys, datetime, secrets, hashlib

REPO = os.path.expanduser(os.environ.get("CARPOOL_REPO", "~/car-pool"))
FILE = os.path.join(REPO, "cars.json")
STATUS = os.path.join(REPO, "status.json")   # plain text, only the time of the last monitor run
ITER = 200000

def pin():
    p = os.environ.get("CARPOOL_PIN")
    if not p:
        f = os.path.expanduser("~/.carpool_pin")
        if os.path.exists(f): p = open(f).read().strip()
    if not p: sys.exit("No PIN: set CARPOOL_PIN or write it to ~/.carpool_pin")
    return p

def aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM
    except ImportError:
        sys.exit("Missing library. Run:  pip3 install cryptography")

def key(p, salt, iters): return hashlib.pbkdf2_hmac("sha256", p.encode(), salt, iters, 32)

def now(): return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")

def git(*a, check=True):
    return subprocess.run(["git", "-C", REPO, *a], check=check, capture_output=True, text=True)

def read():
    raw = json.load(open(FILE))
    salt = base64.b64decode(raw["salt"]); iv = base64.b64decode(raw["iv"]); ct = base64.b64decode(raw["ct"])
    try:
        pt = aesgcm()(key(pin(), salt, raw.get("iter", ITER))).decrypt(iv, ct, None)
    except Exception:
        sys.exit("Wrong PIN (could not decrypt cars.json)")
    return json.loads(pt), salt, raw.get("iter", ITER)

def write(payload, salt, iters, message):
    payload["updated_at"] = now()
    iv = secrets.token_bytes(12)
    ct = aesgcm()(key(pin(), salt, iters)).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
    raw = {"v": 1, "kdf": "pbkdf2-sha256", "iter": iters, "salt": base64.b64encode(salt).decode(), "iv": base64.b64encode(iv).decode(),
           "ct": base64.b64encode(ct).decode(), "updated_at": payload["updated_at"], "n": len(payload.get("cars", {}))}
    json.dump(raw, open(FILE, "w"), indent=1); open(FILE, "a").write("\n")
    git("add", "cars.json"); git("commit", "-m", message, check=False)
    push(message)

def push(message):
    for attempt in range(3):
        r = git("push", check=False)
        if r.returncode == 0: print("pushed:", message); return
        if git("pull", "--rebase", check=False).returncode: git("rebase", "--abort", check=False)
    sys.exit("push failed:\n" + r.stderr)

def ping():
    pull()
    json.dump({"last_run": now()}, open(STATUS, "w"), indent=1); open(STATUS, "a").write("\n")
    git("add", "status.json"); git("commit", "-m", "Monitor check-in", check=False)
    push("Monitor check-in")

def pull():
    r = git("pull", "--rebase", check=False)
    if r.returncode: print("warning: git pull failed:", r.stderr.strip(), file=sys.stderr)

def parse(v):
    if v == "null": return None
    if v in ("true", "false"): return v == "true"
    try: return json.loads(v)
    except Exception: return v

def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return
    cmd = a[0]
    if cmd == "init":
        plain = json.load(open(a[1])); salt = secrets.token_bytes(16)
        if not os.path.exists(FILE) or input("cars.json exists. Overwrite? (yes/no) ") == "yes":
            write(plain, salt, ITER, "Create car pool"); return
        return
    if cmd == "ping": ping(); return
    pull()
    payload, salt, iters = read(); cars = payload.setdefault("cars", {})
    if cmd == "list":
        for i, c in sorted(cars.items(), key=lambda kv: kv[1].get("found_at", ""), reverse=True):
            print(f"{i:32} {c.get('title','')[:40]:40} {c.get('currency','QAR')} {c.get('price','')!s:>8} {c.get('status','open'):7} found {c.get('found_at','')}")
        print(len(cars), "cars · updated", payload.get("updated_at")); return
    if cmd == "export": print(json.dumps(payload, ensure_ascii=False, indent=1)); return
    if cmd == "get": print(json.dumps(cars.get(a[1]), ensure_ascii=False, indent=1)); return
    if cmd == "add":
        src = sys.stdin if a[1] == "-" else open(a[1]); data = json.load(src)
        items = data.items() if isinstance(data, dict) else [(d.pop("id"), d) for d in data]
        new = []; paused = [m.lower() for m in payload.get("paused_models", [])]
        for i, d in items:
            d = {k: v for k, v in d.items() if k != "id"}
            if i not in cars and any(m in (str(d.get("model", "")) + " " + str(d.get("title", ""))).lower() for m in paused):
                print("skipped (paused model, same rule as the routine):", i, d.get("title")); continue
            if i not in cars: d.setdefault("found_at", now()); d.setdefault("status", "open"); new.append(i)
            cars.setdefault(i, {}).update(d)
        write(payload, salt, iters, f"Add {len(new)} car(s), update {len(list(items)) - len(new) if isinstance(data, dict) else 0}: " + ", ".join(new)[:120]); return
    if cmd == "set":
        c = cars.setdefault(a[1], {})
        for kv in a[2:]:
            if kv.startswith("-"): c.pop(kv[1:], None); continue
            k, v = kv.split("=", 1); c[k] = parse(v)
        write(payload, salt, iters, f"Update {a[1]}: " + " ".join(a[2:])[:100]); return
    if cmd == "log":
        i, ev = a[1], a[2]; c = cars.setdefault(i, {}); t = now(); rest = a[3:]
        if ev == "price":
            c.setdefault("price_history", []).append({"at": t, "price": parse(rest[0]), "currency": c.get("currency", "QAR"), "note": " ".join(rest[1:])}); c["last_price"] = parse(rest[0])
        elif ev == "reply": c["seller_reply"] = " ".join(rest); c["replied_at"] = t
        elif ev == "sent": c["sent_at"] = t
        elif ev == "contacted":
            c["contacted_at"] = t; c["contact_via"] = "WhatsApp"
            if rest: c["seller_phone"] = rest[0]
        elif ev == "gone": c["status"] = "gone"; c["gone_at"] = t
        elif ev == "bought":
            c["status"] = "bought"; c["bought_at"] = t
            if rest: c["bought_price"] = parse(rest[0])
        else: sys.exit("unknown event " + ev)
        write(payload, salt, iters, f"{i}: {ev} {' '.join(rest)[:80]}"); return
    sys.exit("unknown command " + cmd)

if __name__ == "__main__": main(sys.argv[1:])
