import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")

@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    user_id = session["user_id"]
    portfolio = db.execute("SELECT * FROM portfolios WHERE user_id = ?", user_id)
    cash_left = db.execute("SELECT cash FROM users WHERE id = ?", user_id)


    if cash_left and "cash" in cash_left[0]:
        cash_left = float(cash_left[0]["cash"])
    else:
        cash_left = 0.0
    total = cash_left

    try:
        for stock in portfolio:
            symbol = stock["symbol"]
            stock_info = lookup(symbol)
            if not stock_info:
                return apology("Invalid symbol")
            if "price" not in stock_info or stock_info["price"] is None:
                return apology("Error fetching stock price")
            price = float(stock_info["price"])
            stock_value = price * stock["shares"]

            stock.update({"price": price, "stock_value": stock_value})
            total += float(stock["stock_value"])
    except (ValueError, LookupError):
        return apology("Error fetching stock data")
    print(f"Cash left: {cash_left}")
    print(f"Total: {total}")
    return render_template("index.html", portfolio=portfolio, cash_left=cash_left, total=total)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    if request.method == "POST":
        user_id = session["user_id"]
        portfolio = db.execute("SELECT * FROM portfolios WHERE user_id = ?", user_id)

        symbol = request.form.get("symbol")
        stock = lookup(symbol)
        shares = request.form.get("shares")
        if not shares.isdigit() or int(shares) <= 0:
            return apology("Number of shares must be a positive integer!")

        if not symbol or not stock:
            return apology("Symbol is not valid")

        transaction_value = int(shares) * stock["price"]
        user_cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
        user_cash = user_cash[0]["cash"]

        if user_cash < transaction_value + 1:
            return apology("Not enough money")

        update_user_cash = user_cash - transaction_value
        db.execute("UPDATE users SET cash = ? WHERE id = ?", update_user_cash, user_id)

        balance = f"${update_user_cash:,.2f} (-${transaction_value:,.2f})"

        existing_stock = db.execute("SELECT shares FROM portfolios WHERE user_id = ? AND symbol = ?", user_id, symbol)
        if existing_stock:
            new_shares = existing_stock[0]["shares"] + int(shares)
            db.execute("UPDATE portfolios SET shares = ?, stock_value = ? WHERE user_id = ? AND symbol = ?", new_shares, new_shares * stock["price"], user_id, symbol)

        else:
            stock_value = int(shares) * stock["price"]
            db.execute(
                "INSERT INTO portfolios (user_id, symbol, shares, price, stock_value) VALUES (?, ?, ?, ?, ?)",
                user_id,
                symbol,
                shares,
                stock["price"],
                stock_value
            )

        db.execute(
            "INSERT INTO history (user_id, symbol, shares, action, balance) VALUES (?, ?, ?, ?, ?)",
            user_id,
            symbol,
            shares,
            "BOUGHT",
            balance
        )
        return redirect("/")

    return render_template("buy.html")


@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    user_id = session["user_id"]
    portfolio = db.execute("SELECT * FROM history WHERE user_id = ?", user_id)
    return render_template("history.html", portfolio=portfolio)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username")

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password")

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/password", methods=["GET", "POST"])
@login_required
def password():
    """ Change Password """
    if request.method == "POST":
        password = request.form.get("password")
        new_password = request.form.get("new_password")
        confirmation = request.form.get("confirmation")


        hash = db.execute("SELECT hash FROM users WHERE id = ?", session["user_id"])
        hash = hash[0]['hash']

        print(f"New password: {new_password}")
        if not new_password:
            return apology("Invalid New Password")
        if not check_password_hash(hash, password):
            return apology("Old Password Incorrect")
        if new_password != confirmation:
            return apology("Passwords do not match")

        hash = generate_password_hash(confirmation)

        db.execute("UPDATE users SET hash = ? WHERE id = ?", hash, session["user_id"])

        return redirect("/")
    return render_template("password.html")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    if request.method == "POST":
        stock = lookup(str(request.form.get("symbol")))
        if not stock:
            return apology("Invalid symbol!")
        stock["price"] = usd(stock["price"])
        return render_template("quoted.html", stock=stock)
    return render_template("quote.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return apology("Invalid Username")
        if not password:
            return apology("Invalid Password")
        if password != confirmation:
            return apology("Passwords do not match")
        if len(db.execute("SELECT * FROM users WHERE username = ?", username)) > 0:
            return apology("Username already taken")

        hashed_password = generate_password_hash(password)
        db.execute("INSERT INTO users (username, hash) VALUES (?, ?)", username, hashed_password)

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)
        session["user_id"] = rows[0]["id"]

        return redirect("/")

    return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    user_id = session["user_id"]
    portfolio = db.execute("SELECT * FROM portfolios WHERE user_id = ?", user_id)

    if request.method == "POST":
        symbol = request.form.get("symbol")
        stock = lookup(symbol)
        shares = int(request.form.get("shares"))

        owned_stock = db.execute(
            "SELECT shares FROM portfolios WHERE user_id = ? AND symbol = ?",
            user_id,
            symbol,
        )

        if not owned_stock:
            return apology(f"You don't own any shares of {symbol}!")

        current_shares = sum([stock["shares"] for stock in owned_stock])
        if current_shares < shares:
            return apology("You don't have enough shares to sell!")

        cash = db.execute("SELECT cash FROM users WHERE id = ?", user_id)
        cash = cash[0]["cash"]
        price = stock["price"]
        cash += shares * price

        for info in owned_stock:
            if info["shares"] > shares:
                db.execute(
                    "UPDATE portfolios SET shares = ? WHERE user_id = ? AND symbol = ?",
                    info["shares"] - shares,
                    user_id,
                    symbol,
                )
            else:
                db.execute(
                    "DELETE FROM portfolios WHERE user_id = ? AND symbol = ?",
                    user_id,
                    symbol,
                )

        balance = f"${cash:,.2f} (+${(shares * price):,.2f})"

        db.execute("UPDATE users SET cash = ? WHERE id = ?", cash, user_id)

        db.execute(
            "INSERT INTO history (user_id, symbol, shares, action, balance) VALUES (?, ?, ?, ?, ?)",
            user_id,
            symbol,
            shares,
            "SOLD",
            balance,
        )

        return redirect("/")

    return render_template("sell.html", portfolio=portfolio)
