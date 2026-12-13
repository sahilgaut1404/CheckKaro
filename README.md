# CheckKaro

CheckKaro is an event ticket booking app for the Incubyte Software Craftsperson Apprenticeship assessment. Users can find upcoming events, book several tickets together and cancel just the tickets they no longer need. Administrators manage events and seat availability.

![CheckKaro Discover page showing Delhi's Music Festival, event search and category filters](docs/screenshots/discover.webp)

## How booking works

Suppose five friends book tickets to Delhi’s Music Festival at ₹800 each. Two can no longer attend. The person who made the booking can cancel two tickets and keep the other three under the same booking ID.

| Stage | Seats available | Active tickets | Active value | Booking status |
|---|---:|---:|---:|---|
| Before booking | 100 | 0 | ₹0 | No booking |
| Book five | 95 | 5 | ₹4,000 | Confirmed |
| Cancel two | 97 | 3 | ₹2,400 | Confirmed |
| Cancel the remaining three | 100 | 0 | ₹0 | Cancelled |

The original booking still records five tickets and ₹4,000, even if an administrator changes the price later. CheckKaro tracks booking values. It does not collect payments or issue refunds.

The [booking service](backend/bookings/services.py) runs seat changes and booking updates in a single database transaction. It locks the event row before checking availability so two booking requests cannot both take the last seat. Cancellation also locks the booking, checks ownership and rejects requests after the event starts. The interface sends the number of tickets it expects to be active so the server can reject an outdated cancellation request.

## Local setup

The project uses **Django REST Framework, PostgreSQL and Simple JWT** on the backend and **React, Vite and Tailwind CSS** on the frontend. The commands below use Windows PowerShell. The development setup used Python 3.14, Node.js 24, npm and PostgreSQL 18.

### 1. Clone the repository and prepare PostgreSQL

```powershell
git clone https://github.com/sahilgaut1404/CheckKaro.git
Set-Location CheckKaro
```

Start PostgreSQL. In pgAdmin, open the Query Tool for the existing `postgres` database and run this once.

```sql
CREATE DATABASE checkkaro_db;
```

Use a local PostgreSQL role that owns the database or can create tables in it. Django’s test runner also needs permission to create a separate test database.

### 2. Configure Django

From the repository root, run the following in the first terminal.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Edit `backend/.env` using the values below. Paste the generated secret between the quotes and use your own PostgreSQL credentials. Keep this file out of Git.

```dotenv
SECRET_KEY='replace-with-the-generated-secret'
DEBUG=True
DB_NAME=checkkaro_db
DB_USER=postgres
DB_PASSWORD='replace-with-your-local-password'
DB_HOST=localhost
DB_PORT=5432
GOOGLE_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
```

Only live **Baat Karo** replies require a Gemini key. To enable them, create a key in [Google AI Studio](https://aistudio.google.com/apikey), set `GOOGLE_API_KEY` in the backend file and restart Django. The booking flow and automated tests can run with the key blank.

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Keep this terminal open. The API runs at `http://127.0.0.1:8000/api`. The administrator account you just created can manage events through the React app.

### 3. Start React

Open a second terminal at the repository root.

```powershell
Set-Location frontend
Copy-Item .env.example .env
npm ci
npm run dev
```

The frontend reads `VITE_API_URL=http://127.0.0.1:8000/api`. Open [CheckKaro on localhost](http://localhost:5173). A new database starts with an empty event list.

## Try a booking

1. Sign in as the administrator. Open **Manage events → Add event**.
2. Create a concert with a unique code such as `EVT001`, a future date and time, a price of ₹800 and 100 seats. The interface uses Indian Standard Time.
3. Sign out and select **Create account** to register a regular user.
4. Find the concert under **Discover**, book five tickets and open **My bookings**.
5. Select **Cancel booking**, enter `2` and confirm. Three tickets should remain active. The event should now have 97 available seats.
6. Sign back in as the administrator to check availability or add seats.

## Screenshots

The screenshots show local example data. Select any image to open it at full size.

| Sign in | My bookings |
|---|---|
| [![Sign in with a username and password or create an account](docs/screenshots/sign-in.webp)](docs/screenshots/sign-in.webp) | [![Booking history showing confirmed and cancelled tickets with original values](docs/screenshots/my-bookings.webp)](docs/screenshots/my-bookings.webp) |
| **Manage events** | **Baat Karo** |
| [![Administrator controls for adding events, editing details and increasing seat availability](docs/screenshots/manage-events.webp)](docs/screenshots/manage-events.webp) | [![Baat Karo open on the Discover page with suggested questions](docs/screenshots/baat-karo.webp)](docs/screenshots/baat-karo.webp) |

### Baat Karo

The assistant answers questions in English, Hindi and Hinglish. For example, ask “Delhi mein ₹1,000 ke andar koi concert hai?” or “How many tickets are still active in booking 5?”

[LangChain and Gemini](backend/chatbot/services.py) choose from eight [read-only query functions](backend/chatbot/tools.py). Django supplies the signed-in user for personal queries. The assistant can check cancellation eligibility, but only the booking owner can confirm a cancellation through **My bookings**.

Gemini receives the question and relevant query results. Avoid entering credentials or payment details. The conversation remains visible while navigating the app and clears on sign-out or a page reload.

## Test results

The full run for [commit f807c61](https://github.com/sahilgaut1404/CheckKaro/commit/f807c616747580616bc5b794147ae8604dfb4ca8) passed **131 tests**.

| Suite | Passed | What it checks |
|---|---:|---|
| Django and Django REST Framework | 103 | Authentication, event permissions, search, seat counts, partial cancellation and chatbot tools |
| Vitest and React Testing Library | 28 | Forms, filters, booking controls, admin actions and chat behaviour |

[Final test report (PDF)](docs/CheckKaro-Final-Report.pdf) · [Backend test log](docs/backend-test-report.txt) · [Frontend test log](docs/frontend-test-report.txt) · [Coverage report](docs/backend-coverage-report.txt) · [Production build](docs/frontend-build.txt)

Backend statement coverage was **83.06%** across accounts, events, bookings and chatbot (358 of 431 statements). The backend suite used a separate PostgreSQL database. The frontend tests simulated API responses, and the chatbot tests mocked Gemini. The production build passed.

### Run the checks

From `backend` with the virtual environment active, run the following to include all four Django apps in the coverage measurement.

```powershell
python -m coverage run --source=accounts,events,bookings,chatbot manage.py test -v 2
python -m coverage report -m
```

From `frontend`, run the tests and production build.

```powershell
npm test -- --reporter=verbose
npm run build
```

## API reference

All paths below are relative to `http://127.0.0.1:8000/api`. Send JSON request bodies. For protected routes, use `Authorization: Bearer <access_token>`. Replace `{id}` with the numeric event or booking ID.

| Method | Path | Access and purpose |
|---|---|---|
| POST | `/auth/register` | Create an account with `username`, `email` and `password` |
| POST | `/auth/login` | Exchange a username and password for access and refresh tokens |
| POST | `/auth/refresh` | Send `refresh` to renew the access token |
| GET | `/events` | Signed-in users can list upcoming events |
| GET | `/events/search` | Signed-in users can combine event filters |
| POST | `/events` | Administrators can create an event with a unique event code |
| PUT | `/events/{id}` | Administrators can update event details |
| DELETE | `/events/{id}` | Administrators can delete an event and its associated bookings |
| POST | `/events/{id}/add-seats` | Administrators can add seats with `{"seats": 50}` |
| POST | `/events/{id}/book` | Signed-in users can reserve tickets with `{"tickets": 2}` |
| GET | `/bookings/me` | Return only the signed-in user's bookings |
| POST | `/bookings/{id}/cancel` | The owner can cancel two of five active tickets with `{"tickets": 2, "expected_remaining": 5}`. An empty body cancels all remaining tickets. |
| POST | `/chatbot/ask` | Signed-in users can send `{"message": "Show my bookings"}` |

Search accepts `name`, `venue`, `category`, `start_date`, `end_date`, `min_price` and `max_price`. Use `YYYY-MM-DD` for dates. Date and price limits are inclusive. For example, `GET /api/events/search?venue=Delhi&category=Concert&max_price=1000` finds upcoming Delhi concerts priced at ₹1,000 or less.

## My AI Usage

I used ChatGPT throughout development to plan the work, generate Django and React code, write automated tests, debug errors and prepare the documentation. I ran the project locally, checked the test output and used those results to guide the next change.

One change came from trying the booking flow myself. The original Cancel button released every ticket in a booking. I wanted to keep some tickets, so I asked ChatGPT to help add a quantity selector and update the database logic. The new tests check that cancelling two tickets restores exactly two seats and that an outdated request cannot release the same seats twice.

AI helped me work through unfamiliar React code and explore edge cases quickly. I also learned to check the actual behaviour behind a passing test. The chat widget tests use simulated replies, so I separately tried a Hinglish query against my local event data and checked the returned concert, price and venue.

The running application uses Gemini through LangChain for Baat Karo. Django handles authentication, permissions and all changes to bookings.

[AI conversation history](prompts/chat-history.md) · [Event photo sources](docs/photo-sources.txt)
