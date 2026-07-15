from cs50 import SQL

db = SQL("sqlite:///finance.db")

db.execute("""
CREATE TABLE portfolios (
    user_id INTEGER,
    symbol TEXT,
    shares INTEGER,
    price REAL,
    stock_value REAL
)
""")

db.execute("""
CREATE TABLE history (
    user_id INTEGER,
    name TEXT,
    symbol TEXT,
    shares INTEGER,
    action TEXT,
    balance TEXT
)
""")
