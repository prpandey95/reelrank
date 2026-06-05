from flask import Flask, render_template, request, redirect, url_for
from apscheduler.schedulers.background import BackgroundScheduler
import atexit
import time
import math

from db import (
    init_db,
    get_catalog_movie, insert_catalog_movie, get_all_catalog_titles, get_catalog_paginated,
    get_search_cache_movie, insert_search_cache_movie, get_all_search_cache_titles,
    get_all_catalog_movies, get_all_search_cache_movies, delete_catalog_movie, delete_cache_movie,
    delete_catalog_movies_bulk, delete_cache_movies_bulk, promote_to_catalog   # new functions
)
from fetcher import fetch_all_ratings, search_omdb, fetch_movie_by_id

app = Flask(__name__)
app.secret_key = "random-secret-key"

# ── Scheduler (unchanged) ──
def update_all_movies():
    all_titles = set(get_all_catalog_titles() + get_all_search_cache_titles())
    print(f"Starting update for {len(all_titles)} movies...")
    for title in all_titles:
        try:
            data = fetch_all_ratings(title)
            if data and data["average"] is not None:
                if get_catalog_movie(title):
                    insert_catalog_movie(
                        title=data["title"], year=data["year"],
                        poster=data["poster"], director=data["director"],
                        actors=data["actors"], plot=data["plot"],
                        imdb=data["imdb"], rt=data["rt"],
                        metacritic=data["metacritic"], avg=data["average"]
                    )
                if get_search_cache_movie(title):
                    insert_search_cache_movie(
                        title=data["title"], year=data["year"],
                        poster=data["poster"], director=data["director"],
                        actors=data["actors"], plot=data["plot"],
                        imdb=data["imdb"], rt=data["rt"],
                        metacritic=data["metacritic"], avg=data["average"]
                    )
                time.sleep(1)
        except Exception as e:
            print(f"Failed to update {title}: {e}")

scheduler = BackgroundScheduler()
scheduler.add_job(update_all_movies, 'interval', days=30, start_date='2026-06-01 03:00:00')
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

# ── Home (catalog) ──
@app.route("/", methods=["GET"])
def home():
    page = request.args.get("page", 1, type=int)
    source = request.args.get("source", "bfi")      # default to BFI
    if source == "all":
        source = None   # None → “All” (deduplicated)

    per_page = 10
    movies, total = get_catalog_paginated(page, per_page, source=source)
    total_pages = math.ceil(total / per_page) if total > 0 else 1

    # Get total movies across all sources (used for dropdown visibility)
    _, total_all = get_catalog_paginated(1, 1, source=None)   # small query

    return render_template(
        "index.html",
        movies=movies,
        page=page,
        total_pages=total_pages,
        total_movies=total,
        total_all_movies=total_all,
        current_source=request.args.get("source", "bfi")
    )

# ── Search → redirect to /movie ──
@app.route("/search", methods=["POST"])
def search():
    title = request.form.get("title", "").strip()
    if not title:
        return render_template("index.html", error="Please enter a movie title.")
    return redirect(url_for("show_movie", t=title))

# ── Movie display (catalog → cache → API) ──
@app.route("/movie", methods=["GET"])
def show_movie():
    title = request.args.get("t", "").strip()
    if not title:
        return redirect(url_for("home"))

    # 1. Check catalog
    movie = get_catalog_movie(title)
    if movie:
        ratings = {
            "title": movie["title"], "year": movie["year"],
            "poster": movie["poster"], "director": movie["director"],
            "actors": movie["actors"], "plot": movie["plot"],
            "imdb": movie["imdb_rating"], "rt": movie["rt_rating"],
            "metacritic": movie["metacritic_rating"],
            "average": movie["average_rating"]
        }
        return render_template("index.html", ratings=ratings, cached="catalog")

    # 2. Check search cache
    movie = get_search_cache_movie(title)
    if movie:
        ratings = {
            "title": movie["title"], "year": movie["year"],
            "poster": movie["poster"], "director": movie["director"],
            "actors": movie["actors"], "plot": movie["plot"],
            "imdb": movie["imdb_rating"], "rt": movie["rt_rating"],
            "metacritic": movie["metacritic_rating"],
            "average": movie["average_rating"]
        }
        return render_template("index.html", ratings=ratings, cached="cache")

    # 3. Not found – fetch from API, insert into search cache
    data = fetch_all_ratings(title)
    if not data:
        return render_template("index.html", error=f"Movie '{title}' not found.")

    official_title = data["title"]
    insert_search_cache_movie(
        title=official_title, year=data["year"],
        poster=data["poster"], director=data["director"],
        actors=data["actors"], plot=data["plot"],
        imdb=data["imdb"], rt=data["rt"],
        metacritic=data["metacritic"], avg=data["average"]
    )

    ratings = {
        "title": official_title, "year": data["year"],
        "poster": data["poster"], "director": data["director"],
        "actors": data["actors"], "plot": data["plot"],
        "imdb": data["imdb"], "rt": data["rt"],
        "metacritic": data["metacritic"], "average": data["average"]
    }
    return render_template("index.html", ratings=ratings, cached="fresh")

