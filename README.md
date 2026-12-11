# 🎮 Game Backlog Tracker

Search for games, build your backlog, and keep track of what you want to play, are playing, have finished, or dropped.

**[Live Demo](https://game-backlog-tracker-five.vercel.app)**

> ⏳ **Heads up:** the backend is hosted on Render and may take a short while to wake up on the first request after a period of inactivity.

## Screenshots

### Dashboard
![Game Backlog Tracker Dashboard](docs/dashboard.png)

### Mobile View
![Game Backlog Tracker Mobile View](docs/mobile.png)


## Overview

Game Backlog Tracker is a full-stack web application for organizing a video game backlog. It started as a personal project to manage my own list and share with friends, and it's built for anyone who wants a simple way to keep track of the games they plan to play.

Game data and search are powered by the [RAWG Video Games Database API](https://rawg.io/apidocs).

> **Note:** The app currently has no user accounts or authentication. There is a single backlog per deployment, so if you want your own private list, run it locally or deploy your own copy (see [Local Installation](#local-installation-and-setup)).

## Features

- **Game search:** Find games through the RAWG API and add them to your backlog.
- **Status tracking:** Mark games as *Want to Play*, *Playing*, *Completed*, or *Dropped*.
- **Notes:** Add, edit, and remove notes on individual games.
- **Search, filter, and sort:** Quickly find games within your backlog.
- **Dashboard:** View statistics about your collection, including ratings and release information.
- **Persistent data:** Your backlog and updates are saved in a database.
- **Responsive design:** Works on desktop, tablet, and mobile screens.

## Technology Stack

| Technology | Purpose |
|---|---|
| React | Frontend user interface |
| Vite | Frontend development and build tool |
| Python | Backend language |
| FastAPI | REST API and backend framework |
| PostgreSQL | Production database |
| SQLite | Local development database |
| RAWG API | External game data and search |
| Pytest | Backend automated testing |
| Vercel | Frontend hosting |
| Render | Backend and PostgreSQL hosting |

## Architecture

The React frontend talks to the FastAPI backend over HTTP. The backend handles application logic, queries the RAWG API for game search, and reads and writes to the database.

```text
                 React Frontend
                 (Vercel Hosting)
                       |
                  HTTP Requests
                       |
                       v
                 FastAPI Backend
                 (Render Hosting)
                    /       \
                   /         \
                  v           v
            PostgreSQL     RAWG API
            Database       Game Search
```

**Database:** SQLite is used locally, so there's nothing extra to install. In production, PostgreSQL is used, and Render provides its connection URL to the backend through the `DATABASE_URL` environment variable.

**CORS:** The backend uses FastAPI's `CORSMiddleware` to accept requests only from approved frontend origins. If you run the frontend on a different URL or port, make sure that origin is allowed in the backend's CORS configuration.

## Local Installation and Setup

### Prerequisites

- Python 3.x
- Node.js and npm
- Git
- A free [RAWG API key](https://rawg.io/apidocs)

### JWT Secret Key

The application uses a JWT secret key to sign and verify authentication tokens.

For local development:

1. Generate a secure random secret using Python:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

2. Add the generated value to your `.env` file:

   ```env
   JWT_SECRET_KEY=your_generated_secret_here
   ```

3. Never commit your actual `.env` file or expose your JWT secret publicly.

For production, configure `JWT_SECRET_KEY` as an environment variable in your hosting provider (Render).

### 1. Clone the repository

```bash
git clone https://github.com/mustafnuredini/game-backlog-tracker.git
cd game-backlog-tracker
```

### 2. Set up the backend

Create and activate a virtual environment, then install dependencies.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
RAWG_API_KEY=your_rawg_api_key
```

No database configuration is needed locally. The backend uses SQLite by default.

### 3. Start the backend

From the project root:

```bash
uvicorn api:app --reload
```

- API: `http://127.0.0.1:8000`
- Interactive API docs (Swagger UI): `http://127.0.0.1:8000/docs`

### 4. Set up and start the frontend

In a second terminal:

```bash
cd frontend
npm install
```

Create a `.env` file in the `frontend` directory:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Then start the dev server:

```bash
npm run dev
```

Open the URL Vite prints, typically `http://localhost:5173`.

### 5. Run the backend tests

From the project root, with the virtual environment activated:

```bash
pytest
```

## Environment Variables

| Variable | Used by | Environment | Description |
|---|---|---|---|
| `RAWG_API_KEY` | Backend | Local and production | API key for RAWG game search and data |
| `DATABASE_URL` | Backend | Production | PostgreSQL connection URL, provided by Render. Not needed locally (SQLite is used) |
| `VITE_API_URL` | Frontend | Local and production | Base URL of the backend API |

## Deployment

| Part | Platform | Notes |
|---|---|---|
| Frontend | Vercel | Set `VITE_API_URL` to the deployed backend URL |
| Backend | Render | Set `RAWG_API_KEY`; Render supplies `DATABASE_URL` |
| Database | PostgreSQL on Render | Connection URL exposed to the backend as `DATABASE_URL` |

The deployed backend must allow the Vercel frontend's origin in its CORS configuration.

## Troubleshooting

- **Requests fail with a CORS error:** the frontend's origin isn't in the backend's allowed origins. Check the `CORSMiddleware` configuration.
- **Frontend can't reach the API:** verify `VITE_API_URL` in `frontend/.env`, and restart `npm run dev` after changing it.
- **Search returns nothing or errors:** confirm `RAWG_API_KEY` is set in the root `.env` and the backend was restarted.
- **First request on the live site is slow:** the Render backend may be waking up. Wait a moment and retry.

## Future Improvements

- [ ] Additional dashboard statistics
- [ ] User accounts so each person has a private backlog
- [ ] Further UI refinements
- [ ] Expanded automated testing (including frontend tests)

## Credits

Game data provided by [RAWG](https://rawg.io/).

## License

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.
