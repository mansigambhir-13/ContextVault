// ─── Context Vault Dashboard ─────────────────────────────────

const API = "";  // same-origin

// ─── Utils ───────────────────────────────────────────────────

function showLoading(text = "Loading...") {
    document.getElementById("loading-text").textContent = text;
    document.getElementById("loading").style.display = "flex";
}

function hideLoading() {
    document.getElementById("loading").style.display = "none";
}

function showToast(message, isError = false) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.className = isError ? "toast error" : "toast";
    toast.style.display = "block";
    setTimeout(() => { toast.style.display = "none"; }, 3500);
}

async function apiFetch(path, options = {}) {
    const res = await fetch(API + path, {
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return res.json();
}

// ─── Stats ───────────────────────────────────────────────────

async function loadStats() {
    try {
        const data = await apiFetch("/api/stats");
        const c = data.collections;
        const s = data.sentiment;

        document.getElementById("stat-posts").textContent = c.post_history || 0;
        document.getElementById("stat-comments").textContent = c.comment_feedback || 0;
        document.getElementById("stat-positive").textContent = s.positive || 0;
        document.getElementById("stat-negative").textContent = s.negative || 0;
        document.getElementById("stat-learnings").textContent = c.strategy_learnings || 0;

        // Sentiment bar
        const total = s.total || 1;
        if (total > 0) {
            document.getElementById("sentiment-section").style.display = "block";
            document.getElementById("bar-positive").style.width = `${(s.positive / total) * 100}%`;
            document.getElementById("bar-neutral").style.width = `${(s.neutral / total) * 100}%`;
            document.getElementById("bar-negative").style.width = `${(s.negative / total) * 100}%`;
        }

        return c.post_history > 0;
    } catch (e) {
        console.error("Failed to load stats:", e);
        return false;
    }
}

// ─── Posts ───────────────────────────────────────────────────

async function loadPosts() {
    try {
        const data = await apiFetch("/api/posts");
        const section = document.getElementById("posts-section");
        const grid = document.getElementById("posts-grid");

        if (data.posts.length === 0) {
            section.style.display = "none";
            return;
        }

        section.style.display = "block";
        grid.innerHTML = data.posts.map(post => {
            const engClass = post.engagement_rate >= 0.04 ? "engagement" : "engagement low";
            const engPct = (post.engagement_rate * 100).toFixed(1);
            return `
                <div class="post-card" onclick="openPost('${post.id}')">
                    <div class="caption">${escapeHtml(post.caption || "(no caption)")}</div>
                    <div class="post-meta">
                        <span class="${engClass}">${engPct}% engagement</span>
                        <span>${post.likes || 0} likes</span>
                        <span>${post.comments_count || 0} comments</span>
                        <span>${post.media_type || ""}</span>
                    </div>
                    <div class="post-actions">
                        <button class="btn btn-outline btn-sm" onclick="event.stopPropagation(); analysePost('${post.id}')">Analyse</button>
                        <button class="btn btn-outline btn-sm" onclick="event.stopPropagation(); improvePost('${post.id}')">Improve</button>
                    </div>
                </div>
            `;
        }).join("");
    } catch (e) {
        console.error("Failed to load posts:", e);
    }
}

// ─── Post Detail ─────────────────────────────────────────────

async function openPost(postId) {
    showLoading("Loading post details...");
    try {
        const data = await apiFetch(`/api/posts/${postId}`);
        const modal = document.getElementById("post-modal");
        const body = document.getElementById("modal-body");

        const post = data.post;
        const cs = data.comment_sentiment;
        const perf = data.performance;

        let perfHtml = "";
        if (perf && Object.keys(perf).length > 0) {
            perfHtml = `
                <div style="margin-top:1rem;">
                    <h3 style="font-size:0.9rem; margin-bottom:0.5rem;">Performance</h3>
                    <div class="post-meta">
                        ${perf.reach ? `<span>Reach: ${perf.reach}</span>` : ""}
                        ${perf.impressions ? `<span>Impressions: ${perf.impressions}</span>` : ""}
                        ${perf.saved ? `<span>Saved: ${perf.saved}</span>` : ""}
                        ${perf.shares ? `<span>Shares: ${perf.shares}</span>` : ""}
                    </div>
                </div>
            `;
        }

        const commentTotal = cs.positive + cs.negative + cs.neutral;
        let sentimentHtml = "";
        if (commentTotal > 0) {
            sentimentHtml = `
                <div style="margin-top:1rem;">
                    <h3 style="font-size:0.9rem; margin-bottom:0.5rem;">Comment Sentiment</h3>
                    <div class="sentiment-bar" style="height:20px;">
                        <div class="bar-positive" style="width:${(cs.positive/commentTotal)*100}%"></div>
                        <div class="bar-neutral" style="width:${(cs.neutral/commentTotal)*100}%"></div>
                        <div class="bar-negative" style="width:${(cs.negative/commentTotal)*100}%"></div>
                    </div>
                    <div class="sentiment-legend" style="margin-top:0.5rem;">
                        <span class="legend-item"><span class="dot dot-positive"></span> ${cs.positive} positive</span>
                        <span class="legend-item"><span class="dot dot-neutral"></span> ${cs.neutral} neutral</span>
                        <span class="legend-item"><span class="dot dot-negative"></span> ${cs.negative} negative</span>
                    </div>
                </div>
            `;
        }

        let commentsHtml = "";
        if (data.comments.length > 0) {
            commentsHtml = `
                <div style="margin-top:1rem;">
                    <h3 style="font-size:0.9rem; margin-bottom:0.5rem;">Comments (${data.comments.length})</h3>
                    <ul class="comment-list">
                        ${data.comments.map(c => `
                            <li class="comment-item ${c.sentiment_label || 'neutral'}">
                                <div>${escapeHtml(c.text)}</div>
                                <div class="comment-meta">
                                    <span>@${c.commenter || "unknown"}</span>
                                    <span class="score-badge ${c.sentiment_label || 'neutral'}">${c.sentiment_label || "?"} (${(c.sentiment_score || 0).toFixed(2)})</span>
                                </div>
                            </li>
                        `).join("")}
                    </ul>
                </div>
            `;
        }

        body.innerHTML = `
            <h2 style="font-size:1.1rem; margin-bottom:1rem;">Post: ${post.id}</h2>
            <div class="gen-caption">${escapeHtml(post.caption || "")}</div>
            <div class="post-meta" style="margin-top:0.8rem;">
                <span class="${post.engagement_rate >= 0.04 ? 'engagement' : 'engagement low'}">${(post.engagement_rate * 100).toFixed(1)}% engagement</span>
                <span>${post.likes || 0} likes</span>
                <span>${post.comments_count || 0} comments</span>
                <span>${post.posted_at || ""}</span>
            </div>
            ${perfHtml}
            ${sentimentHtml}
            ${commentsHtml}
            <div style="margin-top:1.5rem; display:flex; gap:0.5rem;">
                <button class="btn btn-outline btn-sm" onclick="closeModal(); analysePost('${post.id}')">Analyse Themes</button>
                <button class="btn btn-accent btn-sm" onclick="closeModal(); improvePost('${post.id}')">Improve This Post</button>
            </div>
        `;

        modal.style.display = "flex";
    } catch (e) {
        showToast("Failed to load post: " + e.message, true);
    } finally {
        hideLoading();
    }
}

function closeModal() {
    document.getElementById("post-modal").style.display = "none";
}

// Close modal on Escape
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
});

