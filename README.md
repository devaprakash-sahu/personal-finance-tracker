# Personal Finance Tracker

A beginner-friendly web application for recording income and expenses and viewing the current financial balance.

## Features

- Add income and expense transactions
- Store transactions in SQLite
- Categorize transactions
- Record date and description
- Calculate total income, total expense, and balance
- Delete transactions
- Simple responsive HTML/CSS interface

## Technology Stack

- Python
- Flask
- SQLite
- HTML5
- CSS3
- Jinja2

## How to Run

1. Create and activate a virtual environment.

Windows:
```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Start the application:
```bash
python app.py
```

4. Open:
`http://127.0.0.1:5000`

## Project Structure

```text
personal_finance_tracker/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── templates/
│   ├── index.html
│   └── edit.html
└── static/
    └── style.css
```

## Learning Outcomes

This project demonstrates Flask routing, form handling, SQLite CRUD operations, SQL queries, Jinja2 templates, basic validation, and responsive frontend development.
