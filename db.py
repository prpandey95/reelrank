import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "movies.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS catalog_movies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                year TEXT,
                poster TEXT,
                director TEXT,
                actors TEXT,
                plot TEXT,
                imdb_rating REAL,
                rt_rating REAL,
                metacritic_rating REAL,
                average_rating REAL,
                source TEXT,
                last_updated TEXT,
                UNIQUE(title, year, source)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS search_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT UNIQUE NOT NULL,
                year TEXT,
                poster TEXT,
                director TEXT,
                actors TEXT,
                plot TEXT,
                imdb_rating REAL,
                rt_rating REAL,
                metacritic_rating REAL,
                average_rating REAL,
                last_updated TEXT
            )
        """)

# ── Catalog helpers ──
def get_catalog_movie(title, source=None):
    """Return a single movie dict. If source provided, match exactly; else return first match."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if source:
            row = conn.execute(
                "SELECT * FROM catalog_movies WHERE LOWER(title) = LOWER(?) AND source = ?",
                (title, source)
            ).fetchone()
        else:
            # For search – get the one with highest average (or any)
            row = conn.execute(
                "SELECT * FROM catalog_movies WHERE LOWER(title) = LOWER(?) ORDER BY average_rating DESC LIMIT 1",
                (title,)
            ).fetchone()
        return dict(row) if row else None

def insert_catalog_movie(title, year, poster, director, actors, plot,
                         imdb, rt, metacritic, avg, source=None):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO catalog_movies
            (title, year, poster, director, actors, plot,
             imdb_rating, rt_rating, metacritic_rating, average_rating,
             source, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (title, year, poster, director, actors, plot,
              imdb, rt, metacritic, avg, source))

def get_all_catalog_titles():
    with sqlite3.connect(DB_PATH) as conn:
        return [row[0] for row in conn.execute("SELECT title FROM catalog_movies")]

def get_catalog_paginated(page, per_page=10, source=None):
    offset = (page - 1) * per_page
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if source:
            total = conn.execute(
                "SELECT COUNT(*) FROM catalog_movies WHERE source = ?", (source,)
            ).fetchone()[0]
            rows = conn.execute(
                """SELECT title, year, poster, director, average_rating
                   FROM catalog_movies WHERE source = ?
                   ORDER BY average_rating DESC, title ASC
                   LIMIT ? OFFSET ?""",
                (source, per_page, offset)
            ).fetchall()
        else:
            # "All" view – deduplicate by title+year, take the highest average
            total = conn.execute(
                "SELECT COUNT(DISTINCT title || '|' || year) FROM catalog_movies"
            ).fetchone()[0]
            rows = conn.execute("""
                SELECT title, year, poster, director, MAX(average_rating) AS average_rating
                FROM catalog_movies
                GROUP BY title, year
                ORDER BY average_rating DESC, title ASC
                LIMIT ? OFFSET ?
            """, (per_page, offset)).fetchall()
        return [dict(row) for row in rows], total

def promote_to_catalog(title, source=None):
    """Move a movie from search_cache to catalog_movies, with optional source."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM search_cache WHERE LOWER(title) = LOWER(?)", (title,)
        ).fetchone()
        if not row:
            return False
        # Insert into catalog, letting composite unique avoid duplicates
        conn.execute("""
            INSERT OR REPLACE INTO catalog_movies
            (title, year, poster, director, actors, plot,
             imdb_rating, rt_rating, metacritic_rating, average_rating,
             source, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            row["title"], row["year"], row["poster"],
            row["director"], row["actors"], row["plot"],
            row["imdb_rating"], row["rt_rating"],
            row["metacritic_rating"], row["average_rating"],
            source
        ))
        conn.execute("DELETE FROM search_cache WHERE id = ?", (row["id"],))
        return True

# ── Search cache helpers (unchanged) ──
def get_search_cache_movie(title):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM search_cache WHERE LOWER(title) = LOWER(?)", (title,)
        ).fetchone()
        return dict(row) if row else None

def insert_search_cache_movie(title, year, poster, director, actors, plot,
                              imdb, rt, metacritic, avg):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO search_cache
            (title, year, poster, director, actors, plot,
             imdb_rating, rt_rating, metacritic_rating, average_rating, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (title, year, poster, director, actors, plot,
              imdb, rt, metacritic, avg))

def get_all_search_cache_titles():
    with sqlite3.connect(DB_PATH) as conn:
        return [row[0] for row in conn.execute("SELECT title FROM search_cache")]
    
def get_search_cache_paginated(page, per_page=20):
    """Return paginated list of search_cache movies plus total count."""
    offset = (page - 1) * per_page
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        total = conn.execute("SELECT COUNT(*) FROM search_cache").fetchone()[0]
        rows = conn.execute(
            """SELECT * FROM search_cache
               ORDER BY average_rating DESC, title ASC
               LIMIT ? OFFSET ?""",
            (per_page, offset)
        ).fetchall()
        movies = [dict(row) for row in rows]
    return movies, total

def get_all_catalog_movies(source=None):
    """Return all catalog movies, optionally filtered by source.
       When source=None (All), deduplicate by title+year and pick highest ratings.
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if source:
            rows = conn.execute(
                """SELECT title, year, poster, director,
                          imdb_rating, rt_rating, metacritic_rating, average_rating
                   FROM catalog_movies
                   WHERE source = ?
                   ORDER BY average_rating DESC, title ASC""",
                (source,)
            ).fetchall()
        else:
            # Deduplicate: group by title, year and take MAX of ratings (they are identical across sources)
            rows = conn.execute(
                """SELECT title, year, MAX(poster) AS poster, MAX(director) AS director,
                          MAX(imdb_rating) AS imdb_rating, MAX(rt_rating) AS rt_rating,
                          MAX(metacritic_rating) AS metacritic_rating,
                          MAX(average_rating) AS average_rating
                   FROM catalog_movies
                   GROUP BY title, year
                   ORDER BY average_rating DESC, title ASC"""
            ).fetchall()
        return [dict(row) for row in rows]

def get_all_search_cache_movies():
    """Return all movies in search_cache."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM search_cache ORDER BY average_rating DESC, title ASC"
        ).fetchall()
        return [dict(row) for row in rows]
    
def delete_catalog_movie(title, source):
    """Delete a movie from catalog_movies by title and source."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM catalog_movies WHERE LOWER(title) = LOWER(?) AND source = ?",
            (title, source)
        )

def delete_cache_movie(title):
    """Delete a movie from search_cache by title."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM search_cache WHERE LOWER(title) = LOWER(?)",
            (title,)
        )

def delete_catalog_movies_bulk(titles, source):
    """Delete multiple movies from catalog_movies by title and source."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            "DELETE FROM catalog_movies WHERE LOWER(title) = LOWER(?) AND source = ?",
            [(t, source) for t in titles]
        )

def delete_cache_movies_bulk(titles):
    """Delete multiple movies from search_cache by title."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.executemany(
            "DELETE FROM search_cache WHERE LOWER(title) = LOWER(?)",
            [(t,) for t in titles]
        )