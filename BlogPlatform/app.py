import os
import sqlite3

from functools import wraps
from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "blog-platform-dev-key-change-before-deployment"
)

DATABASE = os.path.join(os.path.dirname(__file__), "blog.db")


# ---------------- DATABASE ----------------

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    db = get_db()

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


# ---------------- HELPERS ----------------

def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    db = get_db()
    user = db.execute(
        "SELECT id, username, email FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    db.close()

    return user


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Please log in first."}), 401

        return function(*args, **kwargs)

    return wrapper


# ---------------- FRONTEND ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- AUTHENTICATION APIs ----------------

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"error": "All fields are required."}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must contain at least 8 characters."}), 400

    db = get_db()

    try:
        cursor = db.execute(
            "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
            (username, email, generate_password_hash(password))
        )
        db.commit()

        session["user_id"] = cursor.lastrowid

        return jsonify({
            "message": "Registration successful.",
            "user": {
                "id": cursor.lastrowid,
                "username": username,
                "email": email
            }
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({"error": "Email already registered."}), 409

    finally:
        db.close()


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    db = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
    ).fetchone()
    db.close()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = user["id"]

    return jsonify({
        "message": "Login successful.",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"]
        }
    })


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@app.route("/api/me", methods=["GET"])
def current_user():
    user = get_current_user()

    if not user:
        return jsonify({"user": None})

    return jsonify({"user": dict(user)})


# ---------------- BLOG POST APIs ----------------

@app.route("/api/posts", methods=["GET"])
def get_posts():
    db = get_db()

    posts = db.execute("""
        SELECT
            posts.id,
            posts.title,
            posts.content,
            posts.created_at,
            posts.updated_at,
            users.id AS author_id,
            users.username AS author,
            (SELECT COUNT(*) FROM comments
             WHERE comments.post_id = posts.id) AS comment_count
        FROM posts
        JOIN users ON posts.user_id = users.id
        ORDER BY posts.created_at DESC
    """).fetchall()

    db.close()

    return jsonify([dict(post) for post in posts])


@app.route("/api/posts", methods=["POST"])
@login_required
def create_post():
    data = request.get_json(silent=True) or {}

    title = data.get("title", "").strip()
    content = data.get("content", "").strip()

    if not title or not content:
        return jsonify({"error": "Title and content are required."}), 400

    db = get_db()

    cursor = db.execute(
        "INSERT INTO posts (user_id, title, content) VALUES (?, ?, ?)",
        (session["user_id"], title, content)
    )

    db.commit()
    post_id = cursor.lastrowid
    db.close()

    return jsonify({
        "message": "Blog published successfully.",
        "post_id": post_id
    }), 201


@app.route("/api/posts/<int:post_id>", methods=["GET"])
def get_post(post_id):
    db = get_db()

    post = db.execute("""
        SELECT posts.*, users.username AS author
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.id = ?
    """, (post_id,)).fetchone()

    if not post:
        db.close()
        return jsonify({"error": "Post not found."}), 404

    comments = db.execute("""
        SELECT comments.id, comments.content,
               comments.created_at, users.username AS author,
               users.id AS user_id
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id = ?
        ORDER BY comments.created_at ASC
    """, (post_id,)).fetchall()

    db.close()

    return jsonify({
        "post": dict(post),
        "comments": [dict(comment) for comment in comments]
    })


@app.route("/api/posts/<int:post_id>", methods=["PUT"])
@login_required
def update_post(post_id):
    data = request.get_json(silent=True) or {}

    title = data.get("title", "").strip()
    content = data.get("content", "").strip()

    if not title or not content:
        return jsonify({"error": "Title and content are required."}), 400

    db = get_db()

    cursor = db.execute("""
        UPDATE posts
        SET title = ?, content = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
    """, (title, content, post_id, session["user_id"]))

    db.commit()
    updated = cursor.rowcount
    db.close()

    if not updated:
        return jsonify({
            "error": "Post not found or you are not authorized to edit it."
        }), 404

    return jsonify({"message": "Post updated successfully."})


@app.route("/api/posts/<int:post_id>", methods=["DELETE"])
@login_required
def delete_post(post_id):
    db = get_db()

    cursor = db.execute(
        "DELETE FROM posts WHERE id = ? AND user_id = ?",
        (post_id, session["user_id"])
    )

    db.commit()
    deleted = cursor.rowcount
    db.close()

    if not deleted:
        return jsonify({
            "error": "Post not found or you are not authorized to delete it."
        }), 404

    return jsonify({"message": "Post deleted successfully."})


# ---------------- COMMENT APIs ----------------

@app.route("/api/posts/<int:post_id>/comments", methods=["POST"])
@login_required
def add_comment(post_id):
    data = request.get_json(silent=True) or {}
    content = data.get("content", "").strip()

    if not content:
        return jsonify({"error": "Comment cannot be empty."}), 400

    db = get_db()

    post = db.execute(
        "SELECT id FROM posts WHERE id = ?", (post_id,)
    ).fetchone()

    if not post:
        db.close()
        return jsonify({"error": "Post not found."}), 404

    cursor = db.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
        (post_id, session["user_id"], content)
    )

    db.commit()
    comment_id = cursor.lastrowid
    db.close()

    return jsonify({
        "message": "Comment added successfully.",
        "comment_id": comment_id
    }), 201


@app.route("/api/comments/<int:comment_id>", methods=["DELETE"])
@login_required
def delete_comment(comment_id):
    db = get_db()

    cursor = db.execute(
        "DELETE FROM comments WHERE id = ? AND user_id = ?",
        (comment_id, session["user_id"])
    )

    db.commit()
    deleted = cursor.rowcount
    db.close()

    if not deleted:
        return jsonify({
            "error": "Comment not found or you are not authorized."
        }), 404

    return jsonify({"message": "Comment deleted successfully."})


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    init_db()
    print("Blog Platform database initialized.")
    print("Starting Blog Platform...")
    app.run(debug=True)
