// --- GLOBAL ERROR HANDLERS (paste at very top of frontend/script.js) ---
(function(){
  // show toast safely (if main showToast not yet defined we'll fallback to console)
  function safeShowToast(title, msg) {
    try {
      if (typeof showToast === 'function') {
        showToast(title, msg, title === 'Error' ? 'error' : 'success');
        return;
      }
    } catch(e) { /* ignore */ }
    console.log(title, msg);
  }

  window.addEventListener('error', function (ev) {
    // ev.error may contain stack and message
    const err = ev.error || {};
    const msg = ev.message || (err && err.message) || 'Unknown error';
    const stack = (err && err.stack) || ev.filename + ':' + ev.lineno + ':' + ev.colno;
    console.error('Global error caught:', msg, stack);
    safeShowToast('Error', `${msg} — see console for stack`);
    // keep default handling
  });

  window.addEventListener('unhandledrejection', function (ev) {
    const reason = ev.reason || {};
    const msg = (typeof reason === 'string') ? reason : (reason.message || 'Unhandled rejection');
    const stack = reason.stack || '';
    console.error('Unhandled rejection:', msg, stack);
    safeShowToast('Error', `${msg} — see console for stack`);
  });

  // defensive override to catch accidental .replace on undefined calls at runtime:
  // (won't break native replace). This logs the conversion then returns empty string.
  const _origToString = String.prototype.toString;
  // No change to replace behavior here — we rely on handlers above to capture stack.
})();

// ===============================
// CONFIG
// ===============================
const API_BASE_URL = "http://127.0.0.1:8000"; // Django backend

// ===============================
// STATE
// ===============================
let tasks = [];
let taskIdCounter = 1;
let currentStrategy = "smart";
let scoredTasks = [];
let suggestions = [];

// ===============================
// INIT
// ===============================
document.addEventListener("DOMContentLoaded", () => {
    try {
        const form = document.getElementById("taskForm");
        if (form) form.addEventListener("submit", addTask);
    } catch (e) {
        console.error("Error initializing form listener:", e);
    }
    updateUI();
});

// ===============================
// TASK OPERATIONS
// ===============================
function addTask(e) {
    try {
        e.preventDefault();
        const title = (document.getElementById("title")?.value || "").trim();
        const due_date = document.getElementById("due_date")?.value || "";
        const estimated_hours = parseFloat(document.getElementById("estimated_hours")?.value || 0) || 0;
        const importance = parseInt(document.getElementById("importance")?.value || 0) || 0;
        const depInput = document.getElementById("dependencies")?.value || "";

        const dependencies = depInput
            ? depInput.split(",").map(d => d.trim()).filter(Boolean)
            : [];

        const task = {
            id: `task-${taskIdCounter++}`,
            title,
            due_date,
            estimated_hours,
            importance,
            dependencies
        };

        tasks.push(task);
        showToast("Success", "Task added!", "success");
        e.target.reset?.();
        updateUI();
    } catch (err) {
        console.error("addTask error:", err);
        showToast("Error", "Failed to add task", "error");
    }
}

function importBulk() {
    try {
        const input = document.getElementById("bulkInput")?.value || "";
        const arr = JSON.parse(input);
        if (!Array.isArray(arr)) throw new Error("Input must be an array");
        arr.forEach(t => {
            if (!t.id) t.id = `task-${taskIdCounter++}`;
            tasks.push(t);
        });
        showToast("Success", `${arr.length} tasks imported`, "success");
        document.getElementById("bulkInput").value = "";
        updateUI();
    } catch (err) {
        console.error("importBulk error:", err);
        showToast("Error", "Invalid JSON or import failed", "error");
    }
}

function clearAllTasks() {
    try {
        if (!confirm("Are you sure you want to clear all tasks?")) return;
        tasks = [];
        scoredTasks = [];
        suggestions = [];
        updateUI();
        showToast("Success", "All tasks cleared", "success");
    } catch (err) {
        console.error("clearAllTasks error:", err);
        showToast("Error", "Could not clear tasks", "error");
    }
}

// ===============================
// STRATEGY
// ===============================
function selectStrategy(strategy) {
    currentStrategy = strategy;
    document.querySelectorAll(".strategy-btn").forEach(btn => btn.classList.remove("active"));
    const btn = document.querySelector(`[data-strategy="${strategy}"]`);
    if (btn) btn.classList.add("active");
}

