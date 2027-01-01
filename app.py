
import json
import urllib.request
import urllib.parse
from flask import Flask, jsonify, request

app = Flask(__name__)

API_URL = "https://adultembed.com/api/database/browse/"

@app.route("/")
def home():
    return "NightFlix247 API is running!"

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/public/all")
def public_all():
    try:
        page = max(1, request.args.get("page", 1, type=int))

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
            data = json.loads(response.read().decode("utf-8"))

        results = data.get("results", [])
        items = []

        for video in results:
            video_id = video.get("id")
            title = video.get("title")
            thumbnail = video.get("thumbnail")

            if not video_id or not thumbnail:
                continue

            items.append({
                "id": video_id,
                "title": title or "Untitled video",
                "thumbnail": thumbnail,
                "url": "https://adultembed.com/player/embed/" + str(video_id) + "/"
            })

        return jsonify({
            "items": items,
            "page": page,
            "count": len(items)
        })

    except Exception as e:
        app.logger.exception("AdultEmbed API error")
        return jsonify({
            "items": [],
            "error": "Video feed temporarily unavailable"
        }), 502

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
