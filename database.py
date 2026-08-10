"""
database.py -- Database layer for Mako-Coders.

Handles all SQLite schema creation, CRUD operations, and seeding.
Uses sqlite3.Row for dict-like access. All functions open and close
their own connections unless noted otherwise.

WHY: Keeping all DB logic in one module makes it easy for students
to understand where data lives and how it's retrieved.
"""

import sqlite3
import os
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# NOTE: DATABASE_PATH can be overridden (e.g., by tests using monkeypatch)
DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mako_coders.db")

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_STUDENTS = 100


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and FK enforcement."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# Schema Initialization
# ---------------------------------------------------------------------------

def init_database():
    """Create all tables if they don't exist. Safe to call multiple times."""
    conn = get_connection()
    cursor = conn.cursor()

    # -- Users (students + teachers) --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            avatar_path TEXT,
            created_at TEXT NOT NULL
        )
    """)

    # -- Pages (profiles + games) --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            html_content TEXT NOT NULL DEFAULT '',
            page_type TEXT NOT NULL DEFAULT 'profile',
            is_published INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # -- Images (uploaded by students) --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename TEXT NOT NULL,
            original_name TEXT NOT NULL,
            file_type TEXT NOT NULL,
            file_size INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    # -- Friendships (student-to-student) --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS friendships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            UNIQUE(user_id, friend_id)
        )
    """)

    # -- Moderation flags --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS moderation_flags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            page_id INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
            flagged_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            reason TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        )
    """)

    # -- Settings (class-wide) --
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------

def add_user(username, display_name, password_hash, role="student", avatar_path=None):
    """Insert a new user. Returns the new user's id."""
    conn = get_connection()
    now = _now()
    cursor = conn.execute(
        "INSERT INTO users (username, display_name, password_hash, role, avatar_path, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (username, display_name, password_hash, role, avatar_path, now),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return user_id


def get_user_by_id(user_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return row


def get_user_by_username(username):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return row


def get_all_users():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM users ORDER BY created_at ASC").fetchall()
    conn.close()
    return rows


def get_all_students():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM users WHERE role = 'student' ORDER BY created_at ASC").fetchall()
    conn.close()
    return rows


def update_user(user_id, **kwargs):
    """Update user fields. Only updates provided kwargs."""
    allowed = {"display_name", "password_hash", "avatar_path", "role"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return
    sets = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [user_id]
    conn = get_connection()
    conn.execute(f"UPDATE users SET {sets} WHERE id = ?", values)
    conn.commit()
    conn.close()


def delete_user(user_id):
    conn = get_connection()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def count_users():
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) as cnt FROM users").fetchone()
    conn.close()
    return row["cnt"] if row else 0


def count_students():
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) as cnt FROM users WHERE role = 'student'").fetchone()
    conn.close()
    return row["cnt"] if row else 0


# ---------------------------------------------------------------------------
# Page CRUD
# ---------------------------------------------------------------------------

def add_page(user_id, title, html_content="", page_type="profile", is_published=0):
    conn = get_connection()
    now = _now()
    cursor = conn.execute(
        "INSERT INTO pages (user_id, title, html_content, page_type, is_published, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, title, html_content, page_type, is_published, now, now),
    )
    conn.commit()
    page_id = cursor.lastrowid
    conn.close()
    return page_id


def get_page_by_id(page_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone()
    conn.close()
    return row


def get_pages_by_user(user_id, page_type=None):
    conn = get_connection()
    if page_type:
        rows = conn.execute(
            "SELECT * FROM pages WHERE user_id = ? AND page_type = ? ORDER BY updated_at DESC",
            (user_id, page_type),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM pages WHERE user_id = ? ORDER BY updated_at DESC", (user_id,)
        ).fetchall()
    conn.close()
    return rows


def get_all_published_pages(page_type=None):
    conn = get_connection()
    if page_type:
        rows = conn.execute(
            "SELECT * FROM pages WHERE is_published = 1 AND page_type = ? ORDER BY updated_at DESC",
            (page_type,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM pages WHERE is_published = 1 ORDER BY updated_at DESC"
        ).fetchall()
    conn.close()
    return rows


def get_published_pages_by_user(user_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM pages WHERE user_id = ? AND is_published = 1 ORDER BY updated_at DESC",
        (user_id,),
    ).fetchall()
    conn.close()
    return rows


def update_page(page_id, **kwargs):
    """Update page fields (title, html_content, is_published)."""
    allowed = {"title", "html_content", "is_published"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return
    fields["updated_at"] = _now()
    sets = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [page_id]
    conn = get_connection()
    conn.execute(f"UPDATE pages SET {sets} WHERE id = ?", values)
    conn.commit()
    conn.close()


def delete_page(page_id):
    conn = get_connection()
    conn.execute("DELETE FROM pages WHERE id = ?", (page_id,))
    conn.commit()
    conn.close()


def publish_page(page_id):
    update_page(page_id, is_published=1)


def unpublish_page(page_id):
    update_page(page_id, is_published=0)


def count_pages():
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) as cnt FROM pages").fetchone()
    conn.close()
    return row["cnt"] if row else 0


# ---------------------------------------------------------------------------
# Image CRUD
# ---------------------------------------------------------------------------

def add_image(user_id, filename, original_name, file_type, file_size=0):
    conn = get_connection()
    now = _now()
    cursor = conn.execute(
        "INSERT INTO images (user_id, filename, original_name, file_type, file_size, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, filename, original_name, file_type, file_size, now),
    )
    conn.commit()
    image_id = cursor.lastrowid
    conn.close()
    return image_id


def get_images_by_user(user_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM images WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
    ).fetchall()
    conn.close()
    return rows


def get_image_by_id(image_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    conn.close()
    return row


def delete_image(image_id):
    conn = get_connection()
    row = conn.execute("SELECT filename FROM images WHERE id = ?", (image_id,)).fetchone()
    conn.execute("DELETE FROM images WHERE id = ?", (image_id,))
    conn.commit()
    conn.close()
    return row["filename"] if row else None


def count_images_by_user(user_id):
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) as cnt FROM images WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return row["cnt"] if row else 0


def get_all_images():
    conn = get_connection()
    rows = conn.execute(
        "SELECT i.*, u.username, u.display_name FROM images i "
        "JOIN users u ON i.user_id = u.id ORDER BY i.created_at DESC"
    ).fetchall()
    conn.close()
    return rows


# ---------------------------------------------------------------------------
# Friendship CRUD
# ---------------------------------------------------------------------------

def add_friend(user_id, friend_id):
    """Send a friend request. Returns friendship id or None if already exists."""
    conn = get_connection()
    now = _now()
    try:
        cursor = conn.execute(
            "INSERT INTO friendships (user_id, friend_id, status, created_at) VALUES (?, ?, 'pending', ?)",
            (user_id, friend_id, now),
        )
        conn.commit()
        fid = cursor.lastrowid
        conn.close()
        return fid
    except sqlite3.IntegrityError:
        conn.close()
        return None


def get_friends(user_id):
    """Get accepted friends (both directions)."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT u.* FROM users u JOIN friendships f ON "
        "((f.user_id = ? AND f.friend_id = u.id) OR (f.friend_id = ? AND f.user_id = u.id)) "
        "WHERE f.status = 'accepted'",
        (user_id, user_id),
    ).fetchall()
    conn.close()
    return rows


def get_friend_requests(user_id):
    """Get pending friend requests sent TO this user."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT f.*, u.username, u.display_name FROM friendships f "
        "JOIN users u ON f.user_id = u.id "
        "WHERE f.friend_id = ? AND f.status = 'pending' ORDER BY f.created_at DESC",
        (user_id,),
    ).fetchall()
    conn.close()
    return rows


def accept_friend_request(friendship_id):
    conn = get_connection()
    conn.execute("UPDATE friendships SET status = 'accepted' WHERE id = ?", (friendship_id,))
    conn.commit()
    conn.close()


def remove_friend(friendship_id):
    conn = get_connection()
    conn.execute("DELETE FROM friendships WHERE id = ?", (friendship_id,))
    conn.commit()
    conn.close()


def is_friend(user_id, friend_id):
    """Check if two users are accepted friends (either direction)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM friendships WHERE "
        "((user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)) "
        "AND status = 'accepted'",
        (user_id, friend_id, friend_id, user_id),
    ).fetchone()
    conn.close()
    return row["cnt"] > 0 if row else False


def get_friendship_id(user_id, friend_id):
    """Get the friendship record between two users (either direction)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM friendships WHERE "
        "(user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)",
        (user_id, friend_id, friend_id, user_id),
    ).fetchone()
    conn.close()
    return row


# ---------------------------------------------------------------------------
# Moderation CRUD
# ---------------------------------------------------------------------------

def flag_page(page_id, flagged_by, reason=""):
    conn = get_connection()
    now = _now()
    cursor = conn.execute(
        "INSERT INTO moderation_flags (page_id, flagged_by, reason, status, created_at) "
        "VALUES (?, ?, ?, 'pending', ?)",
        (page_id, flagged_by, reason, now),
    )
    conn.commit()
    flag_id = cursor.lastrowid
    conn.close()
    return flag_id


def get_all_flags():
    conn = get_connection()
    rows = conn.execute(
        "SELECT mf.*, p.title as page_title, u.username as flagged_by_username "
        "FROM moderation_flags mf "
        "JOIN pages p ON mf.page_id = p.id "
        "JOIN users u ON mf.flagged_by = u.id "
        "ORDER BY mf.created_at DESC"
    ).fetchall()
    conn.close()
    return rows


def get_flags_by_status(status):
    conn = get_connection()
    rows = conn.execute(
        "SELECT mf.*, p.title as page_title, u.username as flagged_by_username "
        "FROM moderation_flags mf "
        "JOIN pages p ON mf.page_id = p.id "
        "JOIN users u ON mf.flagged_by = u.id "
        "WHERE mf.status = ? ORDER BY mf.created_at DESC",
        (status,),
    ).fetchall()
    conn.close()
    return rows


def resolve_flag(flag_id, status):
    """status: 'approved', 'removed', or 'dismissed'"""
    conn = get_connection()
    conn.execute("UPDATE moderation_flags SET status = ? WHERE id = ?", (status, flag_id))
    conn.commit()
    conn.close()


def get_flagged_page_ids():
    """Get page IDs that have pending flags."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT DISTINCT page_id FROM moderation_flags WHERE status = 'pending'"
    ).fetchall()
    conn.close()
    return [r["page_id"] for r in rows]


# ---------------------------------------------------------------------------
# Settings CRUD
# ---------------------------------------------------------------------------

def get_setting(key, default=None):
    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key, value):
    conn = get_connection()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )
    conn.commit()
    conn.close()


def get_all_settings():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def seed_database():
    """Seed the database with an instructor + 5 sample students + content."""
    # Only seed if no users exist
    if count_users() > 0:
        return

    # -- Instructor --
    teacher_id = add_user(
        username="teacher",
        display_name="Ms. Code",
        password_hash=generate_password_hash("teach123"),
        role="teacher",
    )

    # -- Sample students --
    students = [
        ("alex", "Alex the Coder", "supersecret"),
        ("sam", "Sam the Builder", "supersecret"),
        ("jordan", "Jordan Pixel", "supersecret"),
        ("casey", "Casey Bits", "supersecret"),
        ("maya", "Maya Mouse", "supersecret"),
    ]
    student_ids = []
    for username, display_name, password in students:
        sid = add_user(
            username=username,
            display_name=display_name,
            password_hash=generate_password_hash(password),
            role="student",
        )
        student_ids.append(sid)

    # -- Profile pages --
    profiles = [
        ("alex", "Alex's Awesome Page", "<h1>Hi, I'm Alex!</h1><p>I love coding and gaming.</p><img src='https://via.placeholder.com/200'>"),
        ("sam", "Sam's Space", "<h1>Welcome to Sam's Page</h1><p>Building games is my favorite!</p>"),
        ("jordan", "Jordan's World", "<h1>Jordan here</h1><p>Pixel art is my thing.</p>"),
        ("casey", "Casey's Corner", "<h1>Hello from Casey</h1><p>I'm learning HTML and it's fun!</p>"),
        ("maya", "Maya's Meadow", "<h1>Hi, I'm Maya</h1><p>I like making things with code.</p>"),
    ]
    for username, title, html in profiles:
        user = get_user_by_username(username)
        if user:
            add_page(user["id"], title, html, page_type="profile", is_published=1)

    # -- Game pages --
    games = [
        ("alex", "Click the Button!", """<h1>Click the Button!</h1>
<button onclick="alert('You clicked me!')">Click Me!</button>
<p>See how many times you can click!</p>"""),
        ("sam", "Color Changer", """<h1>Color Changer</h1>
<p>Click the box to change its color!</p>
<div id="box" style="width:200px;height:200px;background:red;cursor:pointer;"
     onclick="this.style.background=['red','blue','green','yellow','purple'][Math.floor(Math.random()*5)]">
</div>"""),
    ]
    for username, title, html in games:
        user = get_user_by_username(username)
        if user:
            add_page(user["id"], title, html, page_type="game", is_published=1)

    # -- Friendships: alex <-> sam, alex <-> jordan, sam <-> casey --
    add_friend(student_ids[0], student_ids[1])  # alex -> sam
    accept_friend_request(1)
    add_friend(student_ids[0], student_ids[2])  # alex -> jordan
    accept_friend_request(2)
    add_friend(student_ids[1], student_ids[3])  # sam -> casey
    accept_friend_request(3)

    # -- Default settings --
    set_setting("max_students", str(MAX_STUDENTS))
    set_setting("allow_gifs", "true")
    set_setting("allow_game_uploads", "true")


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _now():
    """Return ISO 8601 UTC timestamp. Avoids deprecated datetime.utcnow()."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_database()
    seed_database()
    print(f"Database initialized at {DATABASE_PATH}")
    print(f"Users: {count_users()}, Pages: {count_pages()}")