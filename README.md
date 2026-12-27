# NBA Centre

NBA Centre is a full-stack NBA web application for exploring teams, players, game schedules, live scores, recent results and conference standings. It also includes an interactive NBA Assistant that combines application data with optional AI-powered question interpretation and basketball explanations.

**Live application:** https://nba-centre.onrender.com  
**Repository:** https://github.com/neowasfound/NBA_Centre

I built this project to practise backend and application development, external API integration, relational database design, cloud deployment and AI integration in a working application.

## Features

- **Games:** Browse live games, recent results and upcoming fixtures.
- **Teams and standings:** Explore NBA teams, conference standings, team records and individual team pages.
- **Players:** Search and browse NBA players and view player profiles.
- **Favourites:** Save and manage favourite teams and players.
- **NBA Assistant:** Use the chat widget available across application pages to ask about teams, players, games, records and standings, or ask general basketball questions. It supports follow-up questions using short-lived conversation context.
- **South African time:** Game dates and times are displayed in South African Standard Time (SAST).

## NBA Assistant and AI Integration

The assistant uses a hybrid approach: application code retrieves and formats NBA information, while an optional language model helps interpret natural-language questions and explain basketball concepts.

- **NBA data:** Team, player, game and standings answers are handled by the application's data and query logic. The assistant uses stored NBA data where available and can fall back to ESPN's public feeds when needed.
- **Hosted AI:** Groq can interpret less direct questions and provide explanations of basketball concepts. The default model is `openai/gpt-oss-20b`; it can be changed with `GROQ_MODEL`.
- **Local AI (optional):** A compatible llama.cpp server can be used instead by setting `LOCAL_AI_URL` to its chat-completions endpoint.
- **Fallback behaviour:** The assistant's built-in question handling remains available when an AI provider is not configured or cannot be reached.
- **Data accuracy:** The language model is not the source of current scores or standings. The application retrieves those from its data sources rather than asking the model to invent them.

Groq is optional. Without `GROQ_API_KEY` or `LOCAL_AI_URL`, the assistant continues to handle supported NBA questions using its built-in logic.

### Example questions

- "Compare Lakers and Celtics"
- "What is the Lakers' next game?"
- "Show the West standings"
- "Find LeBron James"
- "Explain the salary cap"

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL, Neon |
| ORM | Flask-SQLAlchemy, SQLAlchemy |
| NBA data | BALLDONTLIE NBA API, ESPN public feeds |
| AI integration | Groq API, optional local llama.cpp server |
| HTTP requests and caching | Requests, CacheTools |
| Hosting | Render |
| Automation | GitHub Actions |
| Testing and version control | Python unittest, Git, GitHub |

## How It Works

NBA Centre combines external NBA data, persistent storage and application-side processing.

1. The BALLDONTLIE API supplies team, player and game information.
2. Team information and completed game data are stored in a Neon PostgreSQL database.
3. A GitHub Actions workflow runs the database synchronisation script every six hours.
4. The application reads stored data for relevant pages and calculates standings from game results.
5. Game API responses are cached to reduce repeated requests, and API requests include retry handling for rate limits.
6. The NBA Assistant interprets questions, retrieves relevant information through the application's data logic and returns a response. When configured, Groq or a local model can assist with interpreting questions and explaining concepts.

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

```powershell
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

# Optional: enable hosted AI through Groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

The Groq variables are optional. To use a compatible local llama.cpp server instead, configure `LOCAL_AI_URL` with its chat-completions endpoint:

```env
LOCAL_AI_URL=http://127.0.0.1:8087/v1/chat/completions
```

Use either Groq or a local provider. A local AI server must be reachable by the Flask process. A deployed Render service cannot reach a server running on your personal computer through `localhost`.

**Security:** Never commit your `.env` file, API keys or database credentials. Configure production credentials as environment variables in Render.

### 5. Start the application

Create missing database tables once before using a fresh database.

```bash
flask --app run:app init-db
```

```bash
python run.py
```

Open http://127.0.0.1:5000 in your browser.

## Tests

Run the test suite from the project root:

```bash
python -m unittest discover -s tests -v
```

The chat tests use sample or mocked data and do not require live NBA API or Groq credentials.

## Database Synchronisation

Run a manual synchronisation with:

```bash
python sync_database.py
```

GitHub Actions also runs scheduled synchronisations every six hours. The workflow uses these repository secrets:

- `DATABASE_URL`
- `BALLDONTLIE_API_KEY`

## Deployment

The application is deployed on Render and uses Neon for hosted PostgreSQL storage. Production configuration, including API keys and database credentials, is supplied through Render environment variables.

GitHub Actions handles scheduled NBA data synchronisation.

## Project Direction

NBA Centre is an ongoing project. Its development gives me practical experience with:

- Backend development and application architecture
- REST API integration and external data handling
- PostgreSQL database design and ORM-based data access
- Caching, retries and API rate-limit handling
- Hosted AI integration and language-model-assisted query interpretation
- Automated data synchronisation with GitHub Actions
- Cloud deployment and environment-based configuration
- Python testing and version control

---

GitHub: [@neowasfound](https://github.com/neowasfound)
