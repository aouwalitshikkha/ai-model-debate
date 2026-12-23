"use strict";
(function () {
  const root = document.getElementById("chat-root");
  if (!root) return;
  const windowEl = document.getElementById("chat-window");
  function scrollToLatest() {
    if (windowEl) windowEl.scrollTop = windowEl.scrollHeight;
  }
  scrollToLatest();
  window.addEventListener("load", scrollToLatest);
  window.requestAnimationFrame(function () {
    scrollToLatest();
    window.requestAnimationFrame(scrollToLatest);
  });
  window.setTimeout(scrollToLatest, 150);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(scrollToLatest);

  const endpoint = root.dataset.progressUrl;
  const initialStatus = root.dataset.status || "";
  if (!endpoint || !["queued", "running"].includes(initialStatus)) return;
  const liveText = document.getElementById("live-text");
  let previous = "";
  let timer = null;

  async function poll() {
    try {
      const response = await fetch(endpoint, {
        headers: { "Accept": "application/json" },
        cache: "no-store",
        credentials: "same-origin"
      });
      if (!response.ok) return;
      const data = await response.json();
      const signature = JSON.stringify([
        data.debate_status, data.message_count, data.last_sequence, data.failed
      ]);
      if (liveText) {
        liveText.textContent = "Live · " + data.debate_status + " · " +
          data.completed + " / " + data.total_messages + " messages" +
          (data.failed ? " · " + data.failed + " failed" : "");
      }
      if (previous && signature !== previous) {
        window.location.reload();
        return;
      }
      previous = signature;
      if (!["queued", "running"].includes(data.debate_status) && timer) {
        clearInterval(timer);
        timer = null;
      }
    } catch (_error) {
      if (liveText) liveText.textContent = "Live progress temporarily unavailable.";
    }
  }
  timer = window.setInterval(poll, 2500);
  poll();
})();
