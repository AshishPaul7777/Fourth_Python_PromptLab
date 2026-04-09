# Prompt Lab Streamlit App

This project gives you a clean starter for:

- A Prompt Lab with technique selection
- Token and latency tracking
- A stateful FAQ bot backed by a local text file
- SQLite logging for prompt runs and FAQ interactions
- Timeout-aware Gemini API error handling

## Project Structure

```text
My_fourth_python/
├── app.py
├── data/
│   ├── app.db
│   └── faq.txt
├── src/
│   ├── config.py
│   ├── database.py
│   ├── services/
│   │   ├── faq_bot.py
│   │   ├── gemini_client.py
│   │   └── prompt_lab.py
│   └── utils/
│       └── faq_loader.py
├── .env.example
├── README.md
└── requirements.txt
```

## Step-by-Step Setup

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Add environment variables

Copy `.env.example` to `.env` and update the Gemini key.

```powershell
Copy-Item .env.example .env
```

### 4. Run the app

```powershell
streamlit run app.py
```

## How the App Works

### Prompt Lab

- Select a prompting technique
- Enter a task
- Generate output
- View response, latency, and token usage
- Store every run in SQLite

### FAQ Bot

- Loads FAQ content from `data/faq.txt`
- Keeps the conversation in `st.session_state`
- Retrieves the closest FAQ block using simple keyword matching
- Uses Gemini to answer only from the selected FAQ content
- Falls back to `I don't know based on the current FAQ file.` when support is missing

## Industry Standard Practices Used

- Separation of concerns between UI, services, config, and persistence
- Environment-based secret management
- SQLite initialization in one place
- User-friendly API timeout handling
- Input validation before model calls
- Logging of response metrics for later review

## Suggested Next Improvements

1. Add unit tests for FAQ matching and prompt template generation.
2. Add database views in the UI for historical analytics.
3. Replace keyword matching with embeddings-based retrieval for better FAQ accuracy.
4. Add structured application logging with Python `logging`.
