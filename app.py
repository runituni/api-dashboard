
import json
import urllib.request
import urllib.parse

from flask import Flask, jsonify, request

app = Flask(__name__)

API_URL = "https://adultembed.com/api/database/browse/"


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/")
def home():
    return "NightFlix247 API is running!"


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/public/all")
def public_all():
    try:
        page = request.args.get("page", 1, type=int)
        page = max(1, page)

        params = urllib.parse.urlencode({
            "page_size": 100,
            "page": page,
            "orientation": "all"
        })

        url = API_URL + "?" + params

        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(
                response.read().decode("utf-8")
            )

        items = []

        for video in data.get("results", []):
            video_id = video.get("id")
            thumbnail = video.get("thumbnail")

            if not video_id or not thumbnail:
                continue

            items.append({
                "id": video_id,
                "title": video.get("title") or "Untitled video",
                "thumbnail": thumbnail,
                "url": (
                    "https://adultembed.com/player/embed/"
                    + str(video_id) + "/"
                )
            })

        return jsonify({
            "count": len(items),
            "items": items
        })

    except Exception:
        app.logger.exception("AdultEmbed API error")
        return jsonify({
            "count": 0,
            "items": [],
            "error": "Feed unavailable"
        }), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
