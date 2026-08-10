"""
app.py -- Flask application for Mako-Coders.

A school coding platform where students build HTML profile pages and games,
share them with friends, and learn HTML/CSS/JS. The instructor can see and
moderate all pages.

WHY: This app is designed for students aged 10-17. The UI is simple, bright,
and the split-screen editor (code on left, live preview on right) makes it
easy to see what your code does.

Routes:
  /                        -- Home (welcome + login/register links)
  /login                   -- Login
  /logout                  -- Logout
  /register                -- Student registration
  /dashboard               -- Student dashboard
  /editor/profile          -- Profile page editor (split-screen)
  /editor/game             -- Game page editor (split-screen)
  /editor/game/<page_id>   -- Edit existing game
  /preview/profile         -- Full-page profile preview
  /my-images               -- Student image gallery
  /upload                  -- Image upload (AJAX)
  /friends                 -- Friend list + requests
  /friends/add/<id>        -- Send friend request
  /friends/accept/<id>    -- Accept friend request
  /friends/remove/<id>     -- Remove friend
  /gallery                 -- Friends' published pages
  /games                   -- Friends' published games
  /profile/<username>     -- View a friend's profile
  /play/<page_id>          -- Play a friend's game
  /teacher                 -- Teacher dashboard
  /teacher/page/<id>       -- View/moderate a page
  /teacher/students        -- Student management
  /teacher/flags           -- Moderation queue
  /teacher/images          -- Image moderation
  /teacher/settings        -- Class settings
"""

import os
from functools import wraps
from datetime import datetime, timezone