# ── Manual update endpoint (unchanged) ──
@app.route("/update-all", methods=["GET"])
def manual_update():
    token = request.args.get("token")
    if token != "supersecrettoken":
        return "Unauthorized", 403
    update_all_movies()
    return "Update completed"

# ---- Admin routes ----
@app.route("/admin", methods=["GET", "POST"])
def admin_panel():
    view = request.args.get("view", "search")

    # --- OMDb search (default) ---
    results = None
    query = ""
    year = ""
    if request.method == "POST" and view == "search":
        query = request.form.get("query", "").strip()
        year = request.form.get("year", "").strip()
        if query:
            results = search_omdb(query, year if year else None)

    # --- Catalog view ---
    catalog_movies = []
    total_catalog = 0
    source_filter = request.args.get("source", "")
    if view == "catalog":
        source = source_filter if source_filter else None
        catalog_movies = get_all_catalog_movies(source)
        total_catalog = len(catalog_movies)

    # --- Search cache view ---
    cache_movies = []
    total_cache = 0
    if view == "cache":
        cache_movies = get_all_search_cache_movies()
        total_cache = len(cache_movies)

    return render_template(
        "admin.html",
        view=view,
        query=query,
        year=year,
        results=results,
        catalog_movies=catalog_movies,
        total_catalog=total_catalog,
        cache_movies=cache_movies,
        total_cache=total_cache,
        source_filter=source_filter,
    )

@app.route("/admin/movie")
def admin_movie():
    imdb_id = request.args.get("i", "").strip()
    if not imdb_id:
        return redirect(url_for("admin_panel"))

    data = fetch_movie_by_id(imdb_id)
    if not data:
        return render_template("admin.html", error="Movie not found.")

    official_title = data["title"]

    # Check if already in catalog – just redirect, catalog has everything
    existing_catalog = get_catalog_movie(official_title)
    if existing_catalog:
        return redirect(url_for("show_movie", t=official_title))

    # Check if already in search_cache – no need to re‑insert
    existing_cache = get_search_cache_movie(official_title)
    if existing_cache:
        return redirect(url_for("show_movie", t=official_title))

    # Not in either table – insert into search_cache
    insert_search_cache_movie(
        title=official_title,
        year=data["year"],
        poster=data["poster"],
        director=data["director"],
        actors=data["actors"],
        plot=data["plot"],
        imdb=data["imdb"],
        rt=data["rt"],
        metacritic=data["metacritic"],
        avg=data["average"]
    )

    return redirect(url_for("show_movie", t=official_title))

@app.route("/admin/catalog/delete")
def admin_catalog_delete():
    title = request.args.get("title", "").strip()
    source = request.args.get("source", "").strip()
    redirect_url = request.args.get("redirect", url_for("admin_panel", view="catalog"))
    if title and source:
        delete_catalog_movie(title, source)
    return redirect(redirect_url)

@app.route("/admin/cache/delete")
def admin_cache_delete():
    title = request.args.get("title", "").strip()
    redirect_url = request.args.get("redirect", url_for("admin_panel", view="cache"))
    if title:
        delete_cache_movie(title)
    return redirect(redirect_url)

@app.route("/admin/catalog/bulk-delete", methods=["POST"])
def admin_catalog_bulk_delete():
    source = request.form.get("source", "").strip()
    titles = request.form.getlist("titles")   # list of movie titles
    redirect_url = request.form.get("redirect", url_for("admin_panel", view="catalog", source=source))
    if source and titles:
        delete_catalog_movies_bulk(titles, source)
    return redirect(redirect_url)

@app.route("/admin/cache/bulk-delete", methods=["POST"])
def admin_cache_bulk_delete():
    titles = request.form.getlist("titles")
    redirect_url = request.form.get("redirect", url_for("admin_panel", view="cache"))
    if titles:
        delete_cache_movies_bulk(titles)
    return redirect(redirect_url)

# Single movie move
@app.route("/admin/cache/move")
def admin_cache_move():
    title = request.args.get("title", "").strip()
    source = request.args.get("source", "").strip()
    redirect_url = request.args.get("redirect", url_for("admin_panel", view="cache"))
    if title and source:
        # promote_to_catalog moves the movie from cache to catalog, deleting from cache
        promote_to_catalog(title, source)
    return redirect(redirect_url)

# Bulk move
@app.route("/admin/cache/bulk-move", methods=["POST"])
def admin_cache_bulk_move():
    titles = request.form.getlist("titles")
    source = request.form.get("source", "").strip()
    redirect_url = request.form.get("redirect", url_for("admin_panel", view="cache"))
    if titles and source:
        for title in titles:
            promote_to_catalog(title, source)
    return redirect(redirect_url)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)