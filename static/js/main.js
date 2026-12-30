
let currentUser = null;
let currentPostId = null;
let editingPostId = null;
let authMode = "login";


async function api(url, method = "GET", data = null) {
    const options = { method, headers: {} };

    if (data !== null) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(data);
    }

    const response = await fetch(url, options);

    const result = await response.json().catch(() => ({
        error: "Unexpected server response."
    }));

    if (!response.ok) {
        throw new Error(result.error || "Something went wrong.");
    }

    return result;
}


function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}


function formatDate(value) {
    if (!value) return "Recently";

    const date = new Date(value.replace(" ", "T") + "Z");

    if (isNaN(date.getTime())) return value;

    return date.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric"
    });
}


function showToast(message) {
    const toast = document.getElementById("toast");

    toast.textContent = message;
    toast.classList.add("show");

    setTimeout(() => toast.classList.remove("show"), 3000);
}


function hideAllViews() {
    document.getElementById("homeView").style.display = "none";
    document.getElementById("detailView").style.display = "none";
    document.getElementById("editorView").style.display = "none";
}


function showHome() {
    hideAllViews();

    document.getElementById("homeView").style.display = "block";

    currentPostId = null;
    editingPostId = null;

    loadPosts();
    window.scrollTo(0, 0);
}


function scrollToPosts() {
    document.getElementById("postsSection").scrollIntoView({
        behavior: "smooth"
    });
}


// AUTHENTICATION

function openAuth(mode) {
    authMode = mode;

    const isRegister = mode === "register";

    document.getElementById("authHeading").textContent =
        isRegister ? "Join Inkwell." : "Welcome back.";

    document.getElementById("authSubtitle").textContent =
        isRegister
            ? "Create an account and share your stories."
            : "Sign in to continue your writing journey.";

    document.getElementById("usernameGroup").style.display =
        isRegister ? "block" : "none";

    document.getElementById("authUsername").required = isRegister;

    document.getElementById("authSubmit").textContent =
        isRegister ? "Create account" : "Sign in";

    document.getElementById("authSwitch").innerHTML =
        isRegister
            ? 'Already have an account? <button type="button" onclick="openAuth(\'login\')">Sign in</button>'
            : 'New to Inkwell? <button type="button" onclick="openAuth(\'register\')">Create an account</button>';

    document.getElementById("authForm").reset();

    document.getElementById("authModal").classList.add("active");
}


function closeAuth() {
    document.getElementById("authModal").classList.remove("active");
}


async function handleAuth(event) {
    event.preventDefault();

    const data = {
        email: document.getElementById("authEmail").value.trim(),
        password: document.getElementById("authPassword").value
    };

    if (authMode === "register") {
        data.username = document.getElementById("authUsername").value.trim();
    }

    try {
        const endpoint = authMode === "register"
            ? "/api/register"
            : "/api/login";

        const result = await api(endpoint, "POST", data);

        currentUser = result.user;

        closeAuth();
        updateNavbar();

        showToast(result.message);

        await loadPosts();

        if (editingPostId !== null) {
            await openEditor(editingPostId);
        } else if (currentPostId !== null) {
            await openPost(currentPostId);
        }

    } catch (error) {
        showToast(error.message);
    }
}


async function logout() {
    try {
        await api("/api/logout", "POST");

        currentUser = null;

        updateNavbar();
        showToast("You have logged out.");

        if (currentPostId !== null || editingPostId !== null) {
            showHome();
        } else {
            await loadPosts();
        }

    } catch (error) {
        showToast(error.message);
    }
}


function updateNavbar() {
    document.getElementById("loginNav").style.display =
        currentUser ? "none" : "block";

    document.getElementById("logoutNav").style.display =
        currentUser ? "block" : "none";

    document.getElementById("writeNav").textContent =
        currentUser ? "+ Write a story" : "Start writing";
}


// BLOG POSTS

async function loadPosts() {
    const grid = document.getElementById("postsGrid");

    grid.innerHTML = `
        <div class="empty-state">
            <h3>Loading stories...</h3>
        </div>
    `;

    try {
        const posts = await api("/api/posts");

        document.getElementById("postCount").textContent =
            `${posts.length} ${posts.length === 1 ? "story" : "stories"}`;

        if (!posts.length) {
            grid.innerHTML = `
                <div class="empty-state">
                    <h3>Your reading journey starts here.</h3>
                    <p>No stories have been published yet. Be the first to share one.</p>
                    <button class="primary-btn" onclick="startWriting()">
                        Write the first story
                    </button>
                </div>
            `;
            return;
        }

        grid.innerHTML = posts.map((post, index) => `
            <article class="post-card">
                <div class="card-top">
                    <span class="card-number">
                        ${String(index + 1).padStart(2, "0")}
                    </span>
                </div>

                <div class="card-body">
                    <div class="card-meta">
                        BY ${escapeHTML(post.author)}
                    </div>

                    <h3 class="card-title">
                        ${escapeHTML(post.title)}
                    </h3>

                    <p class="card-excerpt">
                        ${escapeHTML(post.content.slice(0, 145))}
                        ${post.content.length > 145 ? "..." : ""}
                    </p>

                    <div class="card-footer">
                        <span>
                            ${formatDate(post.created_at)}
                            · ${post.comment_count} comments
                        </span>

                        <button class="read-btn"
                            onclick="openPost(${post.id})">
                            Read →
                        </button>
                    </div>
                </div>
            </article>
        `).join("");

    } catch (error) {
        grid.innerHTML = `
            <div class="empty-state">
                <h3>Unable to load stories.</h3>
                <p>${escapeHTML(error.message)}</p>
                <button class="primary-btn" onclick="loadPosts()">Try again</button>
            </div>
        `;
    }
}


