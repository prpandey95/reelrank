import time
import argparse
from db import init_db, insert_catalog_movie, promote_to_catalog, get_catalog_movie
from fetcher import fetch_all_ratings

def bulk_import(input_file, source):
    init_db()
    try:
        with open(input_file, "r", encoding="utf-8") as f:
            titles = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Error: {input_file} not found.")
        return

    print(f"Found {len(titles)} movies. Starting import into catalog (source: {source})...")
    success = 0
    failed = []
    skipped = 0

    for title in titles:
        print(f"  Fetching: {title}")
        data = fetch_all_ratings(title)
        if data and data["average"] is not None:
            official_title = data["title"]
            year = data.get("year")

            # Check if this movie+source already exists
            existing = get_catalog_movie(official_title, source=source)
            if existing:
                print(f"    ⚠️ Already in catalog for source '{source}', skipping.")
                skipped += 1
                continue

            # Try to move from search_cache (pass source to promote)
            moved = promote_to_catalog(official_title, source=source)
            if moved:
                print(f"    ✅ Moved from search_cache to catalog as '{official_title}'")
                success += 1
            else:
                insert_catalog_movie(
                    title=official_title, year=data["year"],
                    poster=data["poster"], director=data["director"],
                    actors=data["actors"], plot=data["plot"],
                    imdb=data["imdb"], rt=data["rt"],
                    metacritic=data["metacritic"], avg=data["average"],
                    source=source
                )
                print(f"    ✅ Added to catalog as '{official_title}'")
                success += 1
        else:
            print(f"    ❌ Not found or no ratings")
            failed.append(title)
        time.sleep(1.5)

    print(f"\nDone. {success} imported, {skipped} skipped, {len(failed)} failed.")
    if failed:
        print("Failed:", ", ".join(failed))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="movies_list.txt")
    parser.add_argument("--source", required=True,
                    choices=["bfi", "imdb", "rotten", "metacritic"])
    args = parser.parse_args()
    bulk_import(args.file, args.source)