from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    Response,
    send_file
)

import sqlite3
import csv
import io
import os
import secrets

from pathlib import Path
from datetime import date, datetime


# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

# ---------------------------------------------------------
# SECURITY
# ---------------------------------------------------------
# The secret key is now taken from an environment variable.
#
# Windows PowerShell:
# $env:FLASK_SECRET_KEY="your-secret-key"
#
# If no environment variable is found, a temporary key is
# generated so the application can still run locally.
# ---------------------------------------------------------

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    secrets.token_hex(32)
)


# =========================================================
# DATABASE
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "finance.db"


def get_db():

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# DATABASE INITIALIZATION
# =========================================================

def init_db():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            transaction_type TEXT NOT NULL
                CHECK(transaction_type IN ('Income', 'Expense')),

            category TEXT NOT NULL,

            amount REAL NOT NULL
                CHECK(amount > 0),

            description TEXT,

            transaction_date TEXT NOT NULL

        )
    """)

    conn.commit()

    conn.close()


# =========================================================
# INPUT VALIDATION
# =========================================================

def validate_transaction_data(
    transaction_type,
    category,
    amount,
    description,
    transaction_date
):

    # Transaction type
    if transaction_type not in ("Income", "Expense"):

        return False, "Invalid transaction type."


    # Category
    category = category.strip()

    if not category:

        return False, "Category cannot be empty."

    if len(category) > 100:

        return False, "Category is too long."


    # Description
    description = description.strip()

    if len(description) > 500:

        return False, "Description is too long."


    # Amount
    try:

        amount_value = float(amount)

    except (TypeError, ValueError):

        return False, "Amount must be a valid number."


    if amount_value <= 0:

        return False, "Amount must be greater than zero."


    # Prevent unreasonable values
    if amount_value > 999999999.99:

        return False, "Amount is too large."


    # Date
    if not transaction_date:

        return False, "Transaction date is required."

    try:

        datetime.strptime(
            transaction_date,
            "%Y-%m-%d"
        )

    except ValueError:

        return False, "Invalid transaction date."


    return True, ""


# =========================================================
# HOME / DASHBOARD
# =========================================================

@app.route("/")
def index():

    selected_month = request.args.get(
        "month",
        ""
    )


    # Current month by default
    if not selected_month:

        selected_month = date.today().strftime(
            "%Y-%m"
        )


    conn = get_db()


    # =====================================================
    # TRANSACTIONS
    # =====================================================

    if selected_month == "all":

        transactions = conn.execute("""
            SELECT *
            FROM transactions
            ORDER BY transaction_date DESC, id DESC
        """).fetchall()


        totals = conn.execute("""
            SELECT

                COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'Income'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS income,

                COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'Expense'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS expense

            FROM transactions
        """).fetchone()


        expense_categories = conn.execute("""
            SELECT
                category,
                SUM(amount) AS total

            FROM transactions

            WHERE transaction_type = 'Expense'

            GROUP BY category

            ORDER BY total DESC
        """).fetchall()


    else:

        transactions = conn.execute("""
            SELECT *
            FROM transactions

            WHERE substr(
                transaction_date,
                1,
                7
            ) = ?

            ORDER BY
                transaction_date DESC,
                id DESC
        """, (
            selected_month,
        )).fetchall()


        totals = conn.execute("""
            SELECT

                COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'Income'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS income,

                COALESCE(
                    SUM(
                        CASE
                            WHEN transaction_type = 'Expense'
                            THEN amount
                            ELSE 0
                        END
                    ),
                    0
                ) AS expense

            FROM transactions

            WHERE substr(
                transaction_date,
                1,
                7
            ) = ?
        """, (
            selected_month,
        )).fetchone()


        expense_categories = conn.execute("""
            SELECT
                category,
                SUM(amount) AS total

            FROM transactions

            WHERE transaction_type = 'Expense'

            AND substr(
                transaction_date,
                1,
                7
            ) = ?

            GROUP BY category

            ORDER BY total DESC
        """, (
            selected_month,
        )).fetchall()


    # =====================================================
    # AVAILABLE MONTHS
    # =====================================================

    months = conn.execute("""
        SELECT DISTINCT
            substr(
                transaction_date,
                1,
                7
            ) AS month

        FROM transactions

        ORDER BY month DESC
    """).fetchall()


    conn.close()


    # =====================================================
    # FINANCIAL CALCULATIONS
    # =====================================================

    income = totals["income"]

    expense = totals["expense"]

    balance = income - expense


    # Expense percentage
    if income > 0:

        expense_percentage = (
            expense / income
        ) * 100

    else:

        expense_percentage = 0


    expense_percentage = min(
        expense_percentage,
        100
    )


    # Remaining amount
    remaining = max(
        income - expense,
        0
    )


    # =====================================================
    # BUDGET STATUS
    # =====================================================

    if income <= 0:

        remaining_percentage = 0

        budget_status = "no-income"

    else:

        remaining_percentage = (
            remaining / income
        ) * 100

        remaining_percentage = max(
            0,
            min(
                remaining_percentage,
                100
            )
        )


        if remaining_percentage > 65:

            budget_status = "good"

        elif remaining_percentage > 25:

            budget_status = "warning"

        else:

            budget_status = "danger"


    # =====================================================
    # CATEGORY DATA
    # =====================================================

    total_expense = expense

    category_data = []


    for row in expense_categories:

        if total_expense > 0:

            percentage = (
                row["total"]
                / total_expense
            ) * 100

        else:

            percentage = 0


        category_data.append({

            "category":
                row["category"],

            "amount":
                row["total"],

            "percentage":
                percentage

        })


    # =====================================================
    # FINANCIAL INSIGHTS
    # =====================================================

    # Savings rate
    if income > 0:

        savings_rate = (
            balance / income
        ) * 100

        savings_rate = max(
            0,
            min(
                savings_rate,
                100
            )
        )

    else:

        savings_rate = 0


    # Highest expense category
    if category_data:

        highest_expense_category = (
            category_data[0]["category"]
        )

        highest_expense_amount = (
            category_data[0]["amount"]
        )

    else:

        highest_expense_category = "None"

        highest_expense_amount = 0


    # Largest transaction
    if transactions:

        largest_transaction = max(
            transactions,
            key=lambda x: x["amount"]
        )

    else:

        largest_transaction = None


    # Number of transactions
    transaction_count = len(
        transactions
    )


    # Simple financial message
    if income <= 0:

        financial_message = (
            "Add some income to start "
            "tracking your financial progress."
        )

    elif savings_rate >= 30:

        financial_message = (
            "Great job! You're maintaining "
            "a healthy savings rate."
        )

    elif savings_rate >= 15:

        financial_message = (
            "You're on the right track. "
            "Try to save a little more each month."
        )

    elif savings_rate > 0:

        financial_message = (
            "Your savings are positive, "
            "but keeping an eye on expenses "
            "could help you save more."
        )

    else:

        financial_message = (
            "Your expenses are using all "
            "of your income. Consider "
            "reviewing your spending."
        )


    # =====================================================
    # RENDER DASHBOARD
    # =====================================================

    return render_template(

        "index.html",

        transactions=transactions,

        income=income,

        expense=expense,

        balance=balance,

        expense_percentage=expense_percentage,

        remaining=remaining,

        remaining_percentage=remaining_percentage,

        budget_status=budget_status,

        category_data=category_data,

        months=months,

        selected_month=selected_month,

        # Financial Insights
        savings_rate=savings_rate,

        highest_expense_category=
            highest_expense_category,

        highest_expense_amount=
            highest_expense_amount,

        largest_transaction=
            largest_transaction,

        transaction_count=
            transaction_count,

        financial_message=
            financial_message
    )


# =========================================================
# ADD TRANSACTION
# =========================================================

@app.route(
    "/add",
    methods=["POST"]
)
def add_transaction():

    transaction_type = request.form.get(
        "transaction_type"
    )

    category = request.form.get(
        "category",
        ""
    ).strip()

    amount = request.form.get(
        "amount"
    )

    description = request.form.get(
        "description",
        ""
    ).strip()

    transaction_date = request.form.get(
        "transaction_date"
    )


    # Validate
    valid, error_message = validate_transaction_data(

        transaction_type,

        category,

        amount,

        description,

        transaction_date
    )


    if not valid:

        flash(error_message)

        return redirect(
            url_for("index")
        )


    amount = float(amount)


    conn = get_db()


    conn.execute("""
        INSERT INTO transactions
        (
            transaction_type,
            category,
            amount,
            description,
            transaction_date
        )

        VALUES (?, ?, ?, ?, ?)
    """, (

        transaction_type,

        category,

        amount,

        description,

        transaction_date
    ))


    conn.commit()

    conn.close()


    flash(
        "Transaction added successfully."
    )


    return redirect(
        url_for("index")
    )


# =========================================================
# DELETE TRANSACTION
# =========================================================

@app.route(
    "/delete/<int:transaction_id>",
    methods=["POST"]
)
def delete_transaction(
    transaction_id
):

    conn = get_db()


    conn.execute(
        """
        DELETE FROM transactions
        WHERE id = ?
        """,
        (
            transaction_id,
        )
    )


    conn.commit()

    conn.close()


    flash(
        "Transaction deleted."
    )


    return redirect(
        url_for("index")
    )


# =========================================================
# EDIT TRANSACTION
# =========================================================

@app.route(
    "/edit/<int:transaction_id>",
    methods=["GET", "POST"]
)
def edit_transaction(
    transaction_id
):

    conn = get_db()


    transaction = conn.execute("""
        SELECT *
        FROM transactions
        WHERE id = ?
    """, (
        transaction_id,
    )).fetchone()


    if transaction is None:

        conn.close()

        flash(
            "Transaction not found."
        )

        return redirect(
            url_for("index")
        )


    if request.method == "POST":

        transaction_type = request.form.get(
            "transaction_type"
        )

        category = request.form.get(
            "category",
            ""
        ).strip()

        amount = request.form.get(
            "amount"
        )

        description = request.form.get(
            "description",
            ""
        ).strip()

        transaction_date = request.form.get(
            "transaction_date"
        )


        # Validate
        valid, error_message = (
            validate_transaction_data(

                transaction_type,

                category,

                amount,

                description,

                transaction_date
            )
        )


        if not valid:

            conn.close()

            flash(error_message)

            return redirect(
                url_for(
                    "edit_transaction",
                    transaction_id=
                        transaction_id
                )
            )


        amount = float(amount)


        conn.execute("""
            UPDATE transactions

            SET

                transaction_type = ?,

                category = ?,

                amount = ?,

                description = ?,

                transaction_date = ?

            WHERE id = ?
        """, (

            transaction_type,

            category,

            amount,

            description,

            transaction_date,

            transaction_id
        ))


        conn.commit()

        conn.close()


        flash(
            "Transaction updated successfully."
        )


        return redirect(
            url_for("index")
        )


    conn.close()


    return render_template(
        "edit.html",
        transaction=transaction
    )


# =========================================================
# EXPORT CSV
# =========================================================

@app.route("/export-csv")
def export_csv():

    selected_month = request.args.get(
        "month",
        "all"
    )


    conn = get_db()


    if selected_month == "all":

        transactions = conn.execute("""
            SELECT
                transaction_type,
                category,
                amount,
                transaction_date,
                description

            FROM transactions

            ORDER BY
                transaction_date DESC,
                id DESC
        """).fetchall()

        filename = "transactions_all.csv"


    else:

        transactions = conn.execute("""
            SELECT
                transaction_type,
                category,
                amount,
                transaction_date,
                description

            FROM transactions

            WHERE substr(
                transaction_date,
                1,
                7
            ) = ?

            ORDER BY
                transaction_date DESC,
                id DESC
        """, (
            selected_month,
        )).fetchall()

        filename = (
            f"transactions_{selected_month}.csv"
        )


    conn.close()


    # Create CSV in memory
    output = io.StringIO()

    writer = csv.writer(
        output
    )


    writer.writerow([

        "Type",

        "Category",

        "Amount",

        "Date",

        "Description"

    ])


    for transaction in transactions:

        writer.writerow([

            transaction["transaction_type"],

            transaction["category"],

            f"{transaction['amount']:.2f}",

            transaction["transaction_date"],

            transaction["description"] or ""

        ])


    response = Response(

        output.getvalue(),

        mimetype="text/csv"

    )


    response.headers[
        "Content-Disposition"
    ] = (
        f"attachment; filename={filename}"
    )


    return response


# =========================================================
# DATABASE BACKUP
# =========================================================

@app.route("/backup-database")
def backup_database():

    # Make sure database exists
    if not DB_PATH.exists():

        flash(
            "Database file not found."
        )

        return redirect(
            url_for("index")
        )


    # Create an in-memory backup using
    # SQLite's backup mechanism.
    source = sqlite3.connect(
        DB_PATH
    )

    backup_connection = sqlite3.connect(
        ":memory:"
    )


    try:

        source.backup(
            backup_connection
        )

        backup_connection.commit()


        # Save backup temporarily
        backup_dir = BASE_DIR / "backups"

        backup_dir.mkdir(
            exist_ok=True
        )


        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )


        backup_path = (
            backup_dir
            / f"finance_backup_{timestamp}.db"
        )


        destination = sqlite3.connect(
            backup_path
        )


        backup_connection.backup(
            destination
        )


        destination.close()


    finally:

        backup_connection.close()

        source.close()


    return send_file(

        backup_path,

        as_attachment=True,

        download_name=backup_path.name,

        mimetype="application/x-sqlite3"
    )


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True
    )