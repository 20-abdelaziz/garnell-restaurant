// Progressive enhancement: every form here also works as a plain page load.
const $ = (selector, root = document) => root.querySelector(selector);
const text = JSON.parse($("#js-text").textContent); // translated by the server

/* ---------- Toasts ---------- */
const toasts = $("[data-toasts]");

function dismissLater(toast) {
  setTimeout(() => toast.remove(), 5000);
}

function toast(message, kind = "success") {
  const p = document.createElement("p");
  p.className = `toast ${kind}`;
  p.textContent = message;
  toasts.append(p);
  dismissLater(p);
}

[...toasts.children].forEach(dismissLater);

/* ---------- Header ---------- */
$("[data-theme-toggle]").addEventListener("click", () => {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  const next = (root.dataset.theme || system) === "dark" ? "light" : "dark";
  root.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch { /* not saved, still applied */ }
});

$("[data-nav-toggle]").addEventListener("click", (event) => {
  const open = $("#nav").classList.toggle("open");
  event.currentTarget.setAttribute("aria-expanded", open);
});

// The language menu closes on a click elsewhere or on Escape.
const lang = $("[data-lang]");
document.addEventListener("click", (event) => {
  if (!lang.contains(event.target)) lang.open = false;
});
lang.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  lang.open = false;
  $("summary", lang).focus();
});

/* ---------- Helpers ---------- */
async function postForm({ action, body }) {
  const response = await fetch(action, {
    method: "POST",
    body,
    headers: { Accept: "application/json" },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || text.failed);
  return data;
}

function debounce(fn, wait) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

/* ---------- Forms (delegated, because menu results are replaced live) ---------- */
document.addEventListener("submit", async (event) => {
  const form = event.target;

  if (form.dataset.confirm && !confirm(form.dataset.confirm)) {
    event.preventDefault();
    return;
  }

  if (form.matches("[data-add]")) {
    event.preventDefault();
    const button = $("button:not([type=button])", form);
    button.disabled = true;
    try {
      const { count, message } = await postForm({ action: form.action, body: new FormData(form) });
      const badge = $("[data-cart-count]");
      badge.textContent = count;
      badge.hidden = !count;
      toast(message);
    } catch (error) {
      toast(error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  if (form.matches("[data-favourite]")) {
    event.preventDefault();
    try {
      const { favourite } = await postForm({ action: form.action, body: new FormData(form) });
      $("button", form).setAttribute("aria-pressed", favourite);
    } catch (error) {
      toast(error.message, "error");
    }
  }
});

/* ---------- Quantity steppers ---------- */
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-step]");
  if (!button) return;
  const input = $("input", button.parentElement);
  const value = (parseInt(input.value, 10) || 0) + Number(button.dataset.step);
  input.value = Math.min(Number(input.max), Math.max(Number(input.min), value));
  input.dispatchEvent(new Event("change", { bubbles: true }));
});

document.querySelectorAll("[data-quantity]").forEach((form) => {
  const send = debounce(() => form.requestSubmit(), 400);
  form.addEventListener("change", send);
});

/* ---------- Live menu filters ---------- */
const filters = $("[data-filters]");
if (filters) {
  const results = $("[data-results]");
  let request;

  const load = async () => {
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(filters)) if (value) params.append(key, value);
    const url = `${location.pathname}${params.size ? `?${params}` : ""}`;
    request?.abort();
    request = new AbortController();
    try {
      const response = await fetch(url, { headers: { "X-Partial": "1" }, signal: request.signal });
      if (!response.ok) throw new Error();
      results.innerHTML = await response.text();
      history.replaceState(null, "", url);
    } catch (error) {
      if (error.name !== "AbortError") toast(text.menuFailed, "error");
    }
  };

  const loadSoon = debounce(load, 250);
  filters.addEventListener("input", (event) => (event.target.type === "search" ? loadSoon() : load()));
  filters.addEventListener("submit", (event) => {
    event.preventDefault();
    load();
  });
}

/* ---------- Checkout: pickup hides the address and the fee ---------- */
const checkout = $("[data-checkout]");
if (checkout) {
  const subtotal = Number(checkout.dataset.subtotal);
  const address = $("[name=address]", checkout);
  // Same format as money() in core/formatting.py.
  const money = (value) => text.money.replace("%(amount)s", value
    .toLocaleString("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).replace(/\.00$/, ""));
  const update = () => {
    const delivery = $("[name=fulfilment]:checked", checkout)?.value !== "pickup";
    const fee = delivery ? Number(checkout.dataset.fee) : 0;
    address.closest(".field").hidden = !delivery;
    address.required = delivery;
    $("[data-fee-text]").textContent = fee ? money(fee) : text.free;
    $("[data-total]").textContent = money(subtotal + fee);
  };
  checkout.addEventListener("change", update);
  checkout.addEventListener("submit", () => { $("aside button", checkout).disabled = true; });
  // Coming back with the browser's Back button must not leave the button dead.
  addEventListener("pageshow", () => { $("aside button", checkout).disabled = false; });
  update();
}

/* ---------- Booking: load free times for the chosen date and party ---------- */
const booking = $("[data-booking]");
if (booking) {
  const box = $("[data-slots]", booking);
  const say = (message) => {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = message;
    box.replaceChildren(p);
  };
  let latest = 0;

  const load = async () => {
    const id = ++latest;
    const chosen = $("[name=time]:checked", booking)?.value;
    const params = new URLSearchParams({ date: booking.date.value, guests: booking.guests.value });
    try {
      const response = await fetch(`${booking.dataset.slotsUrl}?${params}`);
      if (id !== latest) return;
      if (!response.ok) return say(text.badDate);
      const { slots } = await response.json();
      if (id !== latest) return;
      if (!slots.length) return say(text.noBookings);
      if (!slots.some((slot) => slot.available)) return say(text.full);
      box.replaceChildren(...slots.map(({ time, label, available }) => {
        const wrapper = document.createElement("label");
        const input = Object.assign(document.createElement("input"), {
          type: "radio", name: "time", value: time, required: true,
          disabled: !available, checked: available && time === chosen,
        });
        const shown = document.createElement("span");
        shown.textContent = label;
        wrapper.append(input, shown);
        return wrapper;
      }));
    } catch {
      if (id === latest) say(text.slotsFailed);
    }
  };
  booking.date.addEventListener("change", load);
  booking.guests.addEventListener("change", load);
}

/* ---------- Order tracking ---------- */
const tracked = $("[data-poll]");
if (tracked) {
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const response = await fetch(tracked.dataset.poll);
      const { status } = await response.json();
      if (status && status !== tracked.dataset.status) location.reload();
    } catch { /* offline: try again on the next tick */ }
  }, 10000);
}
