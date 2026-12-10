
import json
import sqlite3
from pathlib import Path

# Find the project folder
BASE_DIR = Path(__file__).resolve().parent
JSON_FILE = BASE_DIR / "books.json"
DATABASE = BASE_DIR / "library.db"


def import_books():
    # Check that the JSON file exists
    if not JSON_FILE.exists():
        print("Error: books.json was not found.")
        return

    # Read the JSON file
    with open(JSON_FILE, "r", encoding="utf-8") as file:
        books = json.load(file)

    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    # Create the table if it does not exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            publication TEXT,
            branch TEXT,
            available INTEGER DEFAULT 1
        )
    """)

    # Add columns needed for the JSON dataset
    existing_columns = {
        row[1] for row in cursor.execute(
            "PRAGMA table_info(books)"
        ).fetchall()
    }

    new_columns = {
        "image_url": "TEXT",
        "price": "REAL",
        "rating": "INTEGER",
        "quantity": "INTEGER DEFAULT 0",
        "description": "TEXT",
        "category": "TEXT"
    }

    for column, data_type in new_columns.items():
        if column not in existing_columns:
            cursor.execute(
                f"ALTER TABLE books ADD COLUMN {column} {data_type}"
            )

    added = 0
    skipped = 0

    for book in books:
        title = book.get("Books_Name")

        if not title:
            skipped += 1
            continue

        # Avoid importing the same title twice
        exists = cursor.execute(
            "SELECT id FROM books WHERE title = ? LIMIT 1",
            (title,)
        ).fetchone()

        if exists:
            skipped += 1
            continue

        cursor.execute("""
            INSERT INTO books (
                title, author, publication, branch, available,
                image_url, price, rating, quantity,
                description, category
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            title,
            "Unknown",
            None,
            None,
            int(book.get("Availability") or 0),
            book.get("Image_URL"),
            book.get("Books_Price"),
            book.get("Books_Rate"),
            int(book.get("Available_Quantity") or 0),
            book.get("Description"),
            book.get("Type")
        ))

        added += 1

    connection.commit()
    total = cursor.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]
    connection.close()

    print("Import completed!")
    print(f"New books added: {added}")
    print(f"Records skipped: {skipped}")
    print(f"Total books in database: {total}")


if __name__ == "__main__":
    import_books()
