
from flask import Blueprint, request, jsonify, session, current_app, g
import sqlite3

posts_bp = Blueprint("posts", __name__)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def login_required():
    return session.get("user_id") is not None


@posts_bp.route("/api/posts", methods=["GET"])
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

    return jsonify([dict(post) for post in posts])


@posts_bp.route("/api/posts", methods=["POST"])
def create_post():
    if not login_required():
        return jsonify({"error": "Please log in first."}), 401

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

    return jsonify({
        "message": "Blog published successfully.",
        "post_id": cursor.lastrowid
    }), 201


@posts_bp.route("/api/posts/<int:post_id>", methods=["GET"])
def get_post(post_id):
    db = get_db()

    post = db.execute("""
        SELECT posts.*, users.username AS author
        FROM posts
        JOIN users ON posts.user_id = users.id
        WHERE posts.id = ?
    """, (post_id,)).fetchone()

    if not post:
        return jsonify({"error": "Post not found."}), 404

    comments = db.execute("""
        SELECT comments.id, comments.content,
               comments.created_at,
               users.username AS author,
               users.id AS user_id
        FROM comments
        JOIN users ON comments.user_id = users.id
        WHERE comments.post_id = ?
        ORDER BY comments.created_at ASC
    """, (post_id,)).fetchall()

    return jsonify({
        "post": dict(post),
        "comments": [dict(comment) for comment in comments]
    })


@posts_bp.route("/api/posts/<int:post_id>", methods=["PUT"])
def update_post(post_id):
    if not login_required():
        return jsonify({"error": "Please log in first."}), 401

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

    if cursor.rowcount == 0:
        return jsonify({
            "error": "Post not found or you are not authorized to edit it."
        }), 404

    return jsonify({"message": "Post updated successfully."})


@posts_bp.route("/api/posts/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    if not login_required():
        return jsonify({"error": "Please log in first."}), 401

    db = get_db()

    cursor = db.execute(
        "DELETE FROM posts WHERE id = ? AND user_id = ?",
        (post_id, session["user_id"])
    )

    db.commit()

    if cursor.rowcount == 0:
        return jsonify({
            "error": "Post not found or you are not authorized to delete it."
        }), 404

    return jsonify({"message": "Post deleted successfully."})