// ===============================
// ANALYZE (connects to backend)
// ===============================
async function analyzeTasks() {
    if (tasks.length === 0) {
        showToast("Error", "Please add at least one task", "error");
        return;
    }

    const loadingEl = document.getElementById("loadingState");
    const analyzeBtn = document.getElementById("analyzeBtn");
    try {
        loadingEl?.classList.remove("hidden");
        if (analyzeBtn) analyzeBtn.disabled = true;

        // POST to analyze
        const analyzeResp = await fetch(`${API_BASE_URL}/api/tasks/analyze/?strategy=${currentStrategy}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(tasks)
        });

        const analyzeText = await analyzeResp.text();
        let analyzeData = {};
        try {
            analyzeData = analyzeText ? JSON.parse(analyzeText) : {};
        } catch (parseErr) {
            console.error("Failed to parse analyze JSON. Raw response:", analyzeText);
            throw new Error("Invalid JSON from analyze endpoint");
        }

        // support multiple possible shapes returned by backend
        scoredTasks = analyzeData.tasks || analyzeData.results || analyzeData || [];
        // normalize to ensure priority_score and components exist
        scoredTasks = scoredTasks.map(t => {
            const out = Object.assign({}, t);
            if (typeof out.priority_score !== "number") {
                if (typeof out.score === "number") out.priority_score = +(out.score * 10);
                else out.priority_score = +(out.priority_score || 5);
            }
            out.components = out.components || {};
            out.dependencies = out.dependencies || [];
            return out;
        });

        // try suggestions endpoint (optional)
        suggestions = [];
        try {
            const suggestResp = await fetch(`${API_BASE_URL}/api/tasks/suggest/?strategy=${currentStrategy}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(tasks)
            });
            const suggestText = await suggestResp.text();
            try {
                const suggestData = suggestText ? JSON.parse(suggestText) : {};
                suggestions = suggestData.suggestions || suggestData.results || [];
            } catch (e) {
                console.warn("Could not parse suggestions JSON:", suggestText);
            }
        } catch (e) {
            console.warn("Suggestions request failed:", e);
            suggestions = [];
        }

        showToast("Success", "Tasks analyzed successfully", "success");
        renderResults();
    } catch (err) {
        console.error("analyzeTasks error:", err);
        showToast("Error", err.message || "Failed to analyze tasks", "error");
    } finally {
        loadingEl?.classList.add("hidden");
        if (analyzeBtn) analyzeBtn.disabled = false;
    }
}

