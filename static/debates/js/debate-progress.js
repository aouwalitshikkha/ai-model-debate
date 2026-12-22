"use strict";
(function () {
  const progress = document.getElementById("live-progress");
  if (!progress) return;
  const endpoint = progress.dataset.progressUrl;
  let previous = "";
  async function poll() {
    try {
      const response = await fetch(endpoint, {
        headers: { "Accept": "application/json" },
        cache: "no-store",
        credentials: "same-origin"
      });
      if (!response.ok) return;
      const data = await response.json();
      const signature = JSON.stringify(data);
      const participantDone = data.participants.filter(item =>
        ["completed", "failed", "cancelled"].includes(item.status)
      ).length;
      const roundsDone = data.rounds.filter(item =>
        ["completed", "partial", "failed", "cancelled"].includes(item.status)
      ).length;
      progress.textContent = "Live · " + data.debate_status + " · Participants " +
        participantDone + "/" + data.participants.length +
        (data.structured_status ? " · Structured debate " + data.structured_status +
        " · Rounds " + roundsDone + "/" + data.rounds.length : "");
      if (previous && signature !== previous) window.location.reload();
      previous = signature;
    } catch (_error) {
      progress.textContent = "Live progress temporarily unavailable.";
    }
  }
  poll();
  window.setInterval(poll, 4000);
})();
