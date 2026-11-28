# Contributing to Dailywork

## Local development

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and configure secrets locally.
4. Start the app with `uvicorn app.main:app --reload` from the project directory.
5. Run tests with `pytest -q`.

## Pull requests
- Keep changes focused and document behavior changes.
- Add or update tests for changed behavior.
- Never commit credentials, `.env`, databases, or private student data.
- CI runs the test suite on Python 3.11 and 3.12.

## Security reports
Do not publish secrets or exploitable vulnerabilities in public issues. Contact the repository owner privately.