from flask import (
    Flask, render_template, request, redirect, url_for, session,
    flash, jsonify, send_from_directory, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

import database as db

# ---------------------------------------------------------------------------
# App Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "mako-coders-dev-key-change-in-prod")
app.config["UPLOAD_FOLDER"] = db.UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = db.MAX_FILE_SIZE + 1024  # slight buffer

# ---------------------------------------------------------------------------
# Auth Decorators
# ---------------------------------------------------------------------------

def login_required(f):
    """Redirect to login if not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def role_required(min_role):
    """Require a minimum role: student < teacher."""
    role_order = {"student": 0, "teacher": 1}
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            current = session.get("role", "student")
            if role_order.get(current, 0) < role_order.get(min_role, 0):
                flash("You don't have permission to access that page.", "error")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)
        return decorated
    return decorator


# ---------------------------------------------------------------------------
# Context Processor -- inject current_user into every template
# ---------------------------------------------------------------------------

@app.context_processor
def inject_user():
    """Make current_user available in all templates."""
    if "user_id" in session:
        user = db.get_user_by_id(session["user_id"])
        return {"current_user": user}
    return {"current_user": None}


# ---------------------------------------------------------------------------
# Routes -- Public
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Home page: welcome + links to login or register."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Routes -- Authentication
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = db.get_user_by_username(username)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()  # Prevent session fixation
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            session["username"] = user["username"]
            flash(f"Welcome back, {user['display_name']}!", "success")
            if user["role"] == "teacher":
                return redirect(url_for("teacher_dashboard"))
            return redirect(url_for("dashboard"))
        flash("Wrong username or password. Try again!", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You've been logged out. See you next time!", "info")
    return redirect(url_for("index"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        display_name = request.form.get("display_name", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        # Validation
        if len(username) < 3:
            flash("Username must be at least 3 characters long.", "error")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("register.html")
        if password != confirm:
            flash("Passwords don't match. Try again!", "error")
            return render_template("register.html")
        if db.get_user_by_username(username):
            flash("That username is taken. Pick another one!", "error")
            return render_template("register.html")

        # Enforce max students
        max_students = int(db.get_setting("max_students", str(db.MAX_STUDENTS)))
        if db.count_students() >= max_students:
            flash("Sorry, the class is full! Ask your teacher for help.", "error")
            return render_template("register.html")

        # Create student
        db.add_user(
            username=username,
            display_name=display_name or username,
            password_hash=generate_password_hash(password),
            role="student",
        )
        flash("Account created! Now log in with your new username.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


# ---------------------------------------------------------------------------
# Routes -- Student Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    user = db.get_user_by_id(user_id)
    profile_pages = db.get_pages_by_user(user_id, "profile")
    game_pages = db.get_pages_by_user(user_id, "game")
    images = db.get_images_by_user(user_id)
    friends = db.get_friends(user_id)
    friend_requests = db.get_friend_requests(user_id)
    return render_template(
        "dashboard.html",
        user=user,
        profile_pages=profile_pages,
        game_pages=game_pages,
        images=images,
        friends=friends,
        friend_requests=friend_requests,
    )


# ---------------------------------------------------------------------------
# Routes -- Split-Screen Editors
# ---------------------------------------------------------------------------

@app.route("/editor/profile")
@login_required
def edit_profile():
    """Profile page editor: code on left, live preview on right."""
    user_id = session["user_id"]
    pages = db.get_pages_by_user(user_id, "profile")
    # Get or create the student's main profile page
    if pages:
        page = pages[0]
    else:
        # Create a starter profile page
        starter_html = """<h1>Hi, I'm [Your Name]!</h1>
<p>Welcome to my page!</p>
<p>I'm learning to code.</p>"""
        page_id = db.add_page(user_id, "My Profile", starter_html, "profile", is_published=0)
        page = db.get_page_by_id(page_id)
    return render_template("editor.html", page=page, page_type="profile")


@app.route("/editor/profile/save", methods=["POST"])
@login_required
def save_profile():
    user_id = session["user_id"]
    html_content = request.form.get("html_content", "")
    title = request.form.get("title", "My Profile")
    pages = db.get_pages_by_user(user_id, "profile")
    if pages:
        db.update_page(pages[0]["id"], title=title, html_content=html_content)
    else:
        db.add_page(user_id, title, html_content, "profile")
    return jsonify({"status": "ok", "message": "Saved!"})


@app.route("/editor/profile/publish", methods=["POST"])
@login_required
def publish_profile():
    user_id = session["user_id"]
    pages = db.get_pages_by_user(user_id, "profile")
    if pages:
        db.publish_page(pages[0]["id"])
        return jsonify({"status": "ok", "message": "Published! Your friends can see it now."})
    return jsonify({"status": "error", "message": "No profile page to publish."}), 404


@app.route("/editor/profile/unpublish", methods=["POST"])
@login_required
def unpublish_profile():
    user_id = session["user_id"]
    pages = db.get_pages_by_user(user_id, "profile")
    if pages:
        db.unpublish_page(pages[0]["id"])
        return jsonify({"status": "ok", "message": "Unpublished. Only you can see it now."})
    return jsonify({"status": "error", "message": "No profile page."}), 404


@app.route("/editor/game")
@app.route("/editor/game/<int:page_id>")
@login_required
def edit_game(page_id=None):
    """Game page editor: code on left, live game preview on right."""
    user_id = session["user_id"]
    game_pages = db.get_pages_by_user(user_id, "game")

    if page_id:
        page = db.get_page_by_id(page_id)
        if not page or page["user_id"] != user_id:
            abort(404)
    else:
        # Create a new game page with starter template
        starter_html = """<h1>My Game</h1>
<p>Click the button to score a point!</p>
<p>Score: <span id="score">0</span></p>
<button onclick="score()">Click Me!</button>
<script>
let points = 0;
function score() {
    points = points + 1;
    document.getElementById('score').textContent = points;
}
</script>"""
        page_id = db.add_page(user_id, "My New Game", starter_html, "game", is_published=0)
        page = db.get_page_by_id(page_id)

    return render_template("editor.html", page=page, page_type="game", game_pages=game_pages)


@app.route("/editor/game/save", methods=["POST"])
@login_required
def save_game():
    user_id = session["user_id"]
    page_id = request.form.get("page_id", type=int)
    html_content = request.form.get("html_content", "")
    title = request.form.get("title", "My Game")
    page = db.get_page_by_id(page_id)
    if not page or page["user_id"] != user_id:
        return jsonify({"status": "error", "message": "Not your page!"}), 403
    db.update_page(page_id, title=title, html_content=html_content)
    return jsonify({"status": "ok", "message": "Game saved!"})


@app.route("/editor/game/publish", methods=["POST"])
@login_required
def publish_game():
    user_id = session["user_id"]
    page_id = request.form.get("page_id", type=int)
    page = db.get_page_by_id(page_id)
    if not page or page["user_id"] != user_id:
        return jsonify({"status": "error", "message": "Not your page!"}), 403
    db.publish_page(page_id)
    return jsonify({"status": "ok", "message": "Published! Your friends can play it now."})


@app.route("/editor/game/unpublish", methods=["POST"])
@login_required
def unpublish_game():
    user_id = session["user_id"]
    page_id = request.form.get("page_id", type=int)
    page = db.get_page_by_id(page_id)
    if not page or page["user_id"] != user_id:
        return jsonify({"status": "error", "message": "Not your page!"}), 403
    db.unpublish_page(page_id)
    return jsonify({"status": "ok", "message": "Unpublished."})


@app.route("/editor/game/delete", methods=["POST"])
@login_required
def delete_game():
    user_id = session["user_id"]
    page_id = request.form.get("page_id", type=int)
    page = db.get_page_by_id(page_id)
    if not page or page["user_id"] != user_id:
        return jsonify({"status": "error", "message": "Not your page!"}), 403
    db.delete_page(page_id)
    return jsonify({"status": "ok", "message": "Game deleted."})


# ---------------------------------------------------------------------------
# Routes -- Preview
# ---------------------------------------------------------------------------

@app.route("/preview/profile")
@login_required
def preview_profile():
    """Full-page preview of current profile (from DB, not session)."""
    user_id = session["user_id"]
    pages = db.get_pages_by_user(user_id, "profile")
    if not pages:
        return redirect(url_for("edit_profile"))
    return render_template("preview.html", page=pages[0], page_type="profile")


# ---------------------------------------------------------------------------
# Routes -- Image Upload
# ---------------------------------------------------------------------------

@app.route("/upload", methods=["POST"])
@login_required
def upload_image():
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "No file selected."}), 400
    file = request.files["file"]
    if not file.filename:
        return jsonify({"status": "error", "message": "No file selected."}), 400

    # Check extension
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in db.ALLOWED_EXTENSIONS:
        return jsonify({"status": "error", "message": f"Only these file types are allowed: {', '.join(db.ALLOWED_EXTENSIONS)}"}), 400

    # Check GIF setting
    if ext == "gif":
        allow_gifs = db.get_setting("allow_gifs", "true") == "true"
        if not allow_gifs:
            return jsonify({"status": "error", "message": "GIFs are not allowed right now."}), 400

    # Save file
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_name = secure_filename(file.filename)
    filename = f"{timestamp}_{safe_name}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)
    file_size = os.path.getsize(filepath)

    # Save DB record
    image_id = db.add_image(
        user_id=session["user_id"],
        filename=filename,
        original_name=safe_name,
        file_type=ext,
        file_size=file_size,
    )
    return jsonify({
        "status": "ok",
        "message": "Image uploaded!",
        "image_id": image_id,
        "filename": filename,
        "url": f"/static/uploads/{filename}",
    })


