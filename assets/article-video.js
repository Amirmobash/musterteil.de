"use strict";

for (const button of document.querySelectorAll(".video-toggle")) {
    const container = document.getElementById(button.getAttribute("aria-controls"));
    if (!container) continue;

    const url = new URL(button.dataset.player);
    const isYouTube = url.origin === "https://www.youtube-nocookie.com" && /^\/embed\/[\w-]{11}$/.test(url.pathname);
    const isVimeo = url.origin === "https://player.vimeo.com" && /^\/video\/[1-9]\d+$/.test(url.pathname);
    const isLinkedIn = url.origin === "https://www.linkedin.com" && /^\/embed\/feed\/update\/urn:li:ugcPost:[1-9]\d+$/.test(url.pathname);
    if (!(isLinkedIn && !url.search) && (!(isYouTube || isVimeo) || url.searchParams.get("autoplay") !== "0")) continue;

    button.hidden = false;
    button.addEventListener("click", () => {
        if (button.getAttribute("aria-expanded") === "true") {
            container.replaceChildren();
            container.hidden = true;
            button.setAttribute("aria-expanded", "false");
            button.textContent = button.dataset.load;
            return;
        }

        const frame = document.createElement("iframe");
        frame.title = button.dataset.title;
        frame.referrerPolicy = "strict-origin";
        frame.allow = "autoplay 'none'; encrypted-media; fullscreen; picture-in-picture";
        frame.allowFullscreen = true;
        frame.src = url.href;
        container.append(frame);
        container.hidden = false;
        button.setAttribute("aria-expanded", "true");
        button.textContent = button.dataset.remove;
    });
}