// ─── Ingest ──────────────────────────────────────────────────

async function runIngest() {
    showLoading("Ingesting sample data & running sentiment analysis...");
    try {
        const data = await apiFetch("/api/ingest/sample", { method: "POST" });
        showToast(`Ingested ${data.stats.posts_ingested} posts, ${data.stats.comments_processed} comments`);
        await refreshDashboard();
    } catch (e) {
        showToast("Ingest failed: " + e.message, true);
    } finally {
        hideLoading();
    }
}

// ─── Analyse ─────────────────────────────────────────────────

async function analysePost(postId) {
    showLoading("Running comment analysis...");
    try {
        const data = await apiFetch(`/api/analyse/${postId}`);
        const section = document.getElementById("analysis-section");
        const body = document.getElementById("analysis-body");

        const s = data.sentiment_summary;
        const avgLabel = s.avg_score > 0.25 ? "positive" : s.avg_score < -0.25 ? "negative" : "neutral";

        let themesHtml = "";
        if (data.themes.length > 0) {
            themesHtml = `
                <div style="margin-top:1rem;">
                    <h3 style="font-size:0.9rem; margin-bottom:0.5rem;">Extracted Themes</h3>
                    ${data.themes.map(t => `
                        <div style="margin-bottom:0.5rem;">
                            <div class="theme-tags">
                                ${t.keywords.map(k => `<span class="theme-tag">${k}</span>`).join("")}
                            </div>
                        </div>
                    `).join("")}
                </div>
            `;
        }

        body.innerHTML = `
            <div style="margin-bottom:1rem;">
                <strong>Post:</strong> ${postId} &mdash;
                <strong>${data.total_comments}</strong> comments analysed &mdash;
                Avg sentiment: <span class="score-badge ${avgLabel}">${s.avg_score.toFixed(2)} (${avgLabel})</span>
            </div>
            <div class="sentiment-bar" style="height:20px;">
                <div class="bar-positive" style="width:${data.total_comments ? (s.positive/data.total_comments)*100 : 0}%"></div>
                <div class="bar-neutral" style="width:${data.total_comments ? (s.neutral/data.total_comments)*100 : 0}%"></div>
                <div class="bar-negative" style="width:${data.total_comments ? (s.negative/data.total_comments)*100 : 0}%"></div>
            </div>
            <div class="sentiment-legend" style="margin-top:0.5rem;">
                <span class="legend-item"><span class="dot dot-positive"></span> ${s.positive} positive</span>
                <span class="legend-item"><span class="dot dot-neutral"></span> ${s.neutral} neutral</span>
                <span class="legend-item"><span class="dot dot-negative"></span> ${s.negative} negative</span>
            </div>
            ${themesHtml}
            <div style="margin-top:1rem;">
                <h3 style="font-size:0.9rem; margin-bottom:0.5rem;">All Comments by Sentiment</h3>
                <ul class="comment-list">
                    ${data.comments.map(c => `
                        <li class="comment-item ${c.label}">
                            <div>${escapeHtml(c.text)}</div>
                            <div class="comment-meta">
                                <span>@${c.commenter}</span>
                                <span class="score-badge ${c.label}">${c.score.toFixed(2)}</span>
                                <span>confidence: ${(c.confidence * 100).toFixed(0)}%</span>
                            </div>
                        </li>
                    `).join("")}
                </ul>
            </div>
        `;

        section.style.display = "block";
        section.scrollIntoView({ behavior: "smooth" });
    } catch (e) {
        showToast("Analysis failed: " + e.message, true);
    } finally {
        hideLoading();
    }
}