@app.route("/my-images")
@login_required
def my_images():
    user_id = session["user_id"]
    images = db.get_images_by_user(user_id)
    return render_template("my_images.html", images=images)


@app.route("/delete-image", methods=["POST"])
@login_required
def delete_image():
    image_id = request.form.get("image_id", type=int)
    image = db.get_image_by_id(image_id)
    if not image or image["user_id"] != session["user_id"]:
        return jsonify({"status": "error", "message": "Not your image!"}), 403
    filename = db.delete_image(image_id)
    if filename:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        if os.path.exists(filepath):
            os.remove(filepath)
    return jsonify({"status": "ok", "message": "Image deleted."})


# ---------------------------------------------------------------------------
# Routes -- Friends
# ---------------------------------------------------------------------------

@app.route("/friends")
@login_required
def friends():
    user_id = session["user_id"]
    my_friends = db.get_friends(user_id)
    requests = db.get_friend_requests(user_id)
    all_students = db.get_all_students()
    # Filter out self and existing friends
    friend_ids = {f["id"] for f in my_friends}
    potential_friends = [s for s in all_students if s["id"] != user_id and s["id"] not in friend_ids]
    return render_template("friends.html", friends=my_friends, requests=requests, potential_friends=potential_friends)


@app.route("/friends/add/<int:user_id>")
@login_required
def add_friend(user_id):
    my_id = session["user_id"]
    if user_id == my_id:
        flash("You can't be friends with yourself!", "error")
        return redirect(url_for("friends"))
    result = db.add_friend(my_id, user_id)
    if result:
        flash("Friend request sent!", "success")
    else:
        flash("You already sent a request to that person.", "info")
    return redirect(url_for("friends"))


