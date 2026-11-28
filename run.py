"""One command to start C9 Scout: builds what is missing, then opens the app in your browser.

Usage: python run.py [--rebuild-db] [--port 8000]
"""
import os, subprocess, sys, threading, time, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)


def step(msg, cmd):
    print(f"\n== {msg}")
    subprocess.run([sys.executable, *cmd], check=True)


def main():
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8000
    if not os.path.exists(os.path.join("derived", "rounds.parquet")):
        step("Extracting the GRID data (first run only, ~15 min)", ["pipeline/extract.py"])
    if "--rebuild-db" in sys.argv or not os.path.exists(os.path.join("derived", "c9scout.duckdb")):
        step("Building the database", ["pipeline/build_db.py"])
    if not os.path.exists(os.path.join("web", "dist", "index.html")):
        print("\nweb/dist is missing: run `npm install && npm run build` in web/ first.")
        sys.exit(1)
    url = f"http://127.0.0.1:{port}"
    threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    print(f"\n== C9 Scout running at {url}  (Ctrl+C to stop)")
    import uvicorn
    uvicorn.run("app.api:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