// ===============================
// RENDERING
// ===============================
function renderResults() {
    try {
        // suggestions
        const suggestionsPanel = document.getElementById("suggestionsPanel");
        const suggestionsList = document.getElementById("suggestionsList");
        if (suggestions && suggestions.length > 0 && suggestionsList && suggestionsPanel) {
            suggestionsList.innerHTML = suggestions.map((s, i) => {
                const title = escapeHtml(s.title || s.task?.title || s.task?.name || "Untitled");
                const reason = escapeHtml(
                    Array.isArray(s.reasons) ? s.reasons.join(", ") : (s.reason || s.explanation || "Recommended")
                );
                return `
                    <div class="suggestion-item">
                        <div class="suggestion-header">
                            <span class="suggestion-rank">${i + 1}</span>
                            <span class="suggestion-title">${title}</span>
                        </div>
                        <div class="suggestion-reason">${reason}</div>
                    </div>
                `;
            }).join("");
            suggestionsPanel.classList.remove("hidden");
        } else {
            suggestionsPanel?.classList.add("hidden");
        }

        // scored tasks
        const resultsSection = document.getElementById("resultsSection");
        const taskList = document.getElementById("taskList");
        const taskCount = document.getElementById("taskCount");

        if (!taskList) {
            console.warn("No #taskList found in DOM");
            return;
        }

        if (!scoredTasks || scoredTasks.length === 0) {
            taskList.innerHTML = `<div class="muted">No results from server</div>`;
            resultsSection?.classList.add("hidden");
            return;
        }

        if (taskCount) taskCount.textContent = `(${scoredTasks.length} tasks sorted by ${currentStrategy})`;

        taskList.innerHTML = scoredTasks.map(t => {
            const title = escapeHtml(t.title || t.task?.title || "Untitled Task");
            const due = formatDate(t.due_date || t.task?.due_date || t.task?.due || "");
            const hours = t.estimated_hours ?? t.task?.estimated_hours ?? t.task?.estimatedHours ?? "—";
            const importance = t.importance ?? t.task?.importance ?? (t.components?.importance ?? "—");
            const depsCount = (t.dependencies || t.task?.dependencies || []).length || 0;
            const score = typeof t.priority_score === "number" ? t.priority_score : ((t.score || 0) * 10);
            const priority = getPriorityLevel(score);
            const comps = t.components || {};

            return `
                <div class="task-item priority-${priority}">
                    <div class="task-header">
                        <div class="task-title-section">
                            <h3>${title} — Score: ${(+score).toFixed(4)}</h3>
                            <div class="task-meta">${due} | ${hours}h | Importance: ${importance}</div>
                        </div>
                        <div class="score-badge">${(+score).toFixed(2)}</div>
                    </div>

                    <div class="task-details">
                        <div class="detail-item">
                            <div>
                                <div class="detail-label">Urgency</div>
                                <div class="detail-value">${(+ (comps.urgency ?? 0)).toFixed(4)}</div>
                            </div>
                        </div>

                        <div class="detail-item">
                            <div>
                                <div class="detail-label">Importance</div>
                                <div class="detail-value">${(+ (comps.importance ?? (importance / 10 || 0))).toFixed(4)}</div>
                            </div>
                        </div>

                        <div class="detail-item">
                            <div>
                                <div class="detail-label">Effort</div>
                                <div class="detail-value">${(+ (comps.effort ?? 0)).toFixed(4)}</div>
                            </div>
                        </div>

                        <div class="detail-item">
                            <div>
                                <div class="detail-label">Dependency</div>
                                <div class="detail-value">${(+ (comps.dependency ?? 0)).toFixed(4)}</div>
                            </div>
                        </div>
                    </div>

                    ${t.explanation ? `<div class="task-explanation">${escapeHtml(t.explanation)}</div>` : ""}
                </div>
            `;
        }).join("");

        resultsSection?.classList.remove("hidden");
    } catch (err) {
        console.error("renderResults error:", err);
        showToast("Error", "Failed to render results", "error");
    }
}

// ===============================
// UI UPDATE HELPERS
// ===============================
function updateUI() {
    updateTaskCounter();
    const analyzeBtn = document.getElementById("analyzeBtn");
    if (analyzeBtn) analyzeBtn.disabled = tasks.length === 0;
}

function updateTaskCounter() {
    const counter = document.getElementById("taskCounter");
    const counterNumber = counter?.querySelector(".counter-number");
    if (tasks.length > 0) {
        if (counterNumber) counterNumber.textContent = tasks.length;
        counter?.classList.remove("hidden");
    } else {
        counter?.classList.add("hidden");
        document.getElementById("resultsSection")?.classList.add("hidden");
        document.getElementById("suggestionsPanel")?.classList.add("hidden");
    }
}

// ===============================
// UTILITIES
// ===============================
function getPriorityLevel(score) {
    const s = Number(score) || 0;
    if (s >= 7) return "high";
    if (s >= 4) return "medium";
    return "low";
}

function formatDate(dateString) {
    try {
        if (!dateString) return "—";
        const d = new Date(dateString);
        if (isNaN(d.getTime())) return escapeHtml(String(dateString));
        return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch (err) {
        console.warn("formatDate warning:", err, dateString);
        return escapeHtml(String(dateString || "—"));
    }
}

// Defensive escapeHtml: never call replace on undefined
function escapeHtml(input) {
    try {
        const s = String(input ?? "");
        return s.replace(/[&<>"']/g, m => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        })[m]);
    } catch (err) {
        console.error("escapeHtml error:", err, input);
        return "";
    }
}

// ===============================
// TOASTS
// ===============================
function showToast(title, message, type = "success") {
    try {
        const container = document.getElementById("toastContainer");
        if (!container) {
            console.warn("No toast container found");
            return;
        }

        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-content">
                <div class="toast-title">${escapeHtml(title)}</div>
                <div class="toast-message">${escapeHtml(message)}</div>
            </div>
        `;
        container.appendChild(toast);

        setTimeout(() => {
            try {
                toast.style.opacity = "0";
                setTimeout(() => toast.remove(), 300);
            } catch (e) {
                toast.remove?.();
            }
        }, 3000);
    } catch (err) {
        console.error("showToast error:", err);
    }
}
