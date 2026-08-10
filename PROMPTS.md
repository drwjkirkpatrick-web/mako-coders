# Mako-Coders — 30 Testable Build Prompts

> A Flask-based HTML profile + game builder for student coders aged 10–17.
> Micro:Bit-style split-screen editor: code on the left, live preview on the right.

## Project Overview

A local school coding platform where students build HTML profile pages and
HTML games, share them with classmates, and learn HTML/CSS/JS by doing.
The instructor can see and moderate all pages. No modern social feed — just
your friends' pages and their creations.

**Target audience:** Students aged 10–17, instructor-moderated classroom.
**Capacity:** Up to 100 students.
**Tech stack:** Flask, SQLite, vanilla JS, no external CDNs required.

---

## Phase 1: Foundation (Prompts 1–8)

### Prompt 01: Project Skeleton & Dependencies
**What to build:** `requirements.txt` with Flask, `.gitignore` for
`venv/`, `__pycache__/`, `*.db`, `static/uploads/*`, `data/`. Create
the directory structure.
**Test:** `pip install -r requirements.txt` succeeds. Directory
structure matches expected layout.

### Prompt 02: Database Schema
**What to build:** `database.py` with SQLite schema for: `users`
(id, username, display_name, password_hash, role, avatar_path,
created_at), `pages` (id, user_id, title, html_content, page_type,
is_published, created_at, updated_at), `images` (id, user_id,
filename, original_name, file_type, file_size, created_at),
`friendships` (id, user_id, friend_id, status, created_at),
`moderation_flags` (id, page_id, flagged_by, reason, status,
created_at).
**Test:** `init_database()` creates all tables. `PRAGMA table_info`
confirms all columns exist.

### Prompt 03: User CRUD Functions
**What to build:** `add_user()`, `get_user_by_id()`,
`get_user_by_username()`, `get_all_users()`, `update_user()`,
`delete_user()`, `count_users()` in `database.py`.
**Test:** Create a user, fetch by ID and username, update display
name, count users, delete user.

### Prompt 04: Page CRUD Functions
**What to build:** `add_page()`, `get_page_by_id()`,
`get_pages_by_user()`, `get_all_published_pages()`,
`get_published_pages_by_type()`, `update_page()`, `delete_page()`,
`publish_page()`, `unpublish_page()` in `database.py`.
**Test:** Create a profile page and a game page, fetch by user,
publish/unpublish, update content, delete.

### Prompt 05: Image Upload Functions
**What to build:** `add_image()`, `get_images_by_user()`,
`get_image_by_id()`, `delete_image()`, `count_images_by_user()`
in `database.py`. Allowed extensions: png, jpg, jpeg, gif, webp.
**Test:** Add image record, fetch by user, delete, count.

### Prompt 06: Friendship Functions
**What to build:** `add_friend()`, `get_friends()`,
`get_friend_requests()`, `accept_friend_request()`,
`remove_friend()`, `is_friend()` in `database.py`.
**Test:** Send friend request, accept, verify is_friend returns
true, list friends, remove friend.

### Prompt 07: Moderation Functions
**What to build:** `flag_page()`, `get_all_flags()`,
`get_flags_by_status()`, `resolve_flag()`, `get_flagged_pages()`
in `database.py`.
**Test:** Flag a page, fetch pending flags, resolve as approved/
removed, verify status changes.

### Prompt 08: Database Seeding
**What to build:** `seed_database()` that creates: 1 instructor
account (admin role), 5 sample students with profile pages,
2 sample game pages, and 3 friendships. Default instructor
credentials: username `teacher`, password `teach123`.
**Test:** `seed_database()` populates all tables. `count_users()`
returns 6. Published pages exist.

---

## Phase 2: Flask Application (Prompts 9–16)

### Prompt 09: Flask App & Configuration
**What to build:** `app.py` with Flask app, secret key, upload
config, `init_database()` call on startup, `seed_database()` if
empty. Debug mode via env var `FLASK_DEBUG=1`.
**Test:** `app.test_client()` GET `/` returns 200. Database
initializes on first run.

### Prompt 10: Authentication System
**What to build:** `/login`, `/logout`, `/register` routes.
Session-based auth with `login_required` and `role_required`
decorators. `session.clear()` on login. Werkzeug password hashing.
**Test:** Register a student, login, access protected route,
logout, verify session cleared.

