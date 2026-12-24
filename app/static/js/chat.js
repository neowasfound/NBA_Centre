(() => {
    const widget = document.querySelector(".nba-chat");
    if (!widget) return;
    const launcher = widget.querySelector(".chat-launcher");
    const panel = widget.querySelector(".chat-panel");
    const input = widget.querySelector("input");
    const form = widget.querySelector("form");
    const log = widget.querySelector(".chat-messages");
    const send = form.querySelector("button");
    const suggestions = widget.querySelectorAll(".chat-suggestions button");
    let busy = false;
    let context = {};

    function setOpen(open) {
        panel.hidden = !open;
        launcher.setAttribute("aria-expanded", String(open));
        if (open) input.focus();
        else launcher.focus();
    }
    launcher.addEventListener("click", () => setOpen(panel.hidden));
    widget.querySelector(".chat-close").addEventListener("click", () => setOpen(false));
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !panel.hidden) setOpen(false);
    });

    function appendMessage(text, role, link) {
        const bubble = document.createElement("p");
        bubble.className = `chat-bubble ${role}`;
        bubble.textContent = text;
        if (link && link.url && (link.url.startsWith("/") || link.url.startsWith("https://www.espn.com/nba/"))) {
            const anchor = document.createElement("a");
            anchor.href = link.url;
            anchor.textContent = link.label;
            if (link.url.startsWith("https://")) {
                anchor.target = "_blank";
                anchor.rel = "noopener";
            }
            bubble.append(document.createElement("br"), anchor);
        }
        log.append(bubble);
        log.scrollTop = log.scrollHeight;
        return bubble;
    }

    async function submitMessage(value) {
        const message = value.trim();
        if (!message || busy) return;
        busy = true;
        send.disabled = true;
        suggestions.forEach(button => { button.disabled = true; });
        input.value = "";
        appendMessage(message, "user");
        const loading = appendMessage("Checking…", "bot");
        try {
            const response = await fetch(widget.dataset.chatUrl, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message, context })
            });
            const result = await response.json();
            if (result.context) context = result.context;
            loading.remove();
            const bubble = appendMessage(result.text || "Please try again.", "bot", result.link);
            if (result.mode === "ai") {
                const badge = document.createElement("small");
                badge.className = "chat-ai-badge";
                badge.textContent = "AI assisted";
                bubble.append(badge);
            }
        } catch {
            loading.remove();
            appendMessage("The assistant is unavailable. Please try again.", "bot");
        } finally {
            busy = false;
            send.disabled = false;
            suggestions.forEach(button => { button.disabled = false; });
        }
    }
    form.addEventListener("submit", event => {
        event.preventDefault();
        submitMessage(input.value);
    });
    suggestions.forEach(button => button.addEventListener("click", () => submitMessage(button.textContent)));
    widget.querySelector(".chat-reset").addEventListener("click", () => {
        if (busy) return;
        context = {};
        log.replaceChildren();
        appendMessage("Hi! Ask me about NBA games, standings, teams or players.", "bot");
        input.focus();
    });
})();
