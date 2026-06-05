import requests

OMDB_API_KEY = "43aca8bd"   # we'll move this to a safer place later

def fetch_all_ratings(title):
    """
    Fetch movie data from OMDb.
    Returns a dict with ratings + metadata, or None if movie not found.
    """
    url = f"http://www.omdbapi.com/?t={title}&apikey={OMDB_API_KEY}"

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        print(f"Network/HTTP error: {e}")
        return None

    # OMDb returns {"Response": "False", "Error": "Movie not found!"} on failure
    if data.get("Response") == "False":
        return None

    # ---- Extract ratings ----
    imdb = data.get("imdbRating")
    rt = None
    metacritic = None

    for rating in data.get("Ratings", []):
        source = rating.get("Source", "")
        value = rating.get("Value", "")
        if source == "Rotten Tomatoes":
            rt = value.replace("%", "")          # "87%" → "87"
        elif source == "Metacritic":
            metacritic = value.split("/")[0]     # "74/100" → "74"

    # Fallback: if Metacritic not in Ratings array, try "Metascore" field
    if not metacritic:
        metacritic = data.get("Metascore")

    # ---- Calculate average (normalize all to 0‑10 scale) ----
    scores = []
    if imdb and imdb != "N/A":
        scores.append(float(imdb))               # IMDb is already 0-10
    if rt and rt != "N/A":
        scores.append(float(rt) / 10)            # RT 0-100 → 0-10
    if metacritic and metacritic != "N/A":
        scores.append(float(metacritic) / 10)    # Metacritic 0-100 → 0-10

    avg = round(sum(scores) / len(scores), 1) if scores else None

    # ---- Return everything the database and template need ----
    return {
        "title": data.get("Title"),
        "imdb": imdb if imdb != "N/A" else None,
        "rt": rt if rt != "N/A" else None,
        "metacritic": metacritic if metacritic != "N/A" else None,
        "average": avg,
        "year": data.get("Year"),
        "poster": data.get("Poster"),
        "director": data.get("Director"),
        "actors": data.get("Actors"),
        "plot": data.get("Plot"),
    }

def search_omdb(query, year=None):
    """
    Search OMDb by title (and optional year).
    Returns a list of dicts with keys: title, year, imdb_id, poster.
    """
    url = f"http://www.omdbapi.com/?s={query}&apikey={OMDB_API_KEY}"
    if year:
        url += f"&y={year}"

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        print(f"OMDb search error: {e}")
        return []

    if data.get("Response") == "False":
        return []

    results = []
    for item in data.get("Search", []):
        results.append({
            "title": item.get("Title"),
            "year": item.get("Year"),
            "imdb_id": item.get("imdbID"),
            "poster": item.get("Poster"),
            "type": item.get("Type"),
        })
    return results


def fetch_movie_by_id(imdb_id):
    """
    Fetch full movie details by IMDb ID.
    Returns the same dict structure as fetch_all_ratings(),
    or None if not found.
    """
    url = f"http://www.omdbapi.com/?i={imdb_id}&apikey={OMDB_API_KEY}"

    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        print(f"OMDb ID fetch error: {e}")
        return None

    if data.get("Response") == "False":
        return None

    # ---- Extract ratings (same logic as fetch_all_ratings) ----
    imdb = data.get("imdbRating")
    rt = None
    metacritic = None

    for rating in data.get("Ratings", []):
        source = rating.get("Source", "")
        value = rating.get("Value", "")
        if source == "Rotten Tomatoes":
            rt = value.replace("%", "")
        elif source == "Metacritic":
            metacritic = value.split("/")[0]

    if not metacritic:
        metacritic = data.get("Metascore")

    # Calculate average
    scores = []
    if imdb and imdb != "N/A":
        scores.append(float(imdb))
    if rt and rt != "N/A":
        scores.append(float(rt) / 10)
    if metacritic and metacritic != "N/A":
        scores.append(float(metacritic) / 10)

    avg = round(sum(scores) / len(scores), 1) if scores else None

    return {
        "title": data.get("Title"),
        "imdb": imdb if imdb != "N/A" else None,
        "rt": rt if rt != "N/A" else None,
        "metacritic": metacritic if metacritic != "N/A" else None,
        "average": avg,
        "year": data.get("Year"),
        "poster": data.get("Poster"),
        "director": data.get("Director"),
        "actors": data.get("Actors"),
        "plot": data.get("Plot"),
    }