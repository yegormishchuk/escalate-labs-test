import csv
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def write_inputs(root, a="", b="", orders=None):
    (root / "broker_a.csv").write_text("Date,Symbol,Side,Quantity,Price,Commission\n" + a, encoding="utf-8")
    (root / "broker_b.csv").write_text("Trade Date;Instrument;Direction;Quantity;Price;Currency;Fee\n" + b, encoding="utf-8")
    (root / "broker_c.json").write_text(json.dumps({"orders": orders or []}), encoding="utf-8")


@contextmanager
def fx_server(payload=None, status=200):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            body = payload(self.path) if callable(payload) else payload
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def run_cli(root, url):
    return subprocess.run([sys.executable, "-m", "ledger", "--input", str(root),
                           "--out", str(root / "output"), "--fx-url", url],
                          capture_output=True, text=True, timeout=15)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class CliTests(unittest.TestCase):
    def test_fractional_timestamps_do_not_create_false_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_inputs(root, orders=[{"symbol": "AAPL", "side": "BUY", "currency": "USD", "fills": [
                {"executed_at": "2026-04-01T00:00:00.100Z", "quantity": "1", "price": "10"},
                {"executed_at": "2026-04-01T00:00:01.900Z", "quantity": "1", "price": "10"},
            ]}])
            process = run_cli(root, "http://127.0.0.1:1")
            self.assertEqual(process.returncode, 0, process.stderr)
            ledger = read_csv(root / "output/ledger.csv")
            self.assertEqual([r["executed_at_utc"] for r in ledger], ["2026-04-01T00:00:00Z", "2026-04-01T00:00:01Z"])
            self.assertEqual(read_csv(root / "output/anomalies.csv"), [])

    def test_fetches_earlier_anchor_when_no_rate_exists_in_range(self):
        def response(path):
            if ".." in urlsplit(path).path:
                return {"base": "EUR", "rates": {}}
            return {"base": "EUR", "date": "2026-03-15", "rates": {"USD": 1.2}}

        with tempfile.TemporaryDirectory() as folder, fx_server(response) as (url, requests):
            root = Path(folder)
            write_inputs(root, b="01.04.2026;SAP.DE;Buy;1;10;EUR;0\n")
            process = run_cli(root, url)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(read_csv(root / "output/ledger.csv")[0]["fx_date"], "2026-03-15")
            self.assertEqual(len(requests), 2)

    def test_incomplete_fx_response_is_a_clean_fatal_error(self):
        with tempfile.TemporaryDirectory() as folder, fx_server({"base": "EUR", "rates": {}}) as (url, _):
            root = Path(folder)
            write_inputs(root, b="01.04.2026;SAP.DE;Buy;1;10;EUR;0\n")
            process = run_cli(root, url)
            self.assertNotEqual(process.returncode, 0)
            self.assertNotIn("Traceback", process.stderr)
            self.assertFalse((root / "output").exists())

    def test_usd_only_needs_no_http_and_preserves_fractional_quantities(self):
        with tempfile.TemporaryDirectory() as folder, fx_server(status=503) as (url, requests):
            root = Path(folder)
            write_inputs(root, a="04/01/2026,AAPL,BUY,0.004,1.23445,1.245\n")
            process = run_cli(root, url)
            self.assertEqual(process.returncode, 0, process.stderr)
            ledger = read_csv(root / "output/ledger.csv")
            self.assertEqual(ledger[0]["price_usd"], "1.2345")
            pnl = read_csv(root / "output/pnl.csv")[0]
            self.assertEqual((pnl["open_quantity"], pnl["realized_pnl_usd"], pnl["fees_usd"]), ("0.004", "-1.25", "1.25"))
            self.assertEqual(requests, [])

    def test_fifo_uses_unrounded_prices_and_cross_currency_fx(self):
        with tempfile.TemporaryDirectory() as folder, fx_server({
            "base": "EUR", "rates": {"2026-04-01": {"USD": 1.000005, "PLN": 4}},
        }) as (url, _):
            root = Path(folder)
            write_inputs(root, b="01.04.2026;SAP.DE;Buy;100000;4;PLN;0\n", orders=[{
                "symbol": "SAP", "side": "SELL", "currency": "USD", "fills": [{
                    "executed_at": "2026-04-02T00:00:00Z", "quantity": "100000", "price": "1.001", "fee": "0",
                }],
            }])
            process = run_cli(root, url)
            self.assertEqual(process.returncode, 0, process.stderr)
            ledger = read_csv(root / "output/ledger.csv")
            self.assertEqual((ledger[0]["price_usd"], ledger[0]["fx_rate"]), ("1.0000", "0.250001"))
            self.assertEqual(read_csv(root / "output/pnl.csv")[0]["realized_pnl_usd"], "99.50")

    def test_fx_failure_preserves_previous_reports(self):
        with tempfile.TemporaryDirectory() as folder, fx_server(status=503) as (url, _):
            root = Path(folder)
            write_inputs(root, b="01.04.2026;SAP.DE;Buy;1;10;EUR;0\n")
            out = root / "output"
            out.mkdir()
            for name in ("ledger.csv", "pnl.csv", "anomalies.csv"):
                (out / name).write_bytes(b"previous report\r\n")
            process = run_cli(root, url)
            self.assertNotEqual(process.returncode, 0)
            self.assertIn("503", process.stderr)
            self.assertNotIn("Traceback", process.stderr)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(), b"previous report\r\n")

    def test_fatal_input_errors_preserve_reports_without_fetching_fx(self):
        for problem in ("missing_file", "broken_json", "bad_csv"):
            with self.subTest(problem=problem), tempfile.TemporaryDirectory() as folder, fx_server() as (url, requests):
                root = Path(folder)
                write_inputs(root)
                if problem == "missing_file":
                    (root / "broker_a.csv").unlink()
                elif problem == "broken_json":
                    (root / "broker_c.json").write_text('{"orders": [', encoding="utf-8")
                else:
                    (root / "broker_a.csv").write_text('wrong,header\n', encoding="utf-8")
                out = root / "output"
                out.mkdir()
                (out / "ledger.csv").write_bytes(b"previous")
                process = run_cli(root, url)
                self.assertNotEqual(process.returncode, 0)
                self.assertNotIn("Traceback", process.stderr)
                self.assertEqual((out / "ledger.csv").read_bytes(), b"previous")
                self.assertEqual(requests, [])

    def test_writes_three_reports_using_prior_business_day_and_unrounded_fx(self):
        with tempfile.TemporaryDirectory() as folder, fx_server({
            "base": "EUR", "rates": {"2026-04-02": {"USD": 1.23445}},
        }) as (url, requests):
            root = Path(folder)
            write_inputs(root, b="04.04.2026;SAP.DE;Buy;2;10;EUR;1\n", orders=[{
                "symbol": "SAP", "side": "S", "currency": "USD", "fills": [{
                    "executed_at": "2026-04-07T00:00:00Z", "quantity": "1", "price": "20", "fee": "0.1",
                }],
            }])
            process = run_cli(root, url)
            self.assertEqual(process.returncode, 0, process.stderr)
            ledger = read_csv(root / "output/ledger.csv")
            self.assertEqual((ledger[0]["fx_date"], ledger[0]["fx_rate"], ledger[0]["price_usd"], ledger[0]["fee_usd"]),
                             ("2026-04-02", "1.234450", "12.3445", "1.2345"))
            self.assertEqual((ledger[1]["fx_date"], ledger[1]["fx_rate"]), ("2026-04-07", "1.000000"))
            self.assertEqual(read_csv(root / "output/pnl.csv"), [{
                "ticker": "SAP", "buys": "1", "sells": "1", "quantity_bought": "2", "quantity_sold": "1",
                "realized_pnl_usd": "6.32", "fees_usd": "1.33", "open_quantity": "1",
            }])
            self.assertEqual(read_csv(root / "output/anomalies.csv"), [])
            self.assertLessEqual(len(requests), 10)
            query = parse_qs(urlsplit(requests[0]).query)
            self.assertEqual(query["base"], ["EUR"])


if __name__ == "__main__":
    unittest.main()
