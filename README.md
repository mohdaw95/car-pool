# Car pool

A private list of the used cars the hourly car monitor found. Hosted on GitHub Pages; the data file `cars.json` is encrypted with a PIN, so the public repo shows nothing readable.

- **Open it:** https://mohdaw95.github.io/car-pool/ — enter the PIN once per device. Add it to the phone's home screen (Safari: Share → Add to Home Screen).
- **Save changes from the page** (bought, last price, sent to): paste a fine-grained GitHub token once (⚙ button). Create it at GitHub → Settings → Developer settings → Fine-grained tokens: repository access *only car-pool*, permission *Contents: Read and write*. The token stays in that browser only.
- **The Mac monitor writes new cars** with `tools/pool.py` (see the header of that file). Every write is a commit on `main`; the page re-reads the file every minute.
- **WhatsApp warning when the pool stops updating.** Each hourly monitor run ends with `pool.py ping`, which writes the run time to `status.json`. The *Pool watchdog* GitHub Action checks it every hour from 12:45 to 23:45 Doha. When there has been no check-in for 3 hours, it sends one WhatsApp warning, then at most one reminder a day, and an "updating again" message once check-ins resume. It runs on GitHub, so it still warns when the Mac is off or stuck. It needs two repository secrets (Settings → Secrets and variables → Actions): `CALLMEBOT_APIKEY` (the Mac's CallMeBot key) and `CALLMEBOT_PHONE` (e.g. `+974…`). To test, open Actions → Pool watchdog → Run workflow and tick *Send a test WhatsApp message*.

Files: `index.html` (the page), `cars.json` (encrypted pool), `status.json` (time of the last monitor run, plain text), `watchdog.json` (warning state), `tools/pool.py` (Mac helper), `tools/watchdog.py` + `.github/workflows/pool-watchdog.yml` (WhatsApp watchdog), `manifest.json` + icons (home-screen app).
