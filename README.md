# Garnell: restaurant ordering and booking

A full-stack Django site for a sushi restaurant. Guests browse the menu, order for delivery or pickup and book tables. Staff run the day from a dashboard. The site speaks English, Arabic (right to left), French and Spanish, and has an AI waiter that recommends dishes from the live menu.

## Demo

<p align="center">
  <a href="docs/demo.mp4"><img src="docs/demo.webp" width="800" alt="Demo video"></a>
  <br><sub>Search, order, check out, switch to Arabic and manage orders from the staff dashboard. Recorded with demo data. <a href="docs/demo.mp4">Watch the full-quality video</a></sub>
</p>

![Home page](docs/home.png)

| Menu | Booking |
| --- | --- |
| ![Menu](docs/menu.png) | ![Booking](docs/booking.png) |

| Arabic | Ask the waiter (keyword answers, no API key set) |
| --- | --- |
| ![Arabic home page](docs/arabic.png) | ![Ask the waiter](docs/waiter.jpg) |

## Features

**Guests**
- Menu with live search, category and diet filters, and sorting
- Cart, checkout as guest or member, and an order page that updates as the kitchen works
- Table booking that shows only the times with enough free seats
- Accounts with order history, one-click reorder, favourites and password reset by email
- Reviews open only to customers whose order with that dish was completed
- "Often ordered together" suggestions, taken from real orders
- Four languages, for the interface, the menu and emails
- An animated home page with a sushi conveyor belt, which respects the reduced-motion setting
- Light and dark themes, responsive down to phones, usable without JavaScript

**Staff**
- Dashboard with daily sales, best sellers, today's tables and the order queue
- Order steps enforced on the server: received, preparing, ready, completed
- Menu, bookings, messages, FAQs, translations, opening hours, capacity and delivery fees managed in the Django admin

**AI (Google Gemini, free plan)**
- "Ask the waiter" answers in the guest's language and suggests dishes. Suggestions are checked against the database, so it can't offer a dish that is sold out or doesn't exist.
- An admin action drafts missing menu translations.
- Without an API key, or when the API fails or the daily limit is reached, a keyword search over the same menu answers instead.

**Security**
- Two-step login with an authenticator app and single-use recovery codes, which are stored hashed
- Login attempts limited per account and per address; other forms are rate limited too
- An activity log, and signing out of all other devices
- A strict Content Security Policy with no inline scripts, secure cookies and HSTS in production
- An order or booking made from an account opens only for that account and staff

## Worth a look in the code

- [`book_table/availability.py`](book_table/availability.py) finds the peak number of seated guests during a new party's stay, so parties that never overlap are not counted together. It uses a difference array and prefix sums, so a day costs O(bookings + slots) and finding the next free date takes one query. The check and the save share one write-locked transaction, so two people can't take the last seats.
- [`orders/cart.py`](orders/cart.py) keeps only ids and quantities in the session. Prices always come from the database, and orders keep a copy of the price paid.
- [`menu/migrations/0002_import_old_posts.py`](menu/migrations/0002_import_old_posts.py) moves the first version's data, where dishes were blog posts, into the new models.
- [`assistant/waiter.py`](assistant/waiter.py) builds the prompt from the menu, asks for structured output and falls back to local answers.
- [`security/`](security) holds two-step login, throttling and the security headers.
- [`core/translation.py`](core/translation.py) loads translations with one extra query per page, not one per dish. Tests check that query counts do not grow with the menu.
- The test suite covers capacity, time limits, order rules, permissions, CSRF and redirects.

## Built with

Python 3.12, Django 5.2 LTS, SQLite, WhiteNoise, the OpenAI SDK (pointed at Gemini), and plain HTML, CSS and JavaScript with no front-end framework.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo    # add --with-orders to fill the dashboard with sample orders
python manage.py createsuperuser
python manage.py runserver
```

Open http://localhost:8000. The dashboard is at `/dashboard/` for staff accounts. Emails are printed in the terminal.

To turn on the AI features, create a free key at https://aistudio.google.com/apikey, put it in a file named `.env` next to `manage.py` and restart the server:

```
AI_API_KEY=your-key
```

On the free plan Google may use the questions to improve its products, so the panel asks guests to leave out personal details. Any service with an OpenAI-style API works too: set `AI_BASE_URL` and `AI_MODEL`. For example, Ollama on your own computer needs no account: `AI_BASE_URL=http://localhost:11434/v1`, `AI_API_KEY=ollama` and the name of a model you have pulled.

Run the tests with `python manage.py test --parallel`. They never call the AI service. Lint with `pip install ruff` and `ruff check .`.

To change interface translations, edit `locale/*/LC_MESSAGES/django.po` and run `python manage.py compilemessages` (needs GNU gettext).

## Deploy

Copy `.env.example` to `.env` and fill it in, then run `migrate` and `collectstatic` and serve `myproject.wsgi`. WhiteNoise serves static files. Set `REDIS_URL` (and `pip install redis`) when you run more than one server process, so they share rate limits. Set `DJANGO_TRUST_PROXY` only behind a proxy you control. Uploaded dish photos in `media/` need to be served by the web server.

## Note

This is a portfolio project. It is not run by or affiliated with any restaurant, and no real orders or payments are taken. Dish photos come from Unsplash, listed in [docs/photo-credits.md](docs/photo-credits.md).