// ─── Improve ─────────────────────────────────────────────────

async function improvePost(postId) {
    showLoading("Generating improved caption + image prompt...");
    try {
        const data = await apiFetch(`/api/generate/improve/${postId}`, { method: "POST" });

        // Fetch original post for comparison
        let originalCaption = "(original not available)";
        try {
            const postData = await apiFetch(`/api/posts/${postId}`);
            originalCaption = postData.post.caption || "";
        } catch (_) {}

        const section = document.getElementById("analysis-section");
        const body = document.getElementById("analysis-body");

        const changesHtml = data.changes_made
            ? `<ul class="changes-list">${data.changes_made.map(c => `<li>${escapeHtml(c)}</li>`).join("")}</ul>`
            : "";

        const imagePromptHtml = data.image_prompt ? `
            <div class="image-prompt-block">
                <div class="image-prompt-header">
                    <h4>Image Generation Prompt</h4>
                    <button class="btn btn-outline btn-sm" onclick="copyToClipboard(this, '${escapeAttr(data.image_prompt)}')">Copy Prompt</button>
                </div>
                <div class="image-prompt-text">${escapeHtml(data.image_prompt)}</div>
                ${data.image_style_notes ? `<div class="image-style-notes"><strong>Style:</strong> ${escapeHtml(data.image_style_notes)}</div>` : ""}
            </div>
        ` : "";

        body.innerHTML = `
            <h3 style="font-size:1rem; margin-bottom:1rem; color:var(--accent);">Content Improvement: ${postId}</h3>
            <div class="improve-compare">
                <div class="compare-side original">
                    <h4>Original Caption</h4>
                    ${escapeHtml(originalCaption)}
                </div>
                <div class="compare-side improved">
                    <h4>Improved Caption</h4>
                    ${escapeHtml(data.improved_caption || "(no caption generated)")}
                    <button class="btn btn-outline btn-sm" style="margin-top:0.8rem;" onclick="copyToClipboard(this, '${escapeAttr(data.improved_caption || "")}')">Copy Caption</button>
                </div>
            </div>
            ${imagePromptHtml}
            ${changesHtml}
            ${data.predicted_impact ? `<p style="margin-top:1rem; color:var(--text-dim); font-size:0.85rem;"><strong>Predicted impact:</strong> ${escapeHtml(data.predicted_impact)}</p>` : ""}
            ${data.hashtags ? `<div class="theme-tags" style="margin-top:0.8rem;">${data.hashtags.map(h => `<span class="theme-tag">${h}</span>`).join("")}</div>` : ""}
        `;

        section.style.display = "block";
        section.scrollIntoView({ behavior: "smooth" });
        showToast("Improvement + image prompt generated!");
    } catch (e) {
        showToast("Improvement failed: " + e.message, true);
    } finally {
        hideLoading();
    }
}

