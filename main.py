
import csv
import io
import os

from dotenv import load_dotenv
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from apscheduler.schedulers.background import BackgroundScheduler

from database import get_connection

from flask_wtf.csrf import CSRFProtect

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session, send_file
)

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing from .env")
# Session security settings
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

csrf = CSRFProtect(app)

@app.errorhandler(400)
def handle_bad_request(error):
    return """
    <h2>400 - Bad Request</h2>
    <p>Your request could not be processed.</p>
    <a href="/">Return to Home</a>
    """, 400




from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)





# ---------------- HOME ----------------

@app.route("/")
def home():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ---------------- REGISTRATION ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip()
        password = request.form["password"]

        if not name or not email or not password:
            flash("All fields are required!")
            return redirect(url_for("register"))

        
        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))
        password_hash = generate_password_hash(password)
        


        connection = get_connection()

        if not connection:
            flash("Database connection failed!")
            return redirect(url_for("register"))

        cursor = connection.cursor()

        try:

            query = """
            INSERT INTO users (name, email, password_hash)
            VALUES (%s, %s, %s)
            """

            cursor.execute(query, (name, email, password_hash))
            connection.commit()

            flash("Registration successful! Please login.")
            return redirect(url_for("login"))

        except Exception as error:

            connection.rollback()
            print("Registration error:", error)

            flash("Registration failed. Email may already exist.")

        finally:

            cursor.close()
            connection.close()

    return render_template("register.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip()
        password = request.form["password"]

        connection = get_connection()

        if not connection:
            flash("Database connection failed!")
            return redirect(url_for("login"))

        cursor = connection.cursor(dictionary=True)

        try:

            query = """
            SELECT user_id, name, email, password_hash
            FROM users
            WHERE email = %s
            """

            cursor.execute(query, (email,))
            user = cursor.fetchone()

            if user and check_password_hash(
                user["password_hash"], password
            ):

                session.clear()
                session.permanent = True
                session["user_id"] = user["user_id"]
                session["user_name"] = user["name"]
    

                return redirect(url_for("dashboard"))

            flash("Invalid email or password!")

        finally:

            cursor.close()
            connection.close()

    return render_template("login.html")


# ---------------- DASHBOARD ----------------



@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        user_id = session["user_id"]

        # Monthly expense total
        query = """
        SELECT COALESCE(SUM(amount), 0) AS total_expenses
        FROM expenses
        WHERE user_id = %s
        AND MONTH(expense_date) = MONTH(CURDATE())
        AND YEAR(expense_date) = YEAR(CURDATE())
        """

        cursor.execute(query, (user_id,))
        result = cursor.fetchone()
        total_expenses = result["total_expenses"]

        # Recent transactions
        query = """
        SELECT
            e.expense_id,
            e.amount,
            e.expense_date,
            e.description,
            e.payment_method,
            c.category_name
        FROM expenses e
        JOIN categories c
        ON e.category_id = c.category_id
        WHERE e.user_id = %s
        ORDER BY e.expense_date DESC, e.expense_id DESC
        LIMIT 10
        """

        cursor.execute(query, (user_id,))
        expenses = cursor.fetchall()

        # Category-wise expenses for charts
        query = """
        SELECT c.category_name, SUM(e.amount) AS total
        FROM expenses e
        JOIN categories c
        ON e.category_id = c.category_id
        WHERE e.user_id = %s
        AND MONTH(e.expense_date) = MONTH(CURDATE())
        AND YEAR(e.expense_date) = YEAR(CURDATE())
        GROUP BY c.category_name
        """

        cursor.execute(query, (user_id,))
        category_expenses = cursor.fetchall()

        # Budget tracking
        query = """
        SELECT
            c.category_name,
            b.monthly_limit,
            COALESCE(SUM(e.amount), 0) AS spent,
            b.monthly_limit - COALESCE(SUM(e.amount), 0) AS remaining,
            LEAST(
                100,
                ROUND(
                    COALESCE(SUM(e.amount), 0) /
                    NULLIF(b.monthly_limit, 0) * 100,
                    1
                )
            ) AS progress
        FROM budgets b

        JOIN categories c
        ON b.category_id = c.category_id

        LEFT JOIN expenses e
        ON e.user_id = b.user_id
        AND e.category_id = b.category_id
        AND MONTH(e.expense_date) = b.budget_month
        AND YEAR(e.expense_date) = b.budget_year

        WHERE b.user_id = %s
        AND b.budget_month = MONTH(CURDATE())
        AND b.budget_year = YEAR(CURDATE())

        GROUP BY
            b.budget_id,
            c.category_name,
            b.monthly_limit
        """

        cursor.execute(query, (user_id,))
        budgets = cursor.fetchall()

        return render_template(
            "dashboard.html",
            total_expenses=total_expenses,
            expenses=expenses,
            user_name=session["user_name"],
            category_expenses=category_expenses,
            budgets=budgets
        )

    finally:

        cursor.close()
        connection.close()




# ---------------- ADD EXPENSE ----------------


@app.route("/add-expense", methods=["GET", "POST"])
def add_expense():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        # Fetch categories
        cursor.execute("SELECT * FROM categories")
        categories = cursor.fetchall()

        if request.method == "POST":

            amount = request.form.get("amount", "").strip()
            category_id = request.form.get("category_id", "").strip()
            description = request.form.get("description", "").strip()
            payment_method = request.form.get("payment_method", "").strip()
            expense_date = request.form.get("expense_date", "").strip()

            # Validate amount
            try:
                amount = float(amount)

                if amount <= 0:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Amount must be greater than zero.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            # Validate category
            try:
                category_id = int(category_id)
            except (ValueError, TypeError):
                flash("Invalid category selected.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            cursor.execute("""
                SELECT category_id FROM categories
                WHERE category_id = %s
            """, (category_id,))

            if not cursor.fetchone():
                flash("Selected category does not exist.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            # Validate description
            if len(description) > 255:
                flash("Description cannot exceed 255 characters.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            # Validate payment method
            allowed_methods = [
                "Cash", "UPI", "Card", "Net Banking"
            ]

            if payment_method not in allowed_methods:
                flash("Invalid payment method.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            # Validate expense date
            try:
                expense_date = datetime.strptime(
                    expense_date, "%Y-%m-%d"
                ).date()

            except ValueError:
                flash("Please enter a valid expense date.")
                return render_template(
                    "add_expense.html",
                    categories=categories
                )

            # Insert expense
            query = """
            INSERT INTO expenses
            (user_id, category_id, amount, description,
             payment_method, expense_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            """

            cursor.execute(query, (
                session["user_id"],
                category_id,
                amount,
                description,
                payment_method,
                expense_date
            ))

            connection.commit()

            flash("Expense added successfully!")
            return redirect(url_for("dashboard"))

        return render_template(
            "add_expense.html",
            categories=categories
        )

    except Exception as error:

        connection.rollback()
        print("Expense error:", error)

        flash("Unable to add expense.")

        return redirect(url_for("dashboard"))

    finally:

        cursor.close()
        connection.close()


# ---------------- EDIT EXPENSE ----------------

@app.route("/edit-expense/<int:expense_id>", methods=["GET", "POST"])
def edit_expense(expense_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        # Fetch only the logged-in user's expense
        cursor.execute("""
            SELECT * FROM expenses
            WHERE expense_id = %s AND user_id = %s
        """, (expense_id, session["user_id"]))

        expense = cursor.fetchone()

        if not expense:
            flash("Expense not found!")
            return redirect(url_for("dashboard"))

        # Fetch categories
        cursor.execute("SELECT * FROM categories")
        categories = cursor.fetchall()

        if request.method == "POST":

            amount = request.form.get("amount", "").strip()
            category_id = request.form.get("category_id", "").strip()
            description = request.form.get("description", "").strip()
            payment_method = request.form.get("payment_method", "").strip()
            expense_date = request.form.get("expense_date", "").strip()

            # Validate amount
            try:
                amount = float(amount)

                if amount <= 0:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Amount must be greater than zero.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            # Validate category
            try:
                category_id = int(category_id)
            except (ValueError, TypeError):
                flash("Invalid category selected.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            cursor.execute("""
                SELECT category_id FROM categories
                WHERE category_id = %s
            """, (category_id,))

            if not cursor.fetchone():
                flash("Selected category does not exist.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            # Validate description
            if len(description) > 255:
                flash("Description cannot exceed 255 characters.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            # Validate payment method
            allowed_methods = [
                "Cash", "UPI", "Card", "Net Banking"
            ]

            if payment_method not in allowed_methods:
                flash("Invalid payment method.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            # Validate date
            try:
                expense_date = datetime.strptime(
                    expense_date, "%Y-%m-%d"
                ).date()

            except ValueError:
                flash("Please enter a valid expense date.")
                return render_template(
                    "edit_expense.html",
                    expense=expense,
                    categories=categories
                )

            # Update expense belonging to logged-in user
            cursor.execute("""
                UPDATE expenses
                SET category_id = %s,
                    amount = %s,
                    description = %s,
                    payment_method = %s,
                    expense_date = %s
                WHERE expense_id = %s AND user_id = %s
            """, (
                category_id,
                amount,
                description,
                payment_method,
                expense_date,
                expense_id,
                session["user_id"]
            ))

            connection.commit()

            flash("Expense updated successfully!")
            return redirect(url_for("dashboard"))

        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=categories
        )

    except Exception as error:

        connection.rollback()
        print("Edit expense error:", error)

        flash("Unable to edit expense.")
        return redirect(url_for("dashboard"))

    finally:

        cursor.close()
        connection.close()





# ---------------- DELETE EXPENSE ----------------

@app.route("/delete-expense/<int:expense_id>", methods=["POST"])
def delete_expense(expense_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor()

    try:

        query = """
        DELETE FROM expenses
        WHERE expense_id = %s AND user_id = %s
        """

        cursor.execute(query, (
            expense_id,
            session["user_id"]
        ))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Expense deleted successfully!")
        else:
            flash("Expense not found!")

        return redirect(url_for("dashboard"))

    except Exception as error:

        connection.rollback()
        print("Delete expense error:", error)

        flash("Unable to delete expense.")
        return redirect(url_for("dashboard"))

    finally:

        cursor.close()
        connection.close()


# ---------------- SET BUDGET ----------------


@app.route("/set-budget", methods=["GET", "POST"])
def set_budget():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("SELECT * FROM categories")
        categories = cursor.fetchall()

        from datetime import date
        current_date = date.today()

        if request.method == "POST":

            category_id = request.form.get("category_id", "").strip()
            monthly_limit = request.form.get("monthly_limit", "").strip()
            budget_month = request.form.get("budget_month", "").strip()
            budget_year = request.form.get("budget_year", "").strip()

            # Validate monthly limit
            try:
                monthly_limit = float(monthly_limit)

                if monthly_limit <= 0:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Monthly budget must be greater than zero.")
                return render_template(
                    "set_budget.html",
                    categories=categories,
                    current_month=current_date.month,
                    current_year=current_date.year
                )

            # Validate category ID
            try:
                category_id = int(category_id)
            except (ValueError, TypeError):
                flash("Invalid category selected.")
                return render_template(
                    "set_budget.html",
                    categories=categories,
                    current_month=current_date.month,
                    current_year=current_date.year
                )

            cursor.execute("""
                SELECT category_id FROM categories
                WHERE category_id = %s
            """, (category_id,))

            if not cursor.fetchone():
                flash("Selected category does not exist.")
                return render_template(
                    "set_budget.html",
                    categories=categories,
                    current_month=current_date.month,
                    current_year=current_date.year
                )

            # Validate month and year
            try:
                budget_month = int(budget_month)
                budget_year = int(budget_year)

                if not 1 <= budget_month <= 12:
                    raise ValueError

                if not 2000 <= budget_year <= 2100:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Please enter a valid budget month and year.")
                return render_template(
                    "set_budget.html",
                    categories=categories,
                    current_month=current_date.month,
                    current_year=current_date.year
                )

            # Save budget
            query = """
            INSERT INTO budgets
            (user_id, category_id, monthly_limit, budget_month, budget_year)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
            monthly_limit = VALUES(monthly_limit)
            """

            cursor.execute(query, (
                user_id,
                category_id,
                monthly_limit,
                budget_month,
                budget_year
            ))

            connection.commit()

            flash("Budget saved successfully!")
            return redirect(url_for("dashboard"))

        return render_template(
            "set_budget.html",
            categories=categories,
            current_month=current_date.month,
            current_year=current_date.year
        )

    except Exception as error:

        connection.rollback()
        print("Budget error:", error)

        flash("Unable to save budget.")
        return redirect(url_for("dashboard"))

    finally:

        cursor.close()
        connection.close()



# ---------------- MONTHLY REPORTS ----------------

@app.route("/reports")
def reports():

    if "user_id" not in session:
        return redirect(url_for("login"))

    from datetime import date

    month = request.args.get("month", date.today().month, type=int)
    year = request.args.get("year", date.today().year, type=int)

    if month < 1 or month > 12 or year < 2000 or year > 2100:
        flash("Invalid report period.")
        return redirect(url_for("dashboard"))

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        user_id = session["user_id"]

        # Monthly summary
        query = """
        SELECT
            COALESCE(SUM(amount), 0) AS total_expenses,
            COUNT(*) AS total_transactions,
            COALESCE(AVG(amount), 0) AS average_expense
        FROM expenses
        WHERE user_id = %s
        AND MONTH(expense_date) = %s
        AND YEAR(expense_date) = %s
        """

        cursor.execute(query, (user_id, month, year))
        summary = cursor.fetchone()

        # Category-wise report
        query = """
        SELECT
            c.category_name,
            SUM(e.amount) AS total
        FROM expenses e
        JOIN categories c
        ON e.category_id = c.category_id
        WHERE e.user_id = %s
        AND MONTH(e.expense_date) = %s
        AND YEAR(e.expense_date) = %s
        GROUP BY c.category_name
        ORDER BY total DESC
        """

        cursor.execute(query, (user_id, month, year))
        category_report = cursor.fetchall()

        # Payment method report
        query = """
        SELECT
            COALESCE(payment_method, 'N/A') AS payment_method,
            SUM(amount) AS total
        FROM expenses
        WHERE user_id = %s
        AND MONTH(expense_date) = %s
        AND YEAR(expense_date) = %s
        GROUP BY payment_method
        ORDER BY total DESC
        """

        cursor.execute(query, (user_id, month, year))
        payment_report = cursor.fetchall()

        # Monthly transactions
        query = """
        SELECT
            e.amount,
            e.expense_date,
            e.description,
            e.payment_method,
            c.category_name
        FROM expenses e
        JOIN categories c
        ON e.category_id = c.category_id
        WHERE e.user_id = %s
        AND MONTH(e.expense_date) = %s
        AND YEAR(e.expense_date) = %s
        ORDER BY e.expense_date DESC
        """

        cursor.execute(query, (user_id, month, year))
        transactions = cursor.fetchall()

        return render_template(
            "reports.html",
            summary=summary,
            category_report=category_report,
            payment_report=payment_report,
            transactions=transactions,
            selected_month=month,
            selected_year=year
        )

    finally:
        cursor.close()
        connection.close()

@app.route("/export-csv")
def export_csv():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    month = request.args.get("month", type=int, default=datetime.now().month)
    year = request.args.get("year", type=int, default=datetime.now().year)

    if month < 1 or month > 12 or year < 2000 or year > 2100:
        return "Invalid month or year", 400

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        query = """
        SELECT
            e.expense_date,
            c.category_name,
            e.amount,
            e.description,
            e.payment_method
        FROM expenses e
        JOIN categories c
        ON e.category_id = c.category_id
        WHERE e.user_id = %s
        AND MONTH(e.expense_date) = %s
        AND YEAR(e.expense_date) = %s
        ORDER BY e.expense_date DESC
        """

        cursor.execute(query, (user_id, month, year))
        expenses = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Date",
            "Category",
            "Amount",
            "Description",
            "Payment Method"
        ])

        for expense in expenses:
            writer.writerow([
                expense["expense_date"],
                expense["category_name"],
                expense["amount"],
                expense["description"],
                expense["payment_method"]
            ])

        csv_data = io.BytesIO(output.getvalue().encode("utf-8-sig"))

        return send_file(
            csv_data,
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"expenses_{year}_{month}.csv"
        )

    finally:
        cursor.close()
        connection.close()


@app.route("/recurring-expenses", methods=["GET", "POST"])
def recurring_expenses():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute("SELECT * FROM categories")
        categories = cursor.fetchall()

        if request.method == "POST":

            category_id = request.form.get("category_id", "").strip()
            amount = request.form.get("amount", "").strip()
            description = request.form.get("description", "").strip()
            frequency = request.form.get("frequency", "").strip()
            next_due_date = request.form.get("next_due_date", "").strip()

            # Validate amount
            try:
                amount = float(amount)

                if amount <= 0:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Amount must be greater than zero.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            # Validate category
            try:
                category_id = int(category_id)
            except (ValueError, TypeError):
                flash("Invalid category selected.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            cursor.execute("""
                SELECT category_id FROM categories
                WHERE category_id = %s
            """, (category_id,))

            if not cursor.fetchone():
                flash("Selected category does not exist.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            # Validate description
            if len(description) > 255:
                flash("Description cannot exceed 255 characters.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            # Validate frequency
            allowed_frequencies = [
                "Daily", "Weekly", "Monthly", "Yearly"
            ]

            if frequency not in allowed_frequencies:
                flash("Invalid recurring frequency.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            # Validate next due date
            try:
                next_due_date = datetime.strptime(
                    next_due_date, "%Y-%m-%d"
                ).date()

            except ValueError:
                flash("Please enter a valid next due date.")
                return render_template(
                    "recurring_expenses.html",
                    categories=categories,
                    recurring_list=[]
                )

            # Insert recurring expense
            cursor.execute("""
                INSERT INTO recurring_expenses
                (user_id, category_id, amount, description,
                 frequency, next_due_date)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                user_id,
                category_id,
                amount,
                description,
                frequency,
                next_due_date
            ))

            connection.commit()

            flash("Recurring expense added successfully!")
            return redirect(url_for("recurring_expenses"))

        # Fetch recurring expenses belonging to logged-in user
        cursor.execute("""
            SELECT
                r.recurring_id,
                c.category_name,
                r.amount,
                r.description,
                r.frequency,
                r.next_due_date,
                r.is_active
            FROM recurring_expenses r
            JOIN categories c
            ON r.category_id = c.category_id
            WHERE r.user_id = %s
            ORDER BY r.next_due_date ASC
        """, (user_id,))

        recurring_list = cursor.fetchall()

        return render_template(
            "recurring_expenses.html",
            categories=categories,
            recurring_list=recurring_list
        )

    except Exception as error:

        connection.rollback()
        print("Recurring expense error:", error)

        flash("Unable to process recurring expense.")
        return redirect(url_for("recurring_expenses"))

    finally:

        cursor.close()
        connection.close()


@app.route("/edit-recurring-expense/<int:recurring_id>", methods=["GET", "POST"])
def edit_recurring_expense(recurring_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT * FROM recurring_expenses
            WHERE recurring_id = %s AND user_id = %s
        """, (recurring_id, user_id))

        expense = cursor.fetchone()

        if not expense:
            return "Recurring expense not found", 404

        if request.method == "POST":

            category_id = request.form["category_id"]
            amount = request.form["amount"]
            description = request.form["description"]
            frequency = request.form["frequency"]
            next_due_date = request.form["next_due_date"]

            cursor.execute("""
                UPDATE recurring_expenses
                SET category_id = %s,
                    amount = %s,
                    description = %s,
                    frequency = %s,
                    next_due_date = %s
                WHERE recurring_id = %s AND user_id = %s
            """, (
                category_id,
                amount,
                description,
                frequency,
                next_due_date,
                recurring_id,
                user_id
            ))

            connection.commit()

            return redirect(url_for("recurring_expenses"))

        cursor.execute("SELECT * FROM categories")
        categories = cursor.fetchall()

        return render_template(
            "edit_recurring_expense.html",
            expense=expense,
            categories=categories
        )

    finally:
        cursor.close()
        connection.close()



@app.route("/delete-recurring-expense/<int:recurring_id>", methods=["POST"])
def delete_recurring_expense(recurring_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor()

    try:
        cursor.execute("""
            DELETE FROM recurring_expenses
            WHERE recurring_id = %s AND user_id = %s
        """, (recurring_id, user_id))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Recurring expense deleted successfully!")
        else:
            flash("Recurring expense not found!")

        return redirect(url_for("recurring_expenses"))

    except Exception as error:
        connection.rollback()
        print("Delete recurring expense error:", error)
        flash("Unable to delete recurring expense.")
        return redirect(url_for("recurring_expenses"))

    finally:
        cursor.close()
        connection.close()


@app.route("/toggle-recurring-expense/<int:recurring_id>", methods=["POST"])
def toggle_recurring_expense(recurring_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = get_connection()

    if not connection:
        return "Database connection failed!"

    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE recurring_expenses
            SET is_active = NOT is_active
            WHERE recurring_id = %s AND user_id = %s
        """, (recurring_id, user_id))

        connection.commit()

        if cursor.rowcount > 0:
            flash("Recurring expense status updated!")
        else:
            flash("Recurring expense not found!")

        return redirect(url_for("recurring_expenses"))

    except Exception as error:
        connection.rollback()
        print("Toggle recurring expense error:", error)
        flash("Unable to update recurring expense status.")
        return redirect(url_for("recurring_expenses"))

    finally:
        cursor.close()
        connection.close()










# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out successfully!")

    return redirect(url_for("login"))


def process_recurring_expenses():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        today = datetime.now().date()

        cursor.execute("""
            SELECT *
            FROM recurring_expenses
            WHERE is_active = 1
            AND next_due_date <= %s
        """, (today,))

        due_expenses = cursor.fetchall()

        for expense in due_expenses:

            due_date = expense["next_due_date"]

            if expense["last_generated_date"] == due_date:
                continue

            if expense["frequency"] not in ["Daily", "Weekly", "Monthly", "Yearly"]:
                continue

            cursor.execute("""
                INSERT INTO expenses
                (user_id, category_id, amount, expense_date,
                 description, payment_method)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                expense["user_id"],
                expense["category_id"],
                expense["amount"],
                due_date,
                expense["description"],
                "Recurring"
            ))

            if expense["frequency"] == "Daily":
                next_date = due_date + timedelta(days=1)

            elif expense["frequency"] == "Weekly":
                next_date = due_date + timedelta(weeks=1)

            elif expense["frequency"] == "Monthly":
                next_date = due_date + relativedelta(months=1)

            elif expense["frequency"] == "Yearly":
                next_date = due_date + relativedelta(years=1)

            else:
                continue

            cursor.execute("""
                UPDATE recurring_expenses
                SET last_generated_date = %s,
                    next_due_date = %s
                WHERE recurring_id = %s
            """, (
                due_date,
                next_date,
                expense["recurring_id"]
            ))

        connection.commit()

    except Exception as error:
        connection.rollback()
        print("Recurring expense error:", error)

    finally:
        cursor.close()
        connection.close()

@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_server_error(error):
    return render_template("500.html"), 500



if __name__ == "__main__":

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        func=process_recurring_expenses,
        trigger="cron",
        hour=0,
        minute=5
    )

    scheduler.start()

    app.run(debug=True, use_reloader=False)