@app.route("/friends/accept/<int:friendship_id>")
@login_required
def accept_friend(friendship_id):
    db.accept_friend_request(friendship_id)
    flash("You're now friends!", "success")
    return redirect(url_for("friends"))


@app.route("/friends/remove/<int:friendship_id>")
@login_required
def remove_friend(friendship_id):
    db.remove_friend(friendship_id)
    flash("Friend removed.", "info")
    return redirect(url_for("friends"))


# ---------------------------------------------------------------------------
# Routes -- Gallery & Viewing
# ---------------------------------------------------------------------------

@app.route("/gallery")
@login_required
def gallery():
    """Show published profile pages from friends only."""
    user_id = session["user_id"]
    friends = db.get_friends(user_id)
    friend_ids = [f["id"] for f in friends]
    pages = []
    for fid in friend_ids:
        friend = db.get_user_by_id(fid)
        friend_pages = db.get_published_pages_by_user(fid)
        for p in friend_pages:
            if p["page_type"] == "profile":
                p_dict = dict(p)
                p_dict["author_name"] = friend["display_name"] if friend else "Unknown"
                p_dict["author_username"] = friend["username"] if friend else "unknown"
                pages.append(p_dict)
    # Sort by updated_at desc
    pages.sort(key=lambda p: p["updated_at"], reverse=True)
    return render_template("gallery.html", pages=pages, friends=friends, page_type="profile")


@app.route("/games")
@login_required
def games():
    """Show published games from friends only."""
    user_id = session["user_id"]
    friends = db.get_friends(user_id)
    friend_ids = [f["id"] for f in friends]
    games_list = []
    for fid in friend_ids:
        friend = db.get_user_by_id(fid)
        friend_pages = db.get_published_pages_by_user(fid)
        for p in friend_pages:
            if p["page_type"] == "game":
                p_dict = dict(p)
                p_dict["author_name"] = friend["display_name"] if friend else "Unknown"
                p_dict["author_username"] = friend["username"] if friend else "unknown"
                games_list.append(p_dict)
    games_list.sort(key=lambda p: p["updated_at"], reverse=True)
    return render_template("gallery.html", pages=games_list, friends=friends, page_type="game")


@app.route("/profile/<username>")
@login_required
def view_profile(username):
    """View a friend's published profile page."""
    page_user = db.get_user_by_username(username)
    if not page_user:
        abort(404)
    # Only friends or teacher can view
    if session["role"] != "teacher" and not db.is_friend(session["user_id"], page_user["id"]):
        abort(403)
    pages = db.get_published_pages_by_user(page_user["id"])
    profile_page = None
    for p in pages:
        if p["page_type"] == "profile":
            profile_page = p
            break
    if not profile_page:
        flash(f"{page_user['display_name']} hasn't published a profile yet.", "info")
        return redirect(url_for("gallery"))
    return render_template("view_page.html", page=profile_page, page_user=page_user, page_type="profile")


@app.route("/play/<int:page_id>")
@login_required
def play_game(page_id):
    """Play a friend's published game."""
    page = db.get_page_by_id(page_id)
    if not page or not page["is_published"]:
        abort(404)
    page_user = db.get_user_by_id(page["user_id"])
    # Only friends or teacher can play
    if session["role"] != "teacher" and not db.is_friend(session["user_id"], page["user_id"]):
        abort(403)
    return render_template("view_page.html", page=page, page_user=page_user, page_type="game")


# ---------------------------------------------------------------------------
# Routes -- Teacher Dashboard
# ---------------------------------------------------------------------------

@app.route("/teacher")
@role_required("teacher")
def teacher_dashboard():
    students = db.get_all_students()
    all_pages = []
    for s in students:
        student_pages = db.get_pages_by_user(s["id"])
        for p in student_pages:
            p_with_user = dict(p)
            p_with_user["author_name"] = s["display_name"]
            p_with_user["author_username"] = s["username"]
            all_pages.append(p_with_user)
    pending_flags = db.get_flags_by_status("pending")
    all_images = db.get_all_images()
    return render_template(
        "teacher_dashboard.html",
        students=students,
        pages=all_pages,
        flags=pending_flags,
        images=all_images,
    )


@app.route("/teacher/page/<int:page_id>")
@role_required("teacher")
def teacher_view_page(page_id):
    page = db.get_page_by_id(page_id)
    if not page:
        abort(404)
    page_user = db.get_user_by_id(page["user_id"])
    return render_template("teacher_view_page.html", page=page, page_user=page_user)


