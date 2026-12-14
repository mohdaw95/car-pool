# Car pool

A private list of the used cars the hourly car monitor found. Hosted on GitHub Pages; the data file `cars.json` is encrypted with a PIN, so the public repo shows nothing readable.

- **Open it:** https://mohdaw95.github.io/car-pool/ — enter the PIN once per device. Add it to the phone's home screen (Safari: Share → Add to Home Screen).
- **Save changes from the page** (bought, last price, sent to): paste a fine-grained GitHub token once (⚙ button). Create it at GitHub → Settings → Developer settings → Fine-grained tokens: repository access *only car-pool*, permission *Contents: Read and write*. The token stays in that browser only.
- **The Mac monitor writes new cars** with `tools/pool.py` (see the header of that file). Every write is a commit on `main`; the page re-reads the file every minute.

Files: `index.html` (the page), `cars.json` (encrypted pool), `tools/pool.py` (Mac helper), `manifest.json` + icons (home-screen app).
