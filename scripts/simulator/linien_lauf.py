"""Rechnet für jede Buslinie aus linien.json die Wegezeiten Bus und Bahn ohne diese Linie.

Je Linie: GTFS ohne die Linie -> MOTIS importieren -> Server (Port 8081) -> zeiten.py --nur-oev --ohne-linie
-> Server beenden -> 60 s Pause. Fertig ist eine Linie, wenn ohne-linie/<route_id>.json existiert; ein
abgebrochener Lauf setzt dort fort (zeiten.py selbst setzt innerhalb einer Linie über seinen Cache fort).
MOTIS und Python laufen mit Priorität „Unter normal“ und höchstens 8 Threads im Server, 2 parallelen Abfragen.

  python scripts/simulator/linien_lauf.py [--bericht <datei.md>] [--nur <route_id>]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

import gtfs_linien
import region

DATEN = HIER.parent.parent / "was-waere-wenn" / region.GEMEINDE_SLUG
CACHE = HIER / ".cache"
MOTIS = CACHE / "motis"
OEV = MOTIS / "oev"            # config.yml (OSM + Ausschnitt) liegt hier
AUSSCHNITT = CACHE / "gtfs" / "ausschnitt.zip"
LOGS = CACHE / "logs"
PORT = 8081
PAUSE_S = 60
NIEDRIG = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(text: str, bericht: Path | None) -> None:
    zeile = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    print(zeile, flush=True)
    with open(LOGS / "linien-lauf.log", "a", encoding="utf-8") as f:
        f.write(zeile + "\n")
    if bericht:
        with open(bericht, "a", encoding="utf-8") as f:
            f.write(f"- {zeile}\n")


def warte_auf_server(url: str, proc: subprocess.Popen, sekunden: int = 120) -> None:
    ende = time.time() + sekunden
    while time.time() < ende:
        if proc.poll() is not None:
            raise RuntimeError(f"MOTIS-Server beendet sich mit Code {proc.returncode}")
        try:
            urllib.request.urlopen(url + "/api/v1/health", timeout=3).read()
            return
        except Exception as e:
            if getattr(e, "code", None) in (400, 404, 405):  # antwortet, nur ohne diese Adresse
                return
            time.sleep(1)
    raise RuntimeError("MOTIS-Server startet nicht")


def eine_linie(linie: dict, bericht: Path | None) -> None:
    rid = linie["route_id"]
    ziel = DATEN / "ohne-linie" / f"{rid}.json"
    gtfs = CACHE / "gtfs" / f"ohne-{rid}.zip"
    config = OEV / f"config-{rid}.yml"
    daten = OEV / "data-ohne"
    t0 = time.time()
    gtfs_linien.gtfs_ohne_linie(AUSSCHNITT, linie["gtfs_ids"], gtfs)
    text = (OEV / "config.yml").read_text(encoding="utf-8")
    assert "../../gtfs/ausschnitt.zip" in text
    text = text.replace("../../gtfs/ausschnitt.zip", f"../../gtfs/ohne-{rid}.zip").replace("port: 8080", f"port: {PORT}")
    config.write_text(text, encoding="utf-8")
    shutil.rmtree(daten, ignore_errors=True)
    with open(LOGS / f"linie-{rid}-import.log", "wb") as f:
        subprocess.run([str(MOTIS / "bin" / "motis.exe"), "import", "-c", config.name, "-d", daten.name],
                       cwd=OEV, stdout=f, stderr=subprocess.STDOUT, creationflags=NIEDRIG, check=True)
    time.sleep(2)
    server = None
    try:
        with open(LOGS / f"linie-{rid}-server.log", "wb") as f:
            server = subprocess.Popen([str(MOTIS / "bin" / "motis.exe"), "server", "-d", daten.name],
                                      cwd=OEV, stdout=f, stderr=subprocess.STDOUT, creationflags=NIEDRIG)
            url = f"http://127.0.0.1:{PORT}"
            warte_auf_server(url, server)
            time.sleep(2)
            env = dict(os.environ, MOTIS_URL=url)
            with open(LOGS / f"linie-{rid}-zeiten.log", "wb") as lf:
                subprocess.run([sys.executable, str(HIER / "zeiten.py"), "--nur-oev", "--ohne-linie", rid,
                                "--parallel", "2"], env=env, stdout=lf, stderr=subprocess.STDOUT,
                               creationflags=NIEDRIG, check=True)
    finally:
        if server is not None and server.poll() is None:
            server.terminate()  # nur den selbst gestarteten Server, über sein Popen-Objekt
            try:
                server.wait(30)
            except subprocess.TimeoutExpired:
                server.kill()
    shutil.rmtree(daten, ignore_errors=True)
    gtfs.unlink(missing_ok=True)
    config.unlink(missing_ok=True)
    if not ziel.exists():
        raise RuntimeError(f"{ziel} wurde nicht geschrieben")
    log(f"Linie {linie['kurzname']} ({rid}) fertig in {time.time() - t0:.0f} s, Datei {ziel.stat().st_size / 1e3:.0f} kB", bericht)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bericht", type=Path, help="Markdown-Datei, an die jede fertige Linie angehängt wird")
    ap.add_argument("--nur", help="nur diese route_id aus linien.json")
    args = ap.parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)
    linien = json.loads((DATEN / "linien.json").read_text(encoding="utf-8"))
    for n, linie in enumerate(linien):
        if args.nur and linie["route_id"] != args.nur:
            continue
        if (DATEN / "ohne-linie" / f"{linie['route_id']}.json").exists():
            continue
        log(f"Linie {linie['kurzname']} ({linie['route_id']}) beginnt", args.bericht)
        eine_linie(linie, args.bericht)
        time.sleep(PAUSE_S)
    log("alle Linien fertig", args.bericht)
    return 0


if __name__ == "__main__":
    sys.exit(main())
