# Daily ExpenseFlow 💰

A personal expense management web application built using Python, Flask, and MySQL. ExpenseFlow helps users record expenses, manage budgets, track recurring payments, and understand their spending habits.

## 🚀 Features

- **User Authentication** – User registration, login, password hashing, and logout.
- **Expense Management** – Add, edit, and delete expenses.
- **Category Management** – Organize expenses by categories.
- **Budget Management** – Set monthly budgets and monitor spending.
- **Recurring Expenses** – Manage daily, weekly, monthly, and yearly recurring expenses.
- **Dashboard** – View monthly spending and recent transactions.
- **Visual Analytics** – Analyze expenses through charts.
- **Monthly Reports** – Review monthly expense summaries.
- **CSV Export** – Export expense records.
- **Security** – CSRF protection, session management, and user-specific data access.
- **Custom Error Pages** – Custom 404 and 500 error pages.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| MySQL | Database |
| HTML | Page structure |
| CSS | Styling |
| JavaScript | Frontend interactions |
| Chart.js | Data visualization |
| Git & GitHub | Version control |

## 📁 Project Structure

```text
ExpenseManagement/
│
├── templates/
│   ├── 404.html
│   ├── 500.html
│   ├── add_expense.html
│   ├── dashboard.html
│   ├── edit_expense.html
│   ├── edit_recurring_expense.html
│   ├── login.html
│   ├── recurring_expenses.html
│   ├── register.html
│   ├── reports.html
│   └── set_budget.html
│
├── .gitignore
├── database.py
├── main.py
├── README.md
└── .env
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/nithindhanireddy-dev/Daily_ExpenseFlow.git
```

### 2. Navigate to the project directory

```bash
cd Daily_ExpenseFlow
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate
```

### 5. Install dependencies

```bash
pip install Flask mysql-connector-python python-dotenv Flask-WTF APScheduler python-dateutil
```

### 6. Configure environment variables

Create a `.env` file in the project root:

```env
SECRET_KEY=your_secret_key
DB_HOST=127.0.0.1
DB_PORT=3307
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=expense_management
```

Use your actual MySQL configuration and the variable names expected by `database.py`. Never upload your real `.env` file to GitHub.

### 7. Set up the database

Create the MySQL database named `expense_management` and create the required tables using your project database schema.

### 8. Run the application

```bash
python main.py
```

Open your browser:

```text
http://127.0.0.1:5000/
```

## 🔐 Security

- Password hashing using Werkzeug.
- CSRF protection using Flask-WTF.
- Session-based authentication.
- User-specific expense access.
- Environment variables for sensitive configuration.
- Parameterized SQL queries.

## 👨‍💻 Author

**Nithin Dhanireddy**




GitHub: [nithindhanireddy-dev](https://github.com/nithindhanireddy-dev)
## 📸 Screenshots

### Dashboard

![ExpenseFlow Dashboard](screenshots/dashboard-new.png)
---
### Add Expense
![Add Expense](screenshots/add_expense.png)

### Monthly Budget
![Monthly Budget](screenshots/monthly_budget.png)

### Recurring Expenses
![Recurring Expenses](screenshots/recurring_expense.png)

### Monthly Reports
![Monthly Reports](screenshots/monthly_reports.png)
*Daily ExpenseFlow – Track expenses. Manage budgets. Understand your money.*