// ─── Generate ────────────────────────────────────────────────

async function generatePosts() {
    const pillar = document.getElementById("gen-pillar").value || null;
    const topic = document.getElementById("gen-topic").value || null;
    const count = parseInt(document.getElementById("gen-count").value);

    showLoading(`Generating ${count} post(s) via LLM...`);
    try {
        const data = await apiFetch("/api/generate/create", {
            method: "POST",
            body: JSON.stringify({ content_pillar: pillar, topic: topic, count: count }),
        });

        const container = document.getElementById("generated-posts");
        container.innerHTML = data.posts.map((post, i) => {
            const imagePromptHtml = post.image_prompt ? `
                <div class="image-prompt-block">
                    <div class="image-prompt-header">
                        <h4>Image Generation Prompt</h4>
                        <button class="btn btn-outline btn-sm" onclick="copyToClipboard(this, '${escapeAttr(post.image_prompt)}')">Copy Prompt</button>
                    </div>
                    <div class="image-prompt-text">${escapeHtml(post.image_prompt)}</div>
                    ${post.image_style_notes ? `<div class="image-style-notes"><strong>Style:</strong> ${escapeHtml(post.image_style_notes)}</div>` : ""}
                    ${post.negative_prompt ? `<div class="image-style-notes"><strong>Negative prompt:</strong> ${escapeHtml(post.negative_prompt)}</div>` : ""}
                </div>
            ` : "";

            return `
                <div class="generated-card">
                    <h3>Post Idea ${i + 1} ${post.suggested_format ? `<span class="theme-tag" style="font-size:0.72rem;">${post.suggested_format}</span>` : ""}</h3>
                    <div class="gen-caption">${escapeHtml(post.caption || "(no caption)")}</div>
                    <button class="btn btn-outline btn-sm" style="margin-bottom:1rem;" onclick="copyToClipboard(this, '${escapeAttr(post.caption || "")}')">Copy Caption</button>
                    ${imagePromptHtml}
                    <dl class="gen-meta">
                        ${post.suggested_time ? `<dt>Best Time</dt><dd>${escapeHtml(post.suggested_time)}</dd>` : ""}
                        ${post.content_pillar ? `<dt>Pillar</dt><dd>${escapeHtml(post.content_pillar)}</dd>` : ""}
                        ${post.reasoning ? `<dt>Reasoning</dt><dd>${escapeHtml(post.reasoning)}</dd>` : ""}
                    </dl>
                </div>
            `;
        }).join("");

        showToast(`Generated ${data.posts.length} post(s)!`);
    } catch (e) {
        showToast("Generation failed: " + e.message, true);
    } finally {
        hideLoading();
    }
}

// ─── Learnings ───────────────────────────────────────────────

async function loadLearnings() {
    try {
        const data = await apiFetch("/api/learnings");
        const section = document.getElementById("learnings-section");
        const body = document.getElementById("learnings-body");

        if (data.learnings.length === 0) {
            section.style.display = "none";
            return;
        }

        section.style.display = "block";
        body.innerHTML = data.learnings.map(l => `
            <div class="learning-card">
                <div class="insight">${escapeHtml(l.insight)}</div>
                <div class="learning-meta">
                    <span>Cycle: ${l.cycle_id || "?"}</span>
                    <span>Type: ${l.learning_type || "?"}</span>
                    <span>Confidence: ${((l.confidence || 0) * 100).toFixed(0)}%</span>
                </div>
            </div>
        `).join("");
    } catch (e) {
        console.error("Failed to load learnings:", e);
    }
}

// ─── Helpers ─────────────────────────────────────────────────

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text || "";
    return div.innerHTML;
}

function escapeAttr(text) {
    return (text || "").replace(/\\/g, "\\\\").replace(/'/g, "\\'").replace(/\n/g, "\\n").replace(/\r/g, "");
}

function copyToClipboard(btn, text) {
    const decoded = text.replace(/\\n/g, "\n").replace(/\\'/g, "'").replace(/\\\\/g, "\\");
    navigator.clipboard.writeText(decoded).then(() => {
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        btn.style.borderColor = "var(--positive)";
        btn.style.color = "var(--positive)";
        setTimeout(() => {
            btn.textContent = orig;
            btn.style.borderColor = "";
            btn.style.color = "";
        }, 2000);
    }).catch(() => {
        showToast("Copy failed — use manual selection", true);
    });
}

// ─── Refresh ─────────────────────────────────────────────────

async function refreshDashboard() {
    const hasData = await loadStats();
    if (hasData) {
        await Promise.all([loadPosts(), loadLearnings()]);
    }
}

// ─── Init ────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", refreshDashboard);