### Prompt 11: Student Registration
**What to build:** `/register` route with form: username,
display_name, password, confirm_password. Validate: unique
username, 3+ char username, 6+ char password. Auto-assign
`student` role. Max 100 students enforced.
**Test:** Register new student, duplicate username rejected,
short password rejected, 101st student rejected.

### Prompt 12: Profile Page Editor (Split-Screen)
**What to build:** `/editor/profile` route + template. Split-screen
layout: HTML code textarea on left, live preview iframe on right.
Auto-update preview on keystroke (debounced 500ms). Save button
saves to DB. Load existing page content if it exists.
**Test:** GET `/editor/profile` returns 200 with editor form.
POST saves HTML content. Preview iframe present in HTML.

### Prompt 13: Game Page Editor (Split-Screen)
**What to build:** `/editor/game` route + template. Same split-screen
layout as profile editor but for HTML games. Auto-update preview.
Save button. List of student's game pages in sidebar.
**Test:** GET `/editor/game` returns 200. POST saves game HTML.
Preview iframe present.

### Prompt 14: Image Upload Route
**What to build:** `/upload` route accepting multipart form with
image file. Validate extension (png/jpg/jpeg/gif/webp), max 5MB.
Save with timestamped secure filename. Create `images` record.
Return JSON response with file path.
**Test:** Upload a PNG, verify file saved to `static/uploads/`,
verify DB record created. Upload invalid extension rejected.

### Prompt 15: Friends System Routes
**What to build:** `/friends` route showing friend list + pending
requests. `/friends/add/<id>` sends request. `/friends/accept/<id>`
accepts. `/friends/remove/<id>` removes. Only see friends' pages
in gallery.
**Test:** Send friend request, accept, verify friend list shows
both users. Remove friend, verify list updates.

### Prompt 16: Student Gallery
**What to build:** `/gallery` route showing published profile pages
and games from friends. Cards with thumbnail, title, author, link.
Filter by page_type (profile/game). No external feed — only
friends' content.
**Test:** GET `/gallery` returns 200. Published pages from
friends appear. Non-friend pages do not appear.

---

## Phase 3: Instructor & Moderation (Prompts 17–22)

### Prompt 17: Instructor Dashboard
**What to build:** `/teacher` route (role_required `teacher`).
Shows: all students (count, list), all pages (count, list with
author), all flags (pending count), all images (count). Links
to moderate each.
**Test:** Login as teacher, GET `/teacher` returns 200. Student
role redirected. All sections present in HTML.

### Prompt 18: Page Moderation
**What to build:** `/teacher/page/<id>` route showing any student's
page content in the split-screen editor (read-only or editable).
Flag button. Publish/unpublish toggle. Delete button.
**Test:** Teacher views any page, flags it, toggles publish,
deletes. Student cannot access this route.

### Prompt 19: Student Management
**What to build:** `/teacher/students` route listing all students
with their page count, image count, friend count. Reset password
button. Delete student button (cascades to pages, images).
**Test:** Teacher sees all 6 seeded students. Reset password
works. Delete student removes their pages and images.

### Prompt 20: Moderation Queue
**What to build:** `/teacher/flags` route showing all flagged
pages with reason, flagged_by, status. Approve button (keeps page
published), Remove button (unpublishes page), Dismiss button
(clears flag).
**Test:** Flag a page as student, teacher sees it in queue.
Approve keeps it published. Remove unpublishes it.

### Prompt 21: Image Moderation
**What to build:** `/teacher/images` route showing all uploaded
images with uploader name, file type, size, upload date. Delete
button removes file and DB record.
**Test:** Upload image as student, teacher sees it in image list,
delete removes file from disk and DB.

### Prompt 22: Class Settings
**What to build:** `/teacher/settings` route with: max students
toggle (default 100), allow GIFs toggle, allow game uploads toggle.
Settings stored in a `settings` table.
**Test:** Teacher changes max students to 50, verify enforced
on registration. Toggle GIFs off, verify GIF upload rejected.

---

## Phase 4: Student Experience (Prompts 23–28)

