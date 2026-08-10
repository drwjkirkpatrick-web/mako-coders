/* ============================================================
   editor.js -- Split-screen editor logic for Mako-Coders
   Updates the live preview iframe as the student types HTML.
   Debounced at 500ms so it doesn't update on every keystroke.
   ============================================================ */

(function () {
    "use strict";

    // --- Get DOM elements ---
    var codeEditor = document.getElementById("codeEditor");
    var previewFrame = document.getElementById("previewFrame");
    var pageTitle = document.getElementById("page-title");
    var pageId = document.getElementById("pageId");
    var pageType = document.getElementById("pageType");

    // --- Debounce timer ---
    var updateTimer = null;

    // --- Update the live preview iframe ---
    function updatePreview() {
        if (!codeEditor || !previewFrame) return;
        var html = codeEditor.value;
        // Use srcdoc to inject HTML directly into the iframe
        previewFrame.srcdoc = html;
    }

    // --- Debounced update (wait 500ms after last keystroke) ---
    function debouncedUpdate() {
        if (updateTimer) clearTimeout(updateTimer);
        updateTimer = setTimeout(updatePreview, 500);
    }

    // --- Save the page via AJAX ---
    function savePage() {
        var html = codeEditor.value;
        var title = pageTitle ? pageTitle.value : "My Page";
        var saveUrl, formData;

        if (pageType && pageType.value === "game") {
            saveUrl = "/editor/game/save";
            formData = new FormData();
            formData.append("page_id", pageId.value);
            formData.append("html_content", html);
            formData.append("title", title);
        } else {
            saveUrl = "/editor/profile/save";
            formData = new FormData();
            formData.append("html_content", html);
            formData.append("title", title);
        }

        fetch(saveUrl, {
            method: "POST",
            body: formData
        })
        .then(function (resp) { return resp.json(); })
        .then(function (data) {
            if (data.status === "ok") {
                showSaveMessage(data.message, "success");
            } else {
                showSaveMessage(data.message, "error");
            }
        })
        .catch(function (err) {
            showSaveMessage("Could not save. Check your connection.", "error");
        });
    }

    // --- Publish / Unpublish profile ---
    function publishProfile() {
        fetch("/editor/profile/publish", { method: "POST" })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            alert(data.message);
            location.reload();
        });
    }

    function unpublishProfile() {
        fetch("/editor/profile/unpublish", { method: "POST" })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            alert(data.message);
            location.reload();
        });
    }

    // --- Publish / Unpublish / Delete game ---
    function publishGame() {
        var formData = new FormData();
        formData.append("page_id", pageId.value);
        fetch("/editor/game/publish", { method: "POST", body: formData })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            alert(data.message);
            location.reload();
        });
    }

    function unpublishGame() {
        var formData = new FormData();
        formData.append("page_id", pageId.value);
        fetch("/editor/game/unpublish", { method: "POST", body: formData })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            alert(data.message);
            location.reload();
        });
    }

    function deleteGame() {
        if (!confirm("Delete this game? This cannot be undone!")) return;
        var formData = new FormData();
        formData.append("page_id", pageId.value);
        fetch("/editor/game/delete", { method: "POST", body: formData })
        .then(function (r) { return r.json(); })
        .then(function (data) {
            alert(data.message);
            window.location.href = "/dashboard";
        });
    }

    // --- Show a temporary save message ---
    function showSaveMessage(message, type) {
        var msgDiv = document.createElement("div");
        msgDiv.className = "flash flash-" + (type === "success" ? "success" : "error");
        msgDiv.textContent = message;
        msgDiv.style.position = "fixed";
        msgDiv.style.top = "80px";
        msgDiv.style.right = "20px";
        msgDiv.style.zIndex = "9999";
        msgDiv.style.padding = "12px 20px";
        msgDiv.style.borderRadius = "8px";
        msgDiv.style.boxShadow = "0 4px 12px rgba(0,0,0,0.2)";
        document.body.appendChild(msgDiv);
        setTimeout(function () {
            if (msgDiv.parentNode) msgDiv.parentNode.removeChild(msgDiv);
        }, 2000);
    }

    // --- Tab key inserts spaces instead of changing focus ---
    if (codeEditor) {
        codeEditor.addEventListener("keydown", function (e) {
            if (e.key === "Tab") {
                e.preventDefault();
                var start = codeEditor.selectionStart;
                var end = codeEditor.selectionEnd;
                codeEditor.value = codeEditor.value.substring(0, start) + "  " + codeEditor.value.substring(end);
                codeEditor.selectionStart = codeEditor.selectionEnd = start + 2;
            }
        });
    }

    // --- Listen for keystrokes to update preview ---
    if (codeEditor) {
        codeEditor.addEventListener("input", debouncedUpdate);
    }

    // --- Initial preview on page load ---
    updatePreview();

    // --- Expose functions to window for onclick handlers ---
    window.savePage = savePage;
    window.publishProfile = publishProfile;
    window.unpublishProfile = unpublishProfile;
    window.publishGame = publishGame;
    window.unpublishGame = unpublishGame;
    window.deleteGame = deleteGame;

    // --- Auto-save every 30 seconds ---
    setInterval(function () {
        if (codeEditor && codeEditor.value.trim()) {
            savePage();
        }
    }, 30000);

})();