/**
 * Intelligent AI Supply Chain Assistant Widget
 * Floating, context-aware chatbot UI connected to /api/chat & /api/chat/confirm-deal.
 */

(function () {
    const WELCOME_MESSAGE =
        "Hello! I'm your AI Supply Chain Assistant. I can help you manage deals, find reliable suppliers, analyze inventory, monitor risks, and understand your supply chain operations.";

    const SUGGESTED_QUESTIONS = [
        "Find the best supplier.",
        "Create a new deal.",
        "Check inventory.",
        "Analyze supplier risk.",
        "View demand forecasts.",
        "Explain agent negotiations.",
    ];

    const state = {
        open: false,
        sending: false,
        userId: null,
        sessionId: null,
        messages: [],
    };

    function formatTime(dateInput) {
        const d = dateInput ? new Date(dateInput) : new Date();
        return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    }

    function escapeHtml(str) {
        return String(str ?? "").replace(/[&<>"']/g, (m) => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;",
        }[m]));
    }

    function formatInlineMarkdown(escapedLine) {
        return escapedLine
            .replace(/`([^`]+)`/g, "<code>$1</code>")
            .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
            .replace(/\*([^*]+)\*/g, "<em>$1</em>");
    }

    function renderMarkdown(rawText) {
        const lines = String(rawText || "").replace(/\r\n/g, "\n").split("\n");
        const html = [];
        let i = 0;

        while (i < lines.length) {
            const line = lines[i];
            const trimmed = line.trim();

            // Markdown table detection
            if (
                trimmed.startsWith("|") &&
                i + 1 < lines.length &&
                /^\s*\|?[\s:-]+\|/.test(lines[i + 1])
            ) {
                const headerCells = trimmed
                    .replace(/^\|/, "")
                    .replace(/\|$/, "")
                    .split("|")
                    .map((c) => formatInlineMarkdown(escapeHtml(c.trim())));
                i += 2; // skip separator
                const bodyRows = [];
                while (i < lines.length && lines[i].trim().startsWith("|")) {
                    const rowCells = lines[i]
                        .trim()
                        .replace(/^\|/, "")
                        .replace(/\|$/, "")
                        .split("|")
                        .map((c) => formatInlineMarkdown(escapeHtml(c.trim())));
                    bodyRows.push(rowCells);
                    i++;
                }
                html.push(
                    `<div class="ai-chat-table-wrap"><table class="ai-chat-table"><thead><tr>${headerCells
                        .map((c) => `<th>${c}</th>`)
                        .join("")}</tr></thead><tbody>${bodyRows
                        .map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`)
                        .join("")}</tbody></table></div>`
                );
                continue;
            }

            // Headings
            if (/^###\s+/.test(trimmed)) {
                html.push(`<div class="ai-chat-h3">${formatInlineMarkdown(escapeHtml(trimmed.replace(/^###\s+/, "")))}</div>`);
                i++;
                continue;
            }
            if (/^##\s+/.test(trimmed)) {
                html.push(`<div class="ai-chat-h3">${formatInlineMarkdown(escapeHtml(trimmed.replace(/^##\s+/, "")))}</div>`);
                i++;
                continue;
            }

            // Unordered list
            if (/^[-*]\s+/.test(trimmed)) {
                const items = [];
                while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
                    items.push(
                        `<li>${formatInlineMarkdown(escapeHtml(lines[i].trim().replace(/^[-*]\s+/, "")))}</li>`
                    );
                    i++;
                }
                html.push(`<ul class="ai-chat-list">${items.join("")}</ul>`);
                continue;
            }

            // Ordered list
            if (/^\d+\.\s+/.test(trimmed)) {
                const items = [];
                while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
                    items.push(
                        `<li>${formatInlineMarkdown(escapeHtml(lines[i].trim().replace(/^\d+\.\s+/, "")))}</li>`
                    );
                    i++;
                }
                html.push(`<ol class="ai-chat-list">${items.join("")}</ol>`);
                continue;
            }

            if (trimmed === "") {
                i++;
                continue;
            }

            html.push(`<p>${formatInlineMarkdown(escapeHtml(line))}</p>`);
            i++;
        }

        return html.join("");
    }

    function resetConversationState() {
        state.sessionId = "chat-" + Math.random().toString(36).slice(2, 10) + "-" + Date.now();
        state.messages = [
            {
                id: "welcome-" + Date.now(),
                role: "assistant",
                content: WELCOME_MESSAGE,
                timestamp: new Date().toISOString(),
                isWelcome: true,
            },
        ];
    }

    function ensureRootElements() {
        let root = document.getElementById("ai-chatbot-root");
        if (root) return root;

        root = document.createElement("div");
        root.id = "ai-chatbot-root";
        root.innerHTML = `
            <button id="ai-chat-fab" class="ai-chat-fab" type="button" aria-label="Open AI Supply Chain Assistant" title="AI Supply Chain Assistant">
                <span class="ai-chat-fab-pulse"></span>
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M12 2a4 4 0 0 1 4 4v1h1a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3h-3l-2 3-2-3H7a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3h1V6a4 4 0 0 1 4-4z"/>
                    <circle cx="9.5" cy="12" r="1"/>
                    <circle cx="14.5" cy="12" r="1"/>
                </svg>
                <span class="ai-chat-fab-label">AI Assistant</span>
            </button>

            <section id="ai-chat-panel" class="ai-chat-panel" aria-hidden="true">
                <header class="ai-chat-header">
                    <div class="ai-chat-title-wrap">
                        <div class="ai-chat-avatar">🤖</div>
                        <div>
                            <div class="ai-chat-title">AI Supply Chain Assistant</div>
                            <div class="ai-chat-subtitle" id="ai-chat-subtitle">Context-Aware · Live DB & ML</div>
                        </div>
                    </div>
                    <div class="ai-chat-header-actions">
                        <button type="button" class="ai-chat-icon-btn" id="ai-chat-clear" title="Clear conversation">🗑️</button>
                        <button type="button" class="ai-chat-icon-btn" id="ai-chat-close" title="Close">✕</button>
                    </div>
                </header>

                <div id="ai-chat-messages" class="ai-chat-messages"></div>

                <form id="ai-chat-form" class="ai-chat-input-bar">
                    <textarea id="ai-chat-input" rows="1" placeholder="Ask about suppliers, deals, inventory, risks, forecasts..." maxlength="2000"></textarea>
                    <button type="submit" id="ai-chat-send" class="ai-chat-send-btn" title="Send message">Send</button>
                </form>
            </section>
        `;
        document.body.appendChild(root);

        document.getElementById("ai-chat-fab").addEventListener("click", () => toggleChat(true));
        document.getElementById("ai-chat-close").addEventListener("click", () => toggleChat(false));
        document.getElementById("ai-chat-clear").addEventListener("click", handleClearConversation);
        document.getElementById("ai-chat-form").addEventListener("submit", (e) => {
            e.preventDefault();
            submitChatInput();
        });

        const input = document.getElementById("ai-chat-input");
        input.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submitChatInput();
            }
        });
        input.addEventListener("input", () => {
            input.style.height = "auto";
            input.style.height = Math.min(input.scrollHeight, 110) + "px";
        });

        return root;
    }

    function toggleChat(forceOpen) {
        const panel = document.getElementById("ai-chat-panel");
        const fab = document.getElementById("ai-chat-fab");
        if (!panel || !fab) return;

        state.open = typeof forceOpen === "boolean" ? forceOpen : !state.open;
        panel.classList.toggle("open", state.open);
        panel.setAttribute("aria-hidden", state.open ? "false" : "true");
        fab.classList.toggle("hidden", state.open);

        if (state.open) {
            renderMessages();
            setTimeout(() => {
                const inp = document.getElementById("ai-chat-input");
                if (inp) inp.focus();
            }, 150);
        }
    }

    function renderMessages() {
        const container = document.getElementById("ai-chat-messages");
        if (!container) return;

        const parts = state.messages.map((msg) => {
            const isUser = msg.role === "user";
            const rowClass = isUser ? "ai-msg-row user" : "ai-msg-row assistant";
            const bubbleClass = isUser ? "ai-msg-bubble user" : `ai-msg-bubble assistant ${msg.isError ? "error" : ""}`;

            const bodyHtml = isUser
                ? `<p>${escapeHtml(msg.content).replace(/\n/g, "<br>")}</p>`
                : renderMarkdown(msg.content);

            let suggestionsHtml = "";
            if (msg.isWelcome && state.messages.length === 1) {
                suggestionsHtml = `
                    <div class="ai-chat-suggestions">
                        ${SUGGESTED_QUESTIONS.map(
                            (q) =>
                                `<button type="button" class="ai-suggest-chip" data-suggest="${escapeHtml(q)}">${escapeHtml(q)}</button>`
                        ).join("")}
                    </div>
                `;
            }

            let pendingHtml = "";
            if (msg.pendingAction && msg.pendingAction.type === "create_deal") {
                const pa = msg.pendingAction;
                const status = msg.actionStatus || "PENDING";
                pendingHtml = `
                    <div class="ai-confirm-card">
                        <div class="ai-confirm-title">📋 ${escapeHtml(pa.title || "Confirm New Deal")}</div>
                        <div class="ai-confirm-grid">
                            <div><span>Product:</span><b>${escapeHtml(pa.product_name)}</b></div>
                            <div><span>Quantity:</span><b>${Number(pa.quantity).toLocaleString()} units</b></div>
                            <div><span>Selected Supplier:</span><b>${escapeHtml(pa.supplier_name)}</b></div>
                            <div><span>Delivery Requirement:</span><b>${Number(pa.required_delivery_days)} days</b></div>
                            <div><span>Opening Offer:</span><b>₹${Number(pa.initial_offer_price).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}/unit</b></div>
                        </div>
                        ${
                            status === "PENDING"
                                ? `<div class="ai-confirm-actions">
                                        <button type="button" class="btn-sm success ai-confirm-btn" data-msg-id="${escapeHtml(msg.id)}">Confirm</button>
                                        <button type="button" class="btn-sm secondary ai-cancel-btn" data-msg-id="${escapeHtml(msg.id)}">Cancel</button>
                                   </div>`
                                : status === "SUBMITTING"
                                ? `<div class="ai-confirm-status">Submitting deal to backend…</div>`
                                : status === "CONFIRMED"
                                ? `<div class="ai-confirm-status confirmed">✅ Deal confirmed & negotiation started (Request #${escapeHtml(msg.createdRequestId)})</div>`
                                : `<div class="ai-confirm-status cancelled">Cancelled — no deal was created.</div>`
                        }
                    </div>
                `;
            }

            let quickActionsHtml = "";
            if (Array.isArray(msg.quickActions) && msg.quickActions.length > 0) {
                quickActionsHtml = `
                    <div class="ai-quick-actions">
                        ${msg.quickActions
                            .map((qa, idx) => {
                                if (qa.page) {
                                    return `<button type="button" class="btn-sm secondary ai-nav-action" data-page="${escapeHtml(qa.page)}" data-param="${escapeHtml(qa.param ?? "")}">${escapeHtml(qa.label)}</button>`;
                                }
                                if (qa.prompt) {
                                    return `<button type="button" class="btn-sm ai-prompt-action" data-prompt="${escapeHtml(qa.prompt)}" data-idx="${idx}">${escapeHtml(qa.label)}</button>`;
                                }
                                return "";
                            })
                            .join("")}
                    </div>
                `;
            }

            const toolsBadge =
                !isUser && Array.isArray(msg.toolsUsed) && msg.toolsUsed.length > 0
                    ? `<div class="ai-tools-meta">Sources: ${escapeHtml([...new Set(msg.toolsUsed)].join(", "))}</div>`
                    : "";

            return `
                <div class="${rowClass}">
                    <div class="${bubbleClass}">
                        <div class="ai-msg-content">${bodyHtml}</div>
                        ${suggestionsHtml}
                        ${pendingHtml}
                        ${quickActionsHtml}
                        ${toolsBadge}
                        <div class="ai-msg-time">${formatTime(msg.timestamp)}</div>
                    </div>
                </div>
            `;
        });

        if (state.sending) {
            parts.push(`
                <div class="ai-msg-row assistant">
                    <div class="ai-msg-bubble assistant">
                        <div class="ai-typing-indicator" aria-label="AI is typing">
                            <span></span><span></span><span></span>
                        </div>
                    </div>
                </div>
            `);
        }

        container.innerHTML = parts.join("");
        container.scrollTop = container.scrollHeight;

        // Bind interactive controls inside messages
        container.querySelectorAll(".ai-suggest-chip").forEach((btn) => {
            btn.addEventListener("click", () => sendMessage(btn.getAttribute("data-suggest")));
        });
        container.querySelectorAll(".ai-prompt-action").forEach((btn) => {
            btn.addEventListener("click", () => sendMessage(btn.getAttribute("data-prompt")));
        });
        container.querySelectorAll(".ai-nav-action").forEach((btn) => {
            btn.addEventListener("click", () => {
                const page = btn.getAttribute("data-page");
                const paramRaw = btn.getAttribute("data-param");
                const param = paramRaw ? (isNaN(Number(paramRaw)) ? paramRaw : Number(paramRaw)) : null;
                if (typeof navigate === "function") {
                    navigate(page, param);
                }
            });
        });
        container.querySelectorAll(".ai-confirm-btn").forEach((btn) => {
            btn.addEventListener("click", () => handleDealConfirm(btn.getAttribute("data-msg-id")));
        });
        container.querySelectorAll(".ai-cancel-btn").forEach((btn) => {
            btn.addEventListener("click", () => handleDealCancel(btn.getAttribute("data-msg-id")));
        });
    }

    async function submitChatInput() {
        const input = document.getElementById("ai-chat-input");
        if (!input || state.sending) return;
        const text = input.value.trim();
        if (!text) return;
        input.value = "";
        input.style.height = "auto";
        await sendMessage(text);
    }

    async function sendMessage(text) {
        if (!text || state.sending) return;
        const authToken = localStorage.getItem("sc_token");
        if (!authToken) {
            if (typeof showToast === "function") {
                showToast("Please sign in to use the AI Supply Chain Assistant.", "danger");
            }
            return;
        }

        state.messages.push({
            id: "u-" + Date.now(),
            role: "user",
            content: text,
            timestamp: new Date().toISOString(),
        });
        state.sending = true;
        renderMessages();

        const sendBtn = document.getElementById("ai-chat-send");
        if (sendBtn) sendBtn.disabled = true;

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${authToken}`,
                },
                body: JSON.stringify({
                    message: text,
                    session_id: state.sessionId,
                }),
            });

            const data = await res.json().catch(() => ({ detail: res.statusText }));
            if (res.status === 401) {
                if (typeof logout === "function") logout();
                return;
            }
            if (!res.ok) {
                throw new Error(data.detail || "AI Assistant could not process your request.");
            }

            if (data.session_id) state.sessionId = data.session_id;
            state.messages.push({
                id: "a-" + Date.now(),
                role: "assistant",
                content: data.reply,
                toolsUsed: data.tools_used || [],
                pendingAction: data.pending_action || null,
                actionStatus: data.pending_action ? "PENDING" : null,
                quickActions: data.quick_actions || [],
                timestamp: data.timestamp || new Date().toISOString(),
            });
        } catch (err) {
            state.messages.push({
                id: "err-" + Date.now(),
                role: "assistant",
                content: `⚠️ **Assistant Error:** ${err.message}`,
                isError: true,
                timestamp: new Date().toISOString(),
            });
        } finally {
            state.sending = false;
            if (sendBtn) sendBtn.disabled = false;
            renderMessages();
        }
    }

    async function handleDealConfirm(msgId) {
        const msg = state.messages.find((m) => m.id === msgId);
        if (!msg || !msg.pendingAction || msg.actionStatus !== "PENDING") return;

        const authToken = localStorage.getItem("sc_token");
        if (!authToken) return;

        msg.actionStatus = "SUBMITTING";
        renderMessages();

        const pa = msg.pendingAction;
        try {
            const res = await fetch("/api/chat/confirm-deal", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${authToken}`,
                },
                body: JSON.stringify({
                    product_id: pa.product_id,
                    quantity: pa.quantity,
                    required_delivery_days: pa.required_delivery_days,
                    supplier_id: pa.supplier_id,
                    initial_offer_price: pa.initial_offer_price,
                    session_id: state.sessionId,
                }),
            });
            const data = await res.json().catch(() => ({ detail: res.statusText }));
            if (!res.ok) {
                throw new Error(data.detail || "Failed to confirm deal.");
            }

            msg.actionStatus = "CONFIRMED";
            msg.createdRequestId = data.request_id;
            state.messages.push({
                id: "deal-ok-" + Date.now(),
                role: "assistant",
                content:
                    `✅ **Deal Created!** Procurement Request **#${data.request_id}** (Negotiation **#${data.negotiation_id}**) ` +
                    `has been submitted to **${pa.supplier_name}** for **${Number(pa.quantity).toLocaleString()} units of ${pa.product_name}** ` +
                    `@ **₹${Number(data.initial_offer_price).toLocaleString(undefined, { minimumFractionDigits: 2 })}**/unit.`,
                quickActions: [
                    { label: `Open Negotiation #${data.request_id}`, page: "negotiation", param: data.request_id },
                ],
                timestamp: new Date().toISOString(),
            });
            if (typeof showToast === "function") {
                showToast(`Deal #${data.request_id} created successfully!`, "success");
            }
        } catch (err) {
            msg.actionStatus = "PENDING";
            state.messages.push({
                id: "deal-err-" + Date.now(),
                role: "assistant",
                content: `⚠️ **Could not create deal:** ${err.message}`,
                isError: true,
                timestamp: new Date().toISOString(),
            });
        } finally {
            renderMessages();
        }
    }

    function handleDealCancel(msgId) {
        const msg = state.messages.find((m) => m.id === msgId);
        if (!msg || msg.actionStatus !== "PENDING") return;
        msg.actionStatus = "CANCELLED";
        state.messages.push({
            id: "deal-cancel-" + Date.now(),
            role: "assistant",
            content: "Deal creation cancelled. Let me know if you want to adjust the product, quantity, deadline, or supplier.",
            timestamp: new Date().toISOString(),
        });
        renderMessages();
    }

    async function handleClearConversation() {
        const authToken = localStorage.getItem("sc_token");
        const oldSessionId = state.sessionId;
        resetConversationState();
        renderMessages();

        if (authToken && oldSessionId) {
            fetch("/api/chat/clear", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${authToken}`,
                },
                body: JSON.stringify({ session_id: oldSessionId }),
            }).catch(() => {});
        }
    }

    window.mountAiAssistant = function (user) {
        if (!user) return;
        ensureRootElements();
        if (state.userId !== user.user_id || state.messages.length === 0) {
            state.userId = user.user_id;
            resetConversationState();
        }
        const sub = document.getElementById("ai-chat-subtitle");
        if (sub) {
            sub.textContent = `${user.role} · Live DB & ML Context`;
        }
        const root = document.getElementById("ai-chatbot-root");
        if (root) root.style.display = "block";
        if (state.open) renderMessages();
    };

    window.unmountAiAssistant = function () {
        state.open = false;
        state.userId = null;
        state.messages = [];
        const root = document.getElementById("ai-chatbot-root");
        if (root) root.remove();
    };
})();
