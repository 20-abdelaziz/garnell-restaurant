// Runs before the first paint so a saved theme never flashes the wrong colours.
(() => {
  try {
    const saved = localStorage.getItem("theme");
    if (saved) document.documentElement.dataset.theme = saved;
  } catch { /* storage blocked: follow the system theme */ }
})();
