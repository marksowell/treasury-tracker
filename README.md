# Treasury Tracker

A personal dashboard for U.S. Treasury yield history, Treasury bill positions, and cash availability. The app runs locally in your browser and imports Fidelity position exports from CSV. It has no Fidelity connection.

## Run locally

Requires Python 3. No packages need to be installed.

```sh
python3 server.py
```

### Python linting

Ruff is an optional development tool; it is not needed to run the app. Install it with `python3 -m pip install ruff`, then check the Python server with `ruff check server.py`.

Open <http://127.0.0.1:4174/>. Keep the server running while using the dashboard. It binds to `127.0.0.1` and proxies Treasury yield data so the browser can load the official XML feed despite browser cross-origin restrictions. The default port is `4174`; set the `PORT` environment variable to use another port (for example, `PORT=5000 python3 server.py`).

### Run with Teely

You can use [Teely](https://github.com/marksowell/teely) to start and manage the local app server on your computer. Configure this folder as a Teely project with:

- **Port:** `4174` (or the port you choose)
- **Command:** `PORT=4174 python3 server.py` (replace `4174` with the registered port)
- **Health path:** `/`

Then open the local hostname for the project (for example, `https://treasury-tracker.localhost`). Teely starts and manages the local server; the `PORT` value in the command must match the port registered in Teely. This does not host the app in the cloud. Portfolio data stays in browser storage on your machine.

Alternatively, use Teely's **Add App with AI** on the locally cloned project folder. It can draft the registration from the README and startup details; check that the command's `PORT` and registered port match before saving. A `.env` file is not needed: `server.py` reads `PORT` directly from the process environment.

## Screenshots

The screenshot shows sample holdings with a portfolio value of about **$2.15 million**. Open `http://127.0.0.1:4174/?example=1` to view the same sample dashboard locally. Example mode does not read or change your saved positions, cash, or settings.

<img src="docs/screenshots/dashboard.png" alt="Treasury Tracker full dashboard with sample data" width="1451" height="2165">

## Import Fidelity positions and dates

1. Open Fidelity and go to your investment account.
2. Select **Positions**.
3. In the positions panel, open the **three-dot** menu near the upper right.
4. Choose **Download** and save the positions CSV.
5. In Treasury Tracker, select **Import positions** and choose that CSV.

The app imports Treasury bills and money market cash from the Positions CSV. It skips duplicate bills by CUSIP and maturity. The CSV is read in your browser and is not uploaded to Fidelity or included in this repository.

To add Fidelity trade dates, export Activity & Orders history too:

1. In the same account, select **Activity & Orders**, then **History**.
2. Choose a date range that covers the bill purchases (for example, **Year to date**) and apply it.
3. Use the download icon and choose **Download as CSV**.
4. In Treasury Tracker, select **Import positions** again and choose the History CSV.

The app matches **Symbol**, maturity, and quantity to current positions. It uses Fidelity’s **Run Date** as the trade date and keeps **Settlement Date** as additional detail. When multiple purchase rows match one combined position, it shows a weighted average date. If the quantities do not reconcile, it leaves the existing date unchanged. History exports stay in your browser and are not stored in the repository.

### Try the included sample files

Open `http://127.0.0.1:4174/?import-example=1` to try the import flow in an isolated blank portfolio. This mode does not read or write your saved portfolio. Import [examples/positions.csv](examples/positions.csv) first, then [examples/history.csv](examples/history.csv). The sample data has six bills, $117,250 in cash, and a total value of about **$2.15 million**. The symbols and account values are invented examples.

## Features

- Treasury daily par yield curve history for 1 week, 2 weeks, 1 month, 2 months, 3 months, 6 months, and 1 year.
- A single tenor view and a combined chart for 1, 2, and 3 month, 6 month, and 1 year rates.
- Fidelity Positions CSV import for Treasury bills and cash, plus History CSV matching for acquisition and settlement dates.
- Position details including current value, cost basis, maturity, estimated yield to maturity, and projected redemption.
- A liquidity planner that compares a configurable cash target and deadline with money market cash and upcoming maturities.
- A maturity ladder and portfolio summary.

## Privacy and data

- The app starts with an empty portfolio. Import your own CSV from the dashboard. The optional `?example=1` view uses sample data and does not read or change your saved positions, cash, or settings.
- Positions, cash, and liquidity settings are stored in browser `localStorage` for the current site. They are not sent to Fidelity or written to files by the app.
- The Python server fetches public Treasury yield history and a shared catalog of Treasury auction dates. It does not receive the browser's portfolio data; CUSIP matching happens locally in your browser.
- Keep Fidelity exports, backups, and other account files out of this repository. `.gitignore` excludes common export and local-data file types, but always review `git status` and staged changes before committing.
- Clearing browser site data removes the locally stored portfolio. The app currently has no portfolio backup/export feature.

## Data and estimates

Rates come from the U.S. Treasury's published daily par yield curve. They are end-of-day benchmark rates, not a quote for a particular bill or a guarantee of the yield available in a brokerage account.

Bill yield estimates annualize the cost-to-redemption return over the bill's issue-to-maturity period when an issue date is available. Positions exports may omit purchase dates. Import an Activity & Orders History CSV to use Fidelity trade dates; Treasury issue dates are only a fallback estimate and can differ for secondary-market purchases. Liquidity guidance assumes bills are held to maturity. It is a rule-based planning aid, not personalized financial advice. This app does not connect to a generative AI service.

## Repository files

- `index.html` — dashboard UI, charts, CSV import, and browser-side portfolio storage.
- `server.py` — local static server and Treasury data proxies (Python standard library only).
- `.gitignore` — ignores local exports, environment files, caches, and other private/local artifacts.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
