# NBA Centre

NBA Centre is a web application for exploring NBA teams, players, game schedules, live scores and recent results.

I built this project to explore how external APIs, databases and cloud services can work together in a practical web application. It also gives me an opportunity to develop my Python, backend development and cloud engineering skills.

**Live application:** https://nba-centre.onrender.com

## Features

- **Games:** Browse live games, recent results and upcoming fixtures.
- **Teams:** Explore NBA teams and conference standings.
- **Players:** Browse NBA players and individual player information.
- **Favourites:** Save favourite teams and players.
- **Standings:** Calculate team records and conference positions using stored game data.
- **Local time:** Display game dates and times in South African time (SAST).

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL (Neon) |
| ORM | Flask-SQLAlchemy |
| External API | BALLDONTLIE NBA API |
| Images | ESPN assets |
| Hosting | Render |
| Automation | GitHub Actions |
| Version control | Git and GitHub |

## How It Works

NBA Centre combines external NBA data with persistent database storage.

- The BALLDONTLIE API provides team, player and game information.
- Team information and completed game results are stored in Neon PostgreSQL.
- GitHub Actions runs a Python synchronisation script every six hours.
- The Teams page reads stored data and calculates standings locally.
- The Games page retrieves recent completed results from the database and fetches today's and upcoming games from the API.
- Game API responses are cached for 60 seconds to reduce repeated requests.
- API requests include retry handling for rate-limit responses.

## Running Locally

### Prerequisites

- Python 3.10 or later
- A BALLDONTLIE API key
- A PostgreSQL database

### 1. Clone the repository

```bash
git clone https://github.com/neowasfound/NBA_Centre.git
cd NBA_Centre
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
BALLDONTLIE_API_KEY=your_api_key
DATABASE_URL=your_postgresql_connection_string
```

Replace the example values with your own credentials.

**Important:** Never commit your `.env` file, API keys or database credentials to GitHub.

### 5. Start the application

```bash
python run.py
```

Open the application:

http://127.0.0.1:5000

## Database Synchronisation

Data can be synchronised manually:

```bash
python sync_database.py
```

The project also uses GitHub Actions to run scheduled synchronisations every six hours.

The workflow requires the following repository secrets:

- `DATABASE_URL`
- `BALLDONTLIE_API_KEY`

## Deployment

The application is hosted on Render, with Neon providing PostgreSQL database hosting.

GitHub is used for source control, while GitHub Actions handles scheduled NBA data synchronisation.

## Project Direction

NBA Centre is an ongoing project. The current focus is on building a functional application while developing practical experience with:

- REST API integration
- Relational database design and querying
- Backend development with Flask
- API rate-limit handling and caching
- Automated background jobs
- Cloud application hosting
- Testing and monitoring
- Software development practices


GitHub: [@neowasfound](https://github.com/neowasfound)