### Prompt 23: Student Dashboard
**What to build:** `/dashboard` route for students showing: my
profile page (edit link), my games (list + new game button), my
images (gallery + upload button), my friends (count + manage
link), my pending friend requests (count).
**Test:** Login as student, GET `/dashboard` returns 200. All
sections present. Counts are accurate.

### Prompt 24: View Friend's Profile
**What to build:** `/profile/<username>` route showing a student's
published profile page rendered as HTML. Only friends (or teacher)
can view. Shows link to their games.
**Test:** View friend's profile returns 200 with their HTML
rendered. Non-friend returns 403.

### Prompt 25: Play Friend's Game
**What to build:** `/play/<page_id>` route showing a published game
page rendered as full-screen HTML. Only friends (or teacher) can
play. "Back to Gallery" button.
**Test:** Play friend's game returns 200 with game HTML rendered.
Non-friend returns 403. Unpublished game returns 404.

### Prompt 26: Image Gallery for Student
**What to build:** `/my-images` route showing student's uploaded
images in a grid. Upload button. Delete button per image. Images
display with file type badge (IMG/GIF).
**Test:** Upload images, GET `/my-images` returns 200, images
appear in grid, delete removes image.

### Prompt 27: Profile Preview Mode
**What to build:** `/preview/profile` route that renders the
current unsaved HTML from the editor session in a full page (not
split screen). "Back to Editor" button. Useful for testing
responsive layouts.
**Test:** Save HTML in session, GET `/preview/profile` returns
200 with rendered HTML.

### Prompt 28: Game Library
**What to build:** `/games` route showing all published games from
friends in a card grid. Each card: game title, author, play button.
Sort by newest first. Filter by friend name.
**Test:** GET `/games` returns 200. Published games from friends
appear. Non-friend games don't appear.

---

## Phase 5: Polish & Testing (Prompts 29–30)

### Prompt 29: CSS & Kid-Friendly UI
**What to build:** `static/css/style.css` with: bright, friendly
color scheme (blues, greens, oranges), large readable fonts
(min 16px body), big buttons (min 44px touch target), responsive
split-screen (stacks vertically on mobile), colorful nav bar,
card-based gallery, emoji icons for navigation (🏠 🎮 👥 📤 ⚙️).
Print-friendly CSS for teacher reports.
**Test:** CSS file loads on all pages. Split-screen works on
desktop (side-by-side) and mobile (stacked). Buttons are large
enough for touch.

### Prompt 30: Test Suite
**What to build:** `tests/test_mako_coders.py` with pytest
tests covering: database CRUD (users, pages, images, friendships,
flags), auth flow (register, login, logout, role check), page
editor (save, load, publish), image upload (valid/invalid),
friend system (request, accept, remove), moderation (flag,
resolve), gallery (friends-only visibility), teacher routes
(role gate), 100-student capacity, settings enforcement.
**Test:** `python -m pytest tests/ -v` — all tests pass. Coverage
of all major routes and DB functions.

---

## Dependency Table

```
01 (skeleton) → 02 (schema) → 03 (user CRUD) → 04 (page CRUD)
04 → 05 (image CRUD) → 06 (friend CRUD) → 07 (moderation CRUD)
03+04+05+06+07 → 08 (seeding)
08 → 09 (Flask app) → 10 (auth) → 11 (registration)
10+11 → 12 (profile editor) → 13 (game editor)
05 → 14 (image upload route)
06 → 15 (friends routes) → 16 (gallery)
08+10 → 17 (teacher dashboard) → 18 (page moderation)
17 → 19 (student mgmt) → 20 (flag queue) → 21 (image mod) → 22 (settings)
11+12+13 → 23 (student dashboard)
16 → 24 (view profile) → 25 (play game)
14 → 26 (image gallery)
12 → 27 (preview mode)
16 → 28 (game library)
09 → 29 (CSS) → 30 (tests)
```

## Testing Strategy

1. **Unit tests:** Database CRUD functions tested directly with
   temp-file SQLite databases (not `:memory:` — see skill pitfalls).
2. **Integration tests:** Flask test client for route testing —
   register, login, create page, upload image, friend flow.
3. **Role tests:** Verify student cannot access `/teacher/*` routes
   and teacher can access everything.
4. **Capacity test:** Register 100 students, verify 101st rejected.
5. **Visibility test:** Non-friend pages don't appear in gallery.