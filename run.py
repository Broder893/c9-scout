"""One command to start C9 Scout: installs what is missing, builds what is missing, then opens the app.

Usage: python run.py [--rebuild-db] [--port 8000]

First run: installs the Python requirements if needed, extracts the GRID data (~15-20 min) and builds the
database. Later runs start in seconds; the database is rebuilt by itself when zones or build_db.py change.
"""
import glob, importlib.util, os, subprocess, sys, threading, time, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
MODULES = ["zstandard", "pandas", "pyarrow", "matplotlib", "numpy", "duckdb", "fastapi", "uvicorn", "yaml"]
DB = os.path.join("derived", "c9scout.duckdb")


def step(msg, cmd):
    print(f"\n== {msg}", flush=True)
    subprocess.run([sys.executable, *cmd], check=True)


def ensure_requirements():
    missing = [m for m in MODULES if importlib.util.find_spec(m) is None]
    if not missing:
        return
    print(f"\n== Installing missing Python packages ({', '.join(missing)})", flush=True)
    done = subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    if done.returncode != 0:
        sys.exit("Could not install the requirements. Run `pip install -r requirements.txt` and try again.")


def data_dir():
    return os.environ.get("STL_DATA_DIR", os.path.join("..", "stl-hackathon-2026-grid-starter"))


def db_is_stale():
    """True when zones or the database builder changed after the database was built."""
    if not os.path.exists(DB):
        return True
    built = os.path.getmtime(DB)
    sources = glob.glob(os.path.join("zones", "*.json")) + [os.path.join("pipeline", "build_db.py")]
    return any(os.path.getmtime(s) > built for s in sources)


def main():
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8000
    ensure_requirements()
    if not os.path.exists(os.path.join("derived", "rounds.parquet")):
        if not os.path.exists(os.path.join(data_dir(), "val", "series.csv")):
            sys.exit(f"GRID data not found in {os.path.abspath(data_dir())}.\nClone it next to this folder:\n"
                     "  git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter "
                     "../stl-hackathon-2026-grid-starter\nor set STL_DATA_DIR to its path.")
        step("Extracting the GRID data (first run only, ~15-20 min)", ["pipeline/extract.py"])
    if "--rebuild-db" in sys.argv or db_is_stale():
        step("Building the database", ["pipeline/build_db.py"])
    if not os.path.exists(os.path.join("web", "dist", "index.html")):
        sys.exit("web/dist is missing: run `npm install && npm run build` in web/ first.")
    url = f"http://127.0.0.1:{port}"
    threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    print(f"\n== C9 Scout running at {url}  (Ctrl+C to stop)", flush=True)
    import uvicorn
    uvicorn.run("app.api:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