@app.route("/teacher/page/<int:page_id>/publish", methods=["POST"])
@role_required("teacher")
def teacher_publish_page(page_id):
    db.publish_page(page_id)
    return jsonify({"status": "ok"})


@app.route("/teacher/page/<int:page_id>/unpublish", methods=["POST"])
@role_required("teacher")
def teacher_unpublish_page(page_id):
    db.unpublish_page(page_id)
    return jsonify({"status": "ok"})


@app.route("/teacher/page/<int:page_id>/delete", methods=["POST"])
@role_required("teacher")
def teacher_delete_page(page_id):
    db.delete_page(page_id)
    return jsonify({"status": "ok"})


@app.route("/teacher/page/<int:page_id>/flag", methods=["POST"])
@role_required("teacher")
def teacher_flag_page(page_id):
    reason = request.form.get("reason", "")
    db.flag_page(page_id, session["user_id"], reason)
    return jsonify({"status": "ok"})


@app.route("/teacher/students")
@role_required("teacher")
def teacher_students():
    students = db.get_all_students()
    student_data = []
    for s in students:
        profile_pages = db.get_pages_by_user(s["id"], "profile")
        game_pages = db.get_pages_by_user(s["id"], "game")
        image_count = db.count_images_by_user(s["id"])
        friends = db.get_friends(s["id"])
        student_data.append({
            "user": s,
            "profile_count": len(profile_pages),
            "game_count": len(game_pages),
            "image_count": image_count,
            "friend_count": len(friends),
        })
    return render_template("teacher_students.html", students=student_data)


@app.route("/teacher/students/<int:user_id>/reset-password", methods=["POST"])
@role_required("teacher")
def teacher_reset_password(user_id):
    new_password = request.form.get("new_password", "newpass123")
    db.update_user(user_id, password_hash=generate_password_hash(new_password))
    return jsonify({"status": "ok", "message": f"Password reset to: {new_password}"})


@app.route("/teacher/students/<int:user_id>/delete", methods=["POST"])
@role_required("teacher")
def teacher_delete_student(user_id):
    # Delete their images from disk
    images = db.get_images_by_user(user_id)
    for img in images:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], img["filename"])
        if os.path.exists(filepath):
            os.remove(filepath)
    db.delete_user(user_id)
    return jsonify({"status": "ok"})


@app.route("/teacher/flags")
@role_required("teacher")
def teacher_flags():
    pending = db.get_flags_by_status("pending")
    resolved = db.get_flags_by_status("approved") + db.get_flags_by_status("removed") + db.get_flags_by_status("dismissed")
    return render_template("teacher_flags.html", pending=pending, resolved=resolved)


@app.route("/teacher/flags/<int:flag_id>/resolve", methods=["POST"])
@role_required("teacher")
def teacher_resolve_flag(flag_id):
    status = request.form.get("status", "dismissed")
    db.resolve_flag(flag_id, status)
    if status == "removed":
        # Also unpublish the page
        flag = db.get_all_flags()
        for f in flag:
            if f["id"] == flag_id:
                db.unpublish_page(f["page_id"])
                break
    return jsonify({"status": "ok"})


@app.route("/teacher/images")
@role_required("teacher")
def teacher_images():
    images = db.get_all_images()
    return render_template("teacher_images.html", images=images)


@app.route("/teacher/images/<int:image_id>/delete", methods=["POST"])
@role_required("teacher")
def teacher_delete_image(image_id):
    filename = db.delete_image(image_id)
    if filename:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        if os.path.exists(filepath):
            os.remove(filepath)
    return jsonify({"status": "ok"})


@app.route("/teacher/settings", methods=["GET", "POST"])
@role_required("teacher")
def teacher_settings():
    if request.method == "POST":
        max_students = request.form.get("max_students", "100")
        allow_gifs = "true" if request.form.get("allow_gifs") else "false"
        allow_game_uploads = "true" if request.form.get("allow_game_uploads") else "false"
        db.set_setting("max_students", max_students)
        db.set_setting("allow_gifs", allow_gifs)
        db.set_setting("allow_game_uploads", allow_game_uploads)
        flash("Settings saved!", "success")
        return redirect(url_for("teacher_settings"))
    settings = db.get_all_settings()
    return render_template("teacher_settings.html", settings=settings)


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    db.init_database()
    db.seed_database()
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=debug)