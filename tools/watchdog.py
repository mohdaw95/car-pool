#!/usr/bin/env python3
"""watchdog.py: WhatsApp warning when the car pool stops getting updates.

Run hourly by .github/workflows/pool-watchdog.yml (12:45-23:45 Doha), so it keeps
working when the Mac that runs the monitor is off, asleep or stuck.

Every hourly monitor run ends with `pool.py ping`, which writes the run time to
status.json. If the last check-in is more than STALE_HOURS old (default 3), this
sends one WhatsApp warning, then at most one reminder a day while it stays stale,
and a short "updating again" message once check-ins come back. Until the monitor
has pinged once, the time in cars.json is used instead.

The warning state is kept in watchdog.json; the workflow commits it.
Messages go through CallMeBot, with the repository secrets CALLMEBOT_APIKEY and
CALLMEBOT_PHONE (the same key the Mac's send script uses; phone like +974...).
The repo and its Action logs are public: never print the phone, the key or the
CallMeBot reply.

Local test:  DRY_RUN=1 NOW="2026-12-16 15:00" POOL_DIR=<dir> python3 tools/watchdog.py
"""
import datetime, json, os, sys, urllib.parse, urllib.request

ROOT = os.environ.get("POOL_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOHA = datetime.timezone(datetime.timedelta(hours=3))
STALE_HOURS = float(os.environ.get("STALE_HOURS") or 3)
FMT = "%Y-%m-%d %H:%M"


def load(name):
    try:
        with open(os.path.join(ROOT, name)) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(name, data):
    with open(os.path.join(ROOT, name), "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def parse(t):
    return datetime.datetime.strptime(t, FMT).replace(tzinfo=DOHA)


def short(d):
    return f"{d.day} {d:%b %H:%M}"


def span(hours):
    return f"{hours:.0f} h" if hours < 48 else f"{hours / 24:.0f} days"


def send(text):
    """True = sent, None = not configured, False = failed."""
    if os.environ.get("DRY_RUN"):
        print("DRY RUN, would send:", text)
        return True
    key, phone = os.environ.get("CALLMEBOT_APIKEY"), os.environ.get("CALLMEBOT_PHONE")
    if not key or not phone:
        print("::warning::Not sent: add the CALLMEBOT_APIKEY and CALLMEBOT_PHONE secrets to the repository.")
        return None
    url = "https://api.callmebot.com/whatsapp.php?" + urllib.parse.urlencode(
        {"phone": phone, "text": text, "apikey": key})
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            code, body = r.status, r.read().decode("utf-8", "replace").lower()
    except Exception as e:
        print(f"::error::WhatsApp not sent: {type(e).__name__}")
        return False
    if code != 200 or "paused" in body or "invalid" in body:
        print(f"::error::WhatsApp not sent: CallMeBot answered HTTP {code}"
              + (" (account paused: resume it from WhatsApp)" if "paused" in body else ""))
        return False
    print("WhatsApp sent:", text)
    return True


def main():
    now = parse(os.environ["NOW"]) if os.environ.get("NOW") else datetime.datetime.now(DOHA)
    if os.environ.get("TEST") == "true":
        sys.exit(0 if send("🧪 Car pool watchdog test: WhatsApp warnings work.") else 1)

    last = load("status.json").get("last_run") or load("cars.json").get("updated_at")
    if not last:
        print("::warning::No status.json or cars.json time to check.")
        return
    last_t = parse(last)
    age = (now - last_t).total_seconds() / 3600
    state = load("watchdog.json")
    alerted = state.get("alerted_at")
    print(f"Last monitor check-in {last} Doha, {age:.1f} h ago (limit {STALE_HOURS:g} h). Warned: {alerted or 'no'}")

    if age > STALE_HOURS:
        if alerted and parse(alerted).date() == now.date():
            print("Already warned today.")
            return
        ok = send(f"⚠️ Car pool: no update from the car monitor for {span(age)} "
                  f"(last {short(last_t)}). Check the hourly monitor on the Mac.")
        if ok:
            save("watchdog.json", {"alerted_at": now.strftime(FMT), "last_seen": last})
    elif alerted:
        ok = send(f"✅ Car pool updating again (car monitor ran {short(last_t)}).")
        if ok:
            save("watchdog.json", {"alerted_at": None})
    else:
        return
    if ok is False:
        sys.exit(1)


if __name__ == "__main__":
    main()
