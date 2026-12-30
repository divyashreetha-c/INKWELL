
import os
import sqlite3

from flask import Flask, render_template, g

from routes.auth import auth_bp
from routes.posts import posts_bp
from routes.comments import comments_bp


BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Render can override this path using the DATABASE_PATH environment variable.
DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "blog.db")
)

app = Flask(__name__)

app.config["DATABASE"] = DATABASE

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "inkwell-development-secret-key"
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():
    # Create the parent directory if a custom database path is configured.
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")

    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id)
                ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        );
    """)

    db.commit()
    db.close()


# IMPORTANT: Run database initialization when Gunicorn imports this module.
init_db()
print("INKWELL database initialized.")


@app.route("/")
def home():
    return render_template("index.html")


app.register_blueprint(auth_bp)
app.register_blueprint(posts_bp)
app.register_blueprint(comments_bp)


@app.route("/api/health")
def health():
    return {
        "status": "healthy",
        "application": "INKWELL"
    }


if __name__ == "__main__":
    print("Starting INKWELL...")
    app.run(debug=True)
