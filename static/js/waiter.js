// The "Ask the waiter" panel. Uses $, text and postForm from app.js.
{
  const root = $("[data-waiter]");
  const panel = $(".waiter-panel", root);
  const opener = $("[data-waiter-toggle]", root);
  const log = $("[data-waiter-log]", root);
  const form = $("form", root);
  const token = $("[name=csrfmiddlewaretoken]", form).value;
  root.hidden = false;

  const show = (open) => {
    panel.hidden = !open;
    opener.setAttribute("aria-expanded", open);
    root.classList.toggle("open", open);
    (open ? form.question : opener).focus();
  };
  opener.addEventListener("click", () => show(panel.hidden));
  $("[data-waiter-close]", root).addEventListener("click", () => show(false));
  panel.addEventListener("keydown", (event) => event.key === "Escape" && show(false));

  // Everything is added as text, never as HTML: replies come from a model.
  const say = (words, kind = "say") => {
    const p = document.createElement("p");
    p.className = kind;
    p.dir = "auto";
    p.textContent = words;
    log.append(p);
    log.scrollTop = log.scrollHeight;
    return p;
  };

  const dishRow = ({ id, name, price, url, image }) => {
    const row = document.createElement("div");
    row.className = "waiter-dish";
    const img = Object.assign(new Image(56, 56), { src: image, alt: "" });
    const link = Object.assign(document.createElement("a"), { href: url, textContent: name });
    const cost = Object.assign(document.createElement("span"), { textContent: price });
    const about = document.createElement("div");
    about.append(link, cost);
    const add = document.createElement("form");
    add.action = root.dataset.cartUrl.replace(/0(?=\/?$)/, id);
    add.method = "post";
    add.dataset.add = "";
    const csrf = Object.assign(document.createElement("input"), {
      type: "hidden", name: "csrfmiddlewaretoken", value: token,
    });
    const button = Object.assign(document.createElement("button"), {
      className: "btn small-btn", textContent: text.add, ariaLabel: `${text.add}: ${name}`,
    });
    add.append(csrf, button);
    row.append(img, about, add);
    return row;
  };

  const ask = async (question) => {
    $("[data-waiter-ideas]", log)?.remove();
    say(question, "say mine");
    const button = $("button", form);
    button.disabled = true;
    const waiting = say(text.thinking, "say waiting");
    try {
      const body = new FormData();
      body.set("question", question);
      body.set("csrfmiddlewaretoken", token);
      const { reply, dishes, ai } = await postForm({ action: root.dataset.url, body });
      waiting.remove();
      const answer = say(reply);
      log.append(...dishes.map(dishRow));
      say(ai ? text.byAi : text.byRules, "waiter-note");
      answer.scrollIntoView({ block: "nearest" });
    } catch (error) {
      waiting.remove();
      say(error.message, "say failed");
    } finally {
      button.disabled = false;
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = form.question.value.trim();
    if (!question) return;
    form.reset();
    ask(question);
  });
  $("[data-waiter-ideas]", log).addEventListener("click", (event) => {
    if (event.target.matches("button")) ask(event.target.textContent);
  });
}
