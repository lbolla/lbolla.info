import json
import subprocess
import os
import urllib.parse

FLICKR_USER_ID = "46825260@N00"
TAG = "portfolio"  # Change to your portfolio tag when ready
API_KEY = "e5af4330262df6406fe3a35326489e5d"

def fetch_portfolio_photos():
    params = {
        "method": "flickr.photos.search",
        "api_key": API_KEY,
        "user_id": FLICKR_USER_ID,
        "tags": TAG,
        "extras": "url_m,url_l,url_o,description,date_taken",
        "format": "json",
        "nojsoncallback": 1,
        "per_page": 50
    }

    url = f"https://api.flickr.com/services/rest/?{urllib.parse.urlencode(params)}"

    try:
        # Use curl to fetch the data safely past Flickr's gateway filters
        result = subprocess.run(
            ["curl", "-s", url],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
    except Exception as e:
        print(f"Error fetching data via curl: {e}")
        return

    if data.get("stat") != "ok":
        print(f"Flickr API Error: {data.get('message', 'Unknown error')}")
        return

    photos = data.get("photos", {}).get("photo", [])
    output = []

    for p in photos:
        output.append({
            "id": p.get("id"),
            "title": p.get("title"),
            "description": p.get("description", {}).get("_content", ""),
            "date": p.get("datetaken"),
            "thumb_url": p.get("url_m"),
            "full_url": p.get("url_l") or p.get("url_o") or p.get("url_m"),
            "flickr_url": f"https://www.flickr.com/photos/{FLICKR_USER_ID}/{p.get('id')}",
        })

    os.makedirs("data", exist_ok=True)
    with open("data/portfolio.json", "w") as f:
        json.dump(output, f, indent=2)

    print(f"Successfully fetched {len(output)} portfolio photos into data/portfolio.json!")

if __name__ == "__main__":
    fetch_portfolio_photos()