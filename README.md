# SmartTailor

SmartTailor is a Flask web app that helps customers discover local tailoring
shops and connect with tailors. Customers can browse shop profiles, book
appointments, and share reviews. Tailors can manage their shop and appointment
requests and showcase examples of their work.

## Live demo

[Open SmartTailor](https://smarttailor-seven.vercel.app)

This Vercel demo uses temporary local storage for its SQLite database and
uploaded images. Data may be lost when the serverless function restarts.

## Features

- Separate customer and tailor accounts with login and registration
- Tailor shop profiles with location, description, and photos
- Customer browsing of tailor shops, including shop details and Google Maps
- Appointment booking, tailor-side appointment management, and customer booking history
- Customer ratings and reviews
- Tailor work portfolio uploads

## Tech stack

- Python and Flask
- SQLite
- HTML, CSS, and Jinja templates

## Run locally

1. Install Python 3.
2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   On macOS or Linux, activate it with:

   ```bash
   source .venv/bin/activate
   ```

3. Install the app dependencies:

   ```bash
   python -m pip install Flask Werkzeug
   ```

4. Start the app:

   ```bash
   python app.py
   ```

5. Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

The SQLite database is created locally when the app initializes. Shop and
portfolio images are stored under `static/uploads/`. These local files are not
included in the repository.

## Project structure

```text
SmartTailor/
├── app.py                  # Flask routes and application logic
├── models/
│   └── db.py               # SQLite connection and schema setup
├── static/
│   ├── css/style.css       # Application styles
│   └── uploads/            # Locally uploaded shop and portfolio images
└── templates/              # Jinja pages for customers, tailors, and shops
```

## Deployment notes

The app currently stores its database and uploaded images on the local
filesystem. A production deployment should use persistent storage for both.
Configure a strong, private Flask `SECRET_KEY` before deploying; do not use a
development key in production.
