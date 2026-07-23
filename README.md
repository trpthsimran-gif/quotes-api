# Quotes API

A REST API built with FastAPI serving famous quotes across categories like Motivation, Wisdom, Life, Love, Success, Happiness, and Perseverance.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   (On Windows, if `pip` doesn't work directly, use `py -m pip install -r requirements.txt`)

2. Run the server (use a different port if another API is already running on 8000):
   ```bash
   uvicorn main:app --reload --port 8002
   ```
   (On Windows: `py -m uvicorn main:app --reload --port 8002`)

3. Open your browser:
   - API root: http://127.0.0.1:8002/
   - Interactive Swagger docs: http://127.0.0.1:8002/docs

## Endpoints

| Method | Endpoint                | Description                                         |
|--------|---------------------------|------------------------------------------------------|
| GET    | `/`                        | Welcome message + API guide                          |
| GET    | `/quotes`                  | Paginated list of quotes (filter by author/category) |
| GET    | `/quotes/{id}`             | Get a single quote by ID                              |
| GET    | `/quotes/random`           | Get one random quote                                  |
| GET    | `/quotes/search?q=...`     | Search quotes by keyword                              |
| GET    | `/authors`                 | List all authors                                      |
| GET    | `/categories`              | List all categories                                   |

## Examples

```
GET /quotes
GET /quotes?page=1&limit=5
GET /quotes?author=Einstein
GET /quotes?category=Motivation
GET /quotes/random
GET /quotes/1
GET /quotes/search?q=success
GET /authors
GET /categories
```

## Project Structure

```
quotes-api/
├── main.py
├── data/
│   └── quotes.json    # Seed dataset (50 quotes)
├── requirements.txt
└── README.md
```

## Data

Seeded with 50 famous quotes from well-known historical and public figures (Einstein, Gandhi, Buddha, Confucius, Mark Twain, etc.), across 7 categories: Motivation, Life, Wisdom, Perseverance, Happiness, Love, and Success.

## Next steps / ideas to extend

- Add more quotes (currently 50)
- Add a `POST /quotes` endpoint to submit new quotes
- Move to a real database (SQLite) for easier growth
- Deploy online (e.g., Render) for a public URL
