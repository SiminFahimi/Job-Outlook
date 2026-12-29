"""Open the project as a web page that keeps itself up to date.

    python run_app.py                # start the app and open it in the browser
    python run_app.py --no-browser   # start it without opening the browser

When it starts, and then every day while it runs, the app fetches new ads and lets the
model learn from them (see update.py). The page stays usable in the meantime.
Stop it with Ctrl+C. Only this computer can reach the page.
"""
import argparse
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np

from job_outlook import store
from job_outlook.ai import training
from job_outlook.ai.encoder import Encoder
from job_outlook.ai.occupation_model import OccupationModel
from job_outlook.app import page
from job_outlook.app.jobs import JobFinder, to_json
from job_outlook.paths import ROOT

HOST = "127.0.0.1"  # this computer only
MAX_TEXT_LENGTH = 300
HOUR = 3600


class App:
    """The page, the model in use and the state of the update."""

    def __init__(self) -> None:
        self.encoder = Encoder()
        self.lock = threading.Lock()  # the encoder handles one text at a time
        self.message = ""             # what the running update is doing; empty when idle
        self.problem = ""             # why the last update failed; empty when it worked
        self.load()

    def load(self) -> None:
        """Read the newest data and model from disk."""
        connection = store.connect()
        try:
            occupations = page.occupation_table(connection)
            finder = JobFinder(connection, occupations, OccupationModel.load(training.CURRENT))
            data = page.collect_data(connection, occupations, finder.forecast_info)
        finally:
            connection.close()
        html = page.render(data)
        page.PAGE.parent.mkdir(exist_ok=True)
        page.PAGE.write_text(html, encoding="utf-8")
        # Replace everything in one step, so no request sees a mix of old and new.
        self.current = (finder, html.encode())
        self.version = f"{data['last_day']} {len(training.load_history())}"

    def find(self, text: str) -> dict:
        """The outlook of the job that the text describes."""
        return self.current[0].find(text, self.encode)

    def suggest(self, text: str) -> dict:
        """Matching titles while someone types."""
        return self.current[0].suggest(text, self.encode)

    def encode(self, text: str) -> np.ndarray:
        with self.lock:
            return self.encoder.encode([text])

    def status(self) -> dict[str, str]:
        return {"message": self.message, "problem": self.problem, "version": self.version}

    def update(self) -> None:
        """Run update.py as a separate program, so the page stays fast and safe."""
        self.message = "Looking for new ads"
        process = subprocess.Popen([sys.executable, "update.py"], cwd=ROOT, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        for line in process.stdout:
            if line[:1].isalpha():  # skip the detailed results
                self.message = line.strip()
        if process.wait() == 0:
            self.problem = ""
            self.load()
        else:
            self.problem = "The last update did not finish. The app will try again within an hour."
        self.message = ""

    def keep_updated(self) -> None:
        """Check every hour. update.py stops at once when there is no new day."""
        while True:
            try:
                self.update()
            except Exception as error:  # a failed update must never stop the app
                self.problem = f"The last update failed: {error}"
                self.message = ""
            threading.Event().wait(HOUR)


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    """Create the class that answers the browser's requests."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlsplit(self.path)
            if url.path == "/":
                self.reply(200, "text/html", app.current[1])
            elif url.path == "/status":
                self.reply_json(app.status())
            elif url.path in ("/match", "/suggest"):
                text = parse_qs(url.query).get("text", [""])[0].strip()
                if 0 < len(text) <= MAX_TEXT_LENGTH:
                    answer = app.find if url.path == "/match" else app.suggest
                    self.reply_json(answer(text))
                else:
                    self.reply(400, "text/plain", b"Please send 1 to 300 characters.")
            else:
                self.reply(404, "text/plain", b"Not found")

        def reply_json(self, answer: object) -> None:
            self.reply(200, "application/json", to_json(answer))

        def reply(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            """Do not print every request; the text people type stays out of the terminal."""

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument("--port", type=int, default=8765, help="use another number if 8765 is busy")
    args = parser.parse_args()

    if not training.CURRENT.exists():
        print("First start: collectingظ a year of ads and training the model.\n"
              "This downloads about 1.5 GB and takes roughly half an hour.")
        subprocess.run([sys.executable, "update.py"], cwd=ROOT, check=True)

    print("Loading the language model ...")
    app = App()
    address = f"http://{HOST}:{args.port}"
    try:
        server = ThreadingHTTPServer((HOST, args.port), make_handler(app))
    except OSError:
        sys.exit(f"Port {args.port} is busy. The app may already be running: {address}")
    threading.Thread(target=app.keep_updated, daemon=True).start()

    print(f"Ready: {address}\nPress Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
