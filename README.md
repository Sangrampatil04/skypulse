# Weather & AQI Dashboard

## Setup Instructions

1. Ensure Python 3.9+ is installed.
2. Clone or download this repository.
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your WAQI API Token (from aqicn.org).
5. Apply database migrations:
   ```bash
   python manage.py migrate
   ```
6. Run the server:
   ```bash
   python manage.py runserver
   ```
7. Open your browser and go to `http://localhost:8000/`.
