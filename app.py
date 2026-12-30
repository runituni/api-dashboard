import os, sqlite3, ipaddress, socket, hmac
from urllib.parse import urlparse
from functools import wraps
from flask import Flask, request, redirect, url_for, session, jsonify, render_template_string, abort
import requests

APP_SECRET = os.environ.get("APP_SECRET")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
DB_PATH = os.environ.get("DATABASE_PATH", "dashboard.sqlite3")
if not APP_SECRET or not ADMIN_PASSWORD:
    raise RuntimeError("Set APP_SECRET and ADMIN_PASSWORD environment variables first.")

app = Flask(__name__)
@app.after_request
def add_cors_headers(response):
    if request.path.startswith("/api/public/"):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return response
app.secret_key = APP_SECRET
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
                  MAX_CONTENT_LENGTH=64 * 1024)

def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c

with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        endpoint TEXT NOT NULL, auth_type TEXT NOT NULL DEFAULT 'none',
        api_key TEXT NOT NULL DEFAULT '', auth_header TEXT NOT NULL DEFAULT 'Authorization',
        items_path TEXT NOT NULL DEFAULT 'items', title_field TEXT NOT NULL DEFAULT 'title',
        thumbnail_field TEXT NOT NULL DEFAULT 'thumbnail', url_field TEXT NOT NULL DEFAULT 'url',
        category_field TEXT NOT NULL DEFAULT 'category', enabled INTEGER NOT NULL DEFAULT 1
    )""")
    # Backward-compatible schema upgrade; existing rows and settings remain intact.
    cols = {row[1] for row in c.execute("PRAGMA table_info(sources)").fetchall()}
    if "provider" not in cols:
        c.execute("ALTER TABLE sources ADD COLUMN provider TEXT NOT NULL DEFAULT 'generic'")

def admin_required(fn):
    @wraps(fn)
    def inner(*a, **kw):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*a, **kw)
    return inner

def public_https_url(value):
    try:
        u = urlparse(value)
        if u.scheme != "https" or not u.hostname or u.username or u.password:
            return False
        host = u.hostname.lower()
        if host == "localhost" or host.endswith((".localhost", ".local")):
            return False
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return bool(infos) and all(ipaddress.ip_address(x[4][0]).is_global for x in infos)
    except Exception:
        return False

def get_path(obj, path):
    cur = obj
    for part in filter(None, path.split(".")):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur

def as_text(v, limit):
    return "" if v is None or isinstance(v, (dict, list)) else str(v)[:limit]

def all_sources():
    with db() as c:
        return c.execute("SELECT * FROM sources ORDER BY id DESC").fetchall()

def fetch_source(s):
    # Providers use HTTPS JSON endpoints; no website HTML scraping is performed.
    if not public_https_url(s["endpoint"]):
        raise ValueError("Endpoint must resolve to a public HTTPS host.")
    headers = {"Accept": "application/json", "User-Agent": "MultiSourceThumbnailDashboard/1.1"}
    if s["auth_type"] == "bearer" and s["api_key"]:
        headers[s["auth_header"] or "Authorization"] = "Bearer " + s["api_key"]
    elif s["auth_type"] == "header" and s["api_key"]:
        headers[s["auth_header"] or "X-API-Key"] = s["api_key"]
    r = requests.get(s["endpoint"], headers=headers, timeout=(5, 15), allow_redirects=False)
    r.raise_for_status()
    if "application/json" not in r.headers.get("Content-Type", "").lower():
        raise ValueError("Provider did not return JSON.")
    items = get_path(r.json(), s["items_path"])
    if isinstance(items, dict):
        items = list(items.values())
    if not isinstance(items, list):
        raise ValueError("Items path did not resolve to an array.")
    result = []
    for item in items[:100]:
        title = as_text(get_path(item, s["title_field"]), 300)
        thumb = as_text(get_path(item, s["thumbnail_field"]), 2000)
        if s["provider"] == "adultembed":
            video_id = as_text(get_path(item, "id"), 80)
            link = ("https://adultembed.com/player/embed/" + video_id + "/") if video_id.isdigit() else ""
        else:
            link = as_text(get_path(item, s["url_field"]), 2000)
        category = as_text(get_path(item, s["category_field"]), 120)
        if title and thumb.startswith("https://") and link.startswith("https://"):
            result.append({"title": title, "thumbnail": thumb, "url": link,
                           "category": category, "source": s["name"],
                           "provider": s["provider"]})
    return result

LOGIN = """<!doctype html><html lang='bn'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Admin Login</title><style>body{font:16px Arial;background:#f4f6f8;display:grid;place-items:center;min-height:90vh}.box{background:white;padding:28px;border-radius:14px;width:min(360px,85vw);box-shadow:0 8px 30px #0001}input,button{box-sizing:border-box;width:100%;padding:12px;margin-top:12px;border:1px solid #ccd2d8;border-radius:8px}button{background:#182b49;color:white;cursor:pointer}.err{color:#b42318}</style><div class='box'><h2>API Dashboard Login</h2>{% if error %}<p class='err'>{{error}}</p>{% endif %}<form method='post'><input type='password' name='password' placeholder='Admin password' required><button>Login</button></form></div></html>"""

PAGE = """<!doctype html><html lang='bn'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Multi-Source API Dashboard</title><style>*{box-sizing:border-box}body{font:15px Arial;background:#f3f5f8;color:#182230;margin:0}.wrap{max-width:1100px;margin:28px auto;padding:0 16px}header,.panel,.source{background:#fff;border:1px solid #e1e6ec;border-radius:14px;padding:20px;margin-bottom:16px}h1{margin:0 0 8px;font-size:25px}.muted{color:#667085}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}label{display:block;font-weight:600;margin:9px 0 5px}input,select{width:100%;padding:10px;border:1px solid #cfd6df;border-radius:8px}button,.btn{display:inline-block;padding:10px 14px;border:0;border-radius:8px;background:#183b63;color:white;cursor:pointer;text-decoration:none;margin-top:10px}.danger{background:#a52a2a}.secondary{background:#586575}.msg{color:#087443}.source{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}code{background:#edf1f5;padding:3px 6px;border-radius:5px}.actions{display:flex;gap:7px;flex-wrap:wrap}.actions form{display:inline}.note{background:#fff8e7;border:1px solid #f0dca7;padding:12px;border-radius:9px;line-height:1.5}</style><div class='wrap'><header><div style='display:flex;justify-content:space-between;gap:12px;align-items:center'><div><h1>Multi-Source API Thumbnail Dashboard</h1><div class='muted'>একাধিক HTTPS JSON API পরিচালনা করুন</div></div><a class='btn secondary' href='/logout'>Logout</a></div>{% if message %}<p class='msg'>{{message}}</p>{% endif %}</header>
<section class='panel'><h2>নতুন API Source যোগ করুন</h2>
<p class='note'>Pornhub / XNXX preset শুধু source আলাদা করে চিহ্নিত করে; তাদের অনুমোদিত JSON API endpoint দিতে হবে। AdultEmbed একটি আলাদা open JSON video catalogue। এই অ্যাপ কোনো সাইট scrape করে না।</p>
<form method='post' action='/sources'><div class='grid'>
<div><label>Source Name</label><input name='name' required></div>
<div><label>Provider Preset</label><select name='provider' id='provider'><option value='generic'>Generic JSON API</option><option value='pornhub'>Pornhub (authorized JSON API)</option><option value='xnxx'>XNXX (authorized JSON API)</option><option value='adultembed'>AdultEmbed (open JSON catalogue)</option></select></div>
<div><label>HTTPS Endpoint</label><input name='endpoint' id='endpoint' type='url' required placeholder='https://your-authorized-api.example/items'></div>
<div><label>Authentication</label><select name='auth_type' id='auth_type'><option value='none'>None</option><option value='bearer'>Bearer Token</option><option value='header'>Custom Header</option></select></div>
<div><label>API Key / Token</label><input name='api_key' id='api_key' type='password' autocomplete='new-password'></div>
<div><label>Auth Header Name</label><input name='auth_header' value='Authorization'></div>
<div><label>Items Path</label><input name='items_path' id='items_path' value='items' required></div>
<div><label>Title Field</label><input name='title_field' id='title_field' value='title' required></div>
<div><label>Thumbnail Field</label><input name='thumbnail_field' id='thumbnail_field' value='thumbnail' required></div>
<div><label>Content URL Field</label><input name='url_field' id='url_field' value='url' required></div>
<div><label>Category Field</label><input name='category_field' id='category_field' value='category'></div>
</div><button type='submit'>API যোগ করুন</button></form><script>
const provider=document.getElementById('provider');
provider.addEventListener('change',()=>{if(provider.value==='adultembed'){document.getElementById('endpoint').value='https://adultembed.com/api/database/browse/?page_size=20&orientation=all';document.getElementById('auth_type').value='none';document.getElementById('api_key').value='';document.getElementById('items_path').value='results';document.getElementById('title_field').value='title';document.getElementById('thumbnail_field').value='thumbnail';document.getElementById('url_field').value='id (auto Player URL)';document.getElementById('category_field').value='content_type';}});
</script></section>
<section class='panel'><h2>API Sources ({{sources|length}})</h2>{% for s in sources %}<div class='source'><div><strong>{{s['name']}}</strong> <span class='muted'>({{s['provider']}})</span> — <span class='muted'>{{s['endpoint']}}</span><br><small>Items: {{s['items_path']}} · {% if s['enabled'] %}Enabled{% else %}Disabled{% endif %}</small></div><div class='actions'><form method='post' action='/sources/{{s['id']}}/toggle'><button class='secondary'>{% if s['enabled'] %}Disable{% else %}Enable{% endif %}</button></form><form method='post' action='/sources/{{s['id']}}/delete' onsubmit='return confirm("এই source মুছবেন?")'><button class='danger'>Delete</button></form></div></div>{% else %}<p class='muted'>এখনো কোনো API যোগ করা হয়নি।</p>{% endfor %}<p>Combined feed: <code>/api/public/all</code></p></section>
<section class='panel'><h2>Blogger Widget</h2><p>Backend public HTTPS domain-এ deploy করে widget snippet-এ API endpoint বসান।</p></section></div></html>"""

@app.get("/")
@admin_required
def dashboard():
    return render_template_string(PAGE, sources=all_sources(), message=request.args.get("message", ""))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD):
            session.clear()
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("dashboard"))
        error = "পাসওয়ার্ড সঠিক নয়।"
    return render_template_string(LOGIN, error=error)

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.post("/sources")
@admin_required
def add_source():
    f = request.form
    name, endpoint = f.get("name", "").strip(), f.get("endpoint", "").strip()
    auth = f.get("auth_type", "none")
    if auth not in ("none", "bearer", "header"):
        abort(400)
    provider = f.get("provider", "generic").lower()
    if provider not in ("generic", "pornhub", "xnxx", "adultembed"):
        abort(400, "Invalid provider preset.")
    if provider == "adultembed":
        endpoint = "https://adultembed.com/api/database/browse/?page_size=20&orientation=all"
        auth = "none"
    if not name or not public_https_url(endpoint):
        abort(400, "নাম এবং public HTTPS endpoint দিন।")
    with db() as c:
        c.execute("""INSERT INTO sources
            (name,endpoint,auth_type,api_key,auth_header,items_path,title_field,
             thumbnail_field,url_field,category_field,provider)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (name, endpoint, auth, "" if provider == "adultembed" else f.get("api_key", ""),
             f.get("auth_header", "Authorization"),
             "results" if provider == "adultembed" else f.get("items_path", "items"),
             "title" if provider == "adultembed" else f.get("title_field", "title"),
             "thumbnail" if provider == "adultembed" else f.get("thumbnail_field", "thumbnail"),
             "id" if provider == "adultembed" else f.get("url_field", "url"),
             "content_type" if provider == "adultembed" else f.get("category_field", "category"), provider))
    return redirect(url_for("dashboard", message="API Source যোগ হয়েছে।"))

@app.post("/sources/<int:sid>/toggle")
@admin_required
def toggle_source(sid):
    with db() as c:
        c.execute("UPDATE sources SET enabled=1-enabled WHERE id=?", (sid,))
    return redirect(url_for("dashboard", message="Source status আপডেট হয়েছে।"))

@app.post("/sources/<int:sid>/delete")
@admin_required
def delete_source(sid):
    with db() as c:
        c.execute("DELETE FROM sources WHERE id=?", (sid,))
    return redirect(url_for("dashboard", message="Source মুছে ফেলা হয়েছে।"))

@app.get("/api/public/all")
def public_all():
    items, errors = [], []
    for s in all_sources():
        if s["enabled"]:
            try:
                items.extend(fetch_source(s))
            except Exception as e:
                errors.append({"source": s["name"], "error": str(e)[:160]})
    return jsonify({"items": items[:300], "source_errors": errors})

@app.get("/api/public/<int:sid>")
def public_one(sid):
    with db() as c:
        s = c.execute("SELECT * FROM sources WHERE id=? AND enabled=1", (sid,)).fetchone()
    if not s:
        return jsonify({"items": []}), 404
    try:
        return jsonify({"items": fetch_source(s)})
    except Exception as e:
        return jsonify({"items": [], "error": str(e)[:160]}), 502

@app.get("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    # 0.0.0.0 allows deployment/container access; local Windows still works.
    app.run(host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", "5000")), debug=False)
