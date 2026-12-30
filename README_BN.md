# Multi-Source API Thumbnail Dashboard

একাধিক অনুমোদিত HTTPS JSON API থেকে title, thumbnail, content URL ও category সংগ্রহ করে Blogger-এ thumbnail grid দেখানোর starter project।

## ফাইল
- `app.py`: Flask backend ও admin dashboard
- `requirements.txt`: Python dependencies
- `blogger_widget_snippet.html`: Blogger HTML/JavaScript gadget

## Windows PowerShell
Python 3.10+ ব্যবহার করুন:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ADMIN_PASSWORD="নিজের-শক্ত-পাসওয়ার্ড"
$env:APP_SECRET="দীর্ঘ-random-secret"
python app.py
```
তারপর http://127.0.0.1:5000 খুলুন।

## Linux/macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ADMIN_PASSWORD='নিজের-শক্ত-পাসওয়ার্ড'
export APP_SECRET='দীর্ঘ-random-secret'
python app.py
```

## API mapping উদাহরণ
```json
{"data":{"items":[{"name":"Example title","images":{"thumbnail":"https://cdn.example/thumb.jpg"},"permalink":"https://example.com/item/123","genre":"Example category"}]}}
```
- Items path: `data.items`
- Title field: `name`
- Thumbnail field: `images.thumbnail`
- Content URL field: `permalink`
- Category field: `genre`

## Blogger
1. Backend public HTTPS server-এ deploy করুন।
2. `blogger_widget_snippet.html`-এ `https://YOUR-SERVER.example` নিজের backend domain দিয়ে বদলান।
3. Blogger Dashboard → Layout → Add a Gadget → HTML/JavaScript-এ snippet বসান।

## Endpoint
- Combined feed: `/api/public/all`
- Single source: `/api/public/ID`
- Health: `/health`

## নিরাপত্তা ও সীমাবদ্ধতা
- `ADMIN_PASSWORD` ও `APP_SECRET` আবশ্যক; default credentials নেই।
- API keys SQLite database-এ plain text-এ থাকে; production-এ encrypted secret storage ও সীমিত file permissions যোগ করুন।
- HTTPS endpoint এবং public IP validation আছে; redirects বন্ধ। Production-এ domain allowlist, outbound firewall, rate limit, caching ও monitoring যোগ করুন।
- JSON GET API সমর্থিত; OAuth, pagination, POST API ও advanced image arrays নেই।
- Provider-এর অনুমতি, terms ও copyright মেনে চলুন। কেবল আইনসম্মত, সম্মতিপূর্ণ প্রাপ্তবয়স্ক কনটেন্টের metadata ব্যবহার করুন; অপ্রাপ্তবয়স্ক বা non-consensual কনটেন্ট সংগ্রহ/প্রচার করবেন না।
- Blogger-এ শুধু title/thumbnail/link দেখানো হয়; ভিডিও কপি বা host করা হয় না।
