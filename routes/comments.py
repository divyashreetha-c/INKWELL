
from flask import Blueprint, request, jsonify, session, current_app, g
import sqlite3

comments_bp = Blueprint("comments", __name__)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@comments_bp.route("/api/posts/<int:post_id>/comments", methods=["POST"])
def add_comment(post_id):
    if not session.get("user_id"):
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    content = data.get("content", "").strip()

    if not content:
        return jsonify({"error": "Comment cannot be empty."}), 400

    db = get_db()

    post = db.execute(
        "SELECT id FROM posts WHERE id = ?",
        (post_id,)
    ).fetchone()

    if not post:
        return jsonify({"error": "Post not found."}), 404

    cursor = db.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
        (post_id, session["user_id"], content)
    )

    db.commit()

    return jsonify({
        "message": "Comment added successfully.",
        "comment_id": cursor.lastrowid
    }), 201


@comments_bp.route("/api/comments/<int:comment_id>", methods=["DELETE"])
def delete_comment(comment_id):
    if not session.get("user_id"):
        return jsonify({"error": "Please log in first."}), 401

    db = get_db()

    cursor = db.execute(
        "DELETE FROM comments WHERE id = ? AND user_id = ?",
        (comment_id, session["user_id"])
    )

    db.commit()

    if cursor.rowcount == 0:
        return jsonify({
            "error": "Comment not found or you are not authorized."
        }), 404

    return jsonify({"message": "Comment deleted successfully."})
