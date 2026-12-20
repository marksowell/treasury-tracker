#!/usr/bin/env python3
"""Small localhost server for Treasury Tracker, including a Treasury XML proxy."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
import json
import os
import re
import ssl
import threading
import time
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlencode

ROOT = Path(__file__).resolve().parent
TREASURY_CURRENT = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/current-month/par-yield-curve/xml/current-month.xml"
TREASURY_MONTHLY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
TREASURY_AUCTIONS = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/treasury_securities_auctions_v2"
TENORS = {
    "1 Mo": "BC_1MONTH", "2 Mo": "BC_2MONTH", "3 Mo": "BC_3MONTH",
    "6 Mo": "BC_6MONTH", "1 Yr": "BC_1YEAR",
}
TLS_CONTEXT = ssl.create_default_context(cafile="/etc/ssl/cert.pem")
cache = {}
cache_lock = threading.Lock()
auction_cache = {"at": 0, "payload": None}
auction_lock = threading.Lock()


def month_key(offset):
    today = date.today()
    index = today.year * 12 + today.month - 1 - offset
    return f"{index // 12:04d}{index % 12 + 1:02d}"


def get_xml(url):
    request = Request(url, headers={"User-Agent": "TreasuryTracker/1.0 (local personal dashboard)", "Accept": "application/xml,text/xml,*/*"})
    with urlopen(request, timeout=15, context=TLS_CONTEXT) as response:
        return response.read()


def local_values(root):
    result = {}
    for element in root.iter():
        result[element.tag.rsplit("}", 1)[-1].split(":")[-1]] = (element.text or "").strip()
    return result


def parse_xml(blob):
    root = ET.fromstring(blob)
    records = []
    for entry in root.iter():
        if entry.tag.rsplit("}", 1)[-1].lower() != "entry":
            continue
        values = local_values(entry)
        raw_date = values.get("NEW_DATE") or values.get("NEW_DATE_VALUE") or values.get("Date") or ""
        match = re.search(r"(\d{4}-\d{2}-\d{2})", raw_date)
        if not match:
            continue
        yields = {}
        for tenor, field in TENORS.items():
            raw = values.get(field, "")
            try:
                yields[tenor] = float(raw)
            except (ValueError, TypeError):
                pass
        if yields:
            records.append({"date": match.group(1), "vals": yields})
    return records


def fetch_yields():
    records = []
    for offset in range(13):
        month = month_key(offset)
        if offset == 0:
            try:
                blob = get_xml(TREASURY_CURRENT)
                part = parse_xml(blob)
            except (URLError, TimeoutError, ET.ParseError):
                part = []
            # The current-month file is preferred; the documented monthly feed
            # is a fallback in case Treasury changes or temporarily removes it.
            if not part:
                url = f"{TREASURY_MONTHLY}?data=daily_treasury_yield_curve&field_tdr_date_value_month={month}"
                part = parse_xml(get_xml(url))
        else:
            url = f"{TREASURY_MONTHLY}?data=daily_treasury_yield_curve&field_tdr_date_value_month={month}"
            part = parse_xml(get_xml(url))
        records.extend(part)
    return {"source": "U.S. Treasury daily par yield curve", "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rows": sorted({row["date"]: row for row in records}.values(), key=lambda row: row["date"])}


def fetch_yields_years(years):
    first_year = date.today().year - years
    requested = range(first_year, date.today().year + 1)

    def fetch_year(year):
        url = f"{TREASURY_MONTHLY}?data=daily_treasury_yield_curve&field_tdr_date_value={year}"
        return parse_xml(get_xml(url))

    with ThreadPoolExecutor(max_workers=4) as executor:
        records = [row for part in executor.map(fetch_year, requested) for row in part]
    return {"source": "U.S. Treasury daily par yield curve", "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rows": sorted({row["date"]: row for row in records}.values(), key=lambda row: row["date"])}


def fetch_auction_dates():
    # Fetch the same public auction history for every user, then match positions
    # in the browser. No portfolio CUSIPs are sent to Treasury or stored here.
    start = f"{date.today().year - 3}-01-01"
    query = urlencode({
        "filter": f"issue_date:gte:{start}",
        "fields": "cusip,issue_date,maturity_date",
        "sort": "-issue_date",
        "page[size]": "10000",
    })
    request = Request(
        f"{TREASURY_AUCTIONS}?{query}",
        headers={"User-Agent": "TreasuryTracker/1.0 (local personal dashboard)", "Accept": "application/json"},
    )
    with urlopen(request, timeout=20, context=TLS_CONTEXT) as response:
        payload = json.loads(response.read())
    records = payload.get("data", [])
    return {"issues": [
        {"cusip": row.get("cusip", ""), "issueDate": row.get("issue_date", ""), "maturityDate": row.get("maturity_date", "")}
        for row in records if row.get("cusip") and row.get("issue_date")
    ]}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/auction-dates":
            with auction_lock:
                if auction_cache["payload"] is not None and time.time() - auction_cache["at"] < 43200:
                    payload = auction_cache["payload"]
                else:
                    try:
                        payload = fetch_auction_dates()
                        if not payload["issues"]:
                            raise ValueError("Treasury returned no auction records")
                        auction_cache.update(at=time.time(), payload=payload)
                    except Exception as error:
                        self.send_error(502, f"Could not load Treasury auction dates: {error}")
                        return
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if route != "/api/yields":
            return super().do_GET()
        try:
            years = int(parse_qs(self.path.partition("?")[2]).get("years", ["1"])[0])
        except ValueError:
            self.send_error(400, "Invalid yield history range")
            return
        if years not in {1, 5, 10}:
            self.send_error(400, "Unsupported yield history range")
            return
        with cache_lock:
            cached = cache.get(years)
            if cached is not None and time.time() - cached["at"] < 600:
                payload = cached["payload"]
            else:
                try:
                    payload = fetch_yields() if years == 1 else fetch_yields_years(years)
                    if not payload["rows"]:
                        raise ValueError("Treasury returned no yield rows")
                    cache[years] = {"at": time.time(), "payload": payload}
                except Exception as error:
                    self.send_error(502, f"Could not load Treasury data: {error}")
                    return
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "4174"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Treasury Tracker running at http://127.0.0.1:{port}")
    server.serve_forever()
