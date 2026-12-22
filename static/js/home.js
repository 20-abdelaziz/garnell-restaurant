// The belt moves by CSS alone. This adds the pause button.
{
  const belt = $("[data-belt]");
  if (belt) {
    const button = $("[data-belt-pause]", belt);
    button.hidden = false;
    button.addEventListener("click", () => {
      const paused = belt.classList.toggle("paused");
      button.setAttribute("aria-pressed", paused);
    });
  }
}