// CREATE AND EDIT

function startWriting() {
    if (!currentUser) {
        openAuth("login");
        return;
    }

    openEditor();
}


async function openEditor(postId = null) {
    if (!currentUser) {
        openAuth("login");
        return;
    }

    hideAllViews();

    document.getElementById("editorView").style.display = "block";

    editingPostId = postId;

    document.getElementById("postForm").reset();

    if (postId) {
        try {
            const result = await api(`/api/posts/${postId}`);

            if (Number(result.post.user_id) !== Number(currentUser.id)) {
                showToast("You cannot edit this story.");
                showHome();
                return;
            }

            document.getElementById("postTitle").value = result.post.title;
            document.getElementById("postContent").value = result.post.content;

            document.getElementById("editorHeading").textContent =
                "Edit your story";

            document.getElementById("publishBtn").textContent =
                "Save changes";

        } catch (error) {
            showToast(error.message);
            showHome();
            return;
        }

    } else {
        document.getElementById("editorHeading").textContent =
            "Create your story";

        document.getElementById("publishBtn").textContent =
            "Publish story";
    }

    window.scrollTo(0, 0);
}


async function savePost(event) {
    event.preventDefault();

    const title = document.getElementById("postTitle").value.trim();
    const content = document.getElementById("postContent").value.trim();

    if (!title || !content) {
        showToast("Please complete both fields.");
        return;
    }

    const isEditing = editingPostId !== null;

    try {
        const result = await api(
            isEditing
                ? `/api/posts/${editingPostId}`
                : "/api/posts",
            isEditing ? "PUT" : "POST",
            { title, content }
        );

        showToast(result.message);

        editingPostId = null;

        showHome();

    } catch (error) {
        showToast(error.message);
    }
}


async function deletePost(postId) {
    if (!confirm("Are you sure you want to delete this story?")) {
        return;
    }

    try {
        const result = await api(`/api/posts/${postId}`, "DELETE");

        showToast(result.message);
        showHome();

    } catch (error) {
        showToast(error.message);
    }
}


// POST DETAILS

async function openPost(postId) {
    currentPostId = postId;

    hideAllViews();

    document.getElementById("detailView").style.display = "block";

    document.getElementById("detailTitle").textContent = "Loading story...";
    document.getElementById("detailContent").textContent = "";

    window.scrollTo(0, 0);

    try {
        const result = await api(`/api/posts/${postId}`);

        const post = result.post;

        document.getElementById("detailTitle").textContent = post.title;

        document.getElementById("detailMeta").textContent =
            `Written by ${post.author} · ${formatDate(post.created_at)}`;

        document.getElementById("detailContent").textContent =
            post.content;

        const actions = document.getElementById("articleActions");

        actions.innerHTML = "";

        if (currentUser && currentUser.id === post.user_id) {
            const editButton = document.createElement("button");

            editButton.className = "secondary-btn";
            editButton.textContent = "Edit story";
            editButton.onclick = () => openEditor(post.id);

            const deleteButton = document.createElement("button");

            deleteButton.className = "secondary-btn";
            deleteButton.style.color = "#b34a4a";
            deleteButton.textContent = "Delete story";
            deleteButton.onclick = () => deletePost(post.id);

            actions.append(editButton, deleteButton);
        }

        renderComments(result.comments);

    } catch (error) {
        showToast(error.message);
        showHome();
    }
}


// COMMENTS

function renderComments(comments) {
    const list = document.getElementById("commentsList");

    if (!comments.length) {
        list.innerHTML = `
            <p style="color:#777d75;font-size:14px">
                No comments yet. Start the conversation.
            </p>
        `;
        return;
    }

    list.innerHTML = comments.map(comment => `
        <div class="comment">

            <div class="comment-author">
                ${escapeHTML(comment.author)}
                <span class="comment-date">
                    ${formatDate(comment.created_at)}
                </span>
            </div>

            <div class="comment-text">
                ${escapeHTML(comment.content)}
            </div>

            ${
                currentUser && currentUser.id === comment.user_id
                    ? `<button class="delete-comment"
                        onclick="deleteComment(${comment.id})">
                        Delete comment
                    </button>`
                    : ""
            }

        </div>
    `).join("");
}


async function addComment() {
    if (!currentUser) {
        openAuth("login");
        return;
    }

    const input = document.getElementById("commentInput");
    const content = input.value.trim();

    if (!content) {
        showToast("Please write a comment first.");
        return;
    }

    try {
        await api(
            `/api/posts/${currentPostId}/comments`,
            "POST",
            { content }
        );

        input.value = "";

        showToast("Comment published.");

        await openPost(currentPostId);

    } catch (error) {
        showToast(error.message);
    }
}


async function deleteComment(commentId) {
    if (!confirm("Delete this comment?")) {
        return;
    }

    try {
        const result = await api(
            `/api/comments/${commentId}`,
            "DELETE"
        );

        showToast(result.message);

        await openPost(currentPostId);

    } catch (error) {
        showToast(error.message);
    }
}


// INITIALIZATION

document.getElementById("authForm").addEventListener(
    "submit", handleAuth
);

document.getElementById("postForm").addEventListener(
    "submit", savePost
);


async function initializeApp() {
    try {
        const result = await api("/api/me");
        currentUser = result.user;
    } catch (error) {
        currentUser = null;
    }

    updateNavbar();
    await loadPosts();
}


initializeApp();
