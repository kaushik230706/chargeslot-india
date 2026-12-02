"""ChargeSlot India - Flask server.  Run:  python app.py   then open http://127.0.0.1:5000"""
import os, time
from flask import Flask, jsonify, request
from booking import BookingError, Engine

app = Flask(__name__)
SPEED = float(os.environ.get("DEMO_SPEED", "1"))   # 60 = every real second counts as one minute
T0 = time.time()
engine = Engine(clock=lambda: T0 + (time.time() - T0) * SPEED, speed=SPEED)


def run(fn):
    try:
        fn(request.get_json(force=True))
        return jsonify(ok=True)
    except BookingError as e:
        return jsonify(error=str(e)), 400
    except (KeyError, ValueError, TypeError):
        return jsonify(error="Bad request."), 400


@app.get("/")
def index():
    html = open(os.path.join(app.root_path, "templates", "index.html"), encoding="utf-8").read()
    key = "" if request.args.get("map") == "osm" else os.environ.get("GOOGLE_MAPS_API_KEY", "")
    return html.replace("__GMAPS_KEY__", key)


@app.get("/api/state")
def state():
    a = request.args
    return jsonify(engine.state(a.get("uid", "demo"), float(a.get("lat", 13.0418)), float(a.get("lng", 80.2341))))


@app.post("/api/book")
def book():
    time.sleep(0.8)  # feels like a real gateway round trip
    return run(lambda d: engine.book(d["uid"], int(d["sid"]), d["slot"], float(d["lat"]), float(d["lng"]), d.get("method", ""), d.get("ref", "")))


@app.post("/api/cancel")
def cancel():
    return run(lambda d: engine.cancel(d["uid"]))


@app.post("/api/start")
def start():
    return run(lambda d: engine.start(d["uid"], str(d["code"])))


@app.post("/api/stop")
def stop():
    return run(lambda d: engine.stop(d["uid"]))


if __name__ == "__main__":
    app.run(debug=True)
