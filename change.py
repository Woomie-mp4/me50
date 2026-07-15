from cs50 import SQL

db = SQL("sqlite:///finance.db")

db.execute("""
ALTER TABLE portfolios
    RENAME COLUMN current_price TO price;
""")
