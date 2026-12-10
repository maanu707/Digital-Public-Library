import os
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key")

DATABASE = "library.db"


# Connect to the database
def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# Create the required tables
def create_tables():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            publication TEXT,
            branch TEXT,
            available INTEGER DEFAULT 1
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS borrowing_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            borrower_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Borrowed',
            borrowed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            returned_at TEXT,
            FOREIGN KEY (book_id) REFERENCES books(id)
        )
    """)
    
    connection.execute("""
        CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_name TEXT NOT NULL,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT,
            quantity INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'Pending',
            donated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Add status column if the donations table already existed
    donation_columns = connection.execute(
        "PRAGMA table_info(donations)"
    ).fetchall()

    column_names = [column["name"] for column in donation_columns]

    if "status" not in column_names:
        connection.execute("""
            ALTER TABLE donations
            ADD COLUMN status TEXT NOT NULL DEFAULT 'Pending'
        """)
            
            # Book Exchange Table
    connection.execute("""
        CREATE TABLE IF NOT EXISTS book_exchanges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_name TEXT NOT NULL,
            offered_title TEXT NOT NULL,
            offered_author TEXT NOT NULL,
            desired_title TEXT NOT NULL,
            category TEXT,
            book_condition TEXT,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'Available',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

        # Exchange Requests Table
    connection.execute("""
        CREATE TABLE IF NOT EXISTS exchange_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exchange_id INTEGER NOT NULL,
            requester_name TEXT NOT NULL,
            message TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            responded_at TEXT,
            FOREIGN KEY (exchange_id) REFERENCES book_exchanges(id)
        )
    """)



    connection.commit()
    connection.close()


# Home page
@app.route("/")
def home():
    connection = get_db_connection()

    books = connection.execute(
        "SELECT * FROM books ORDER BY title"
    ).fetchall()

    connection.close()
    return render_template("index.html", books=books)


# Borrow a book
@app.route("/borrow/<int:book_id>", methods=["POST"])
def borrow_book(book_id):
    borrower_name = request.form.get("borrower_name", "").strip()

    if not borrower_name:
        flash("Please enter your name before borrowing a book.")
        return redirect(url_for("home"))

    connection = get_db_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        book = connection.execute(
            "SELECT quantity FROM books WHERE id = ?",
            (book_id,)
        ).fetchone()

        if book is None:
            connection.rollback()
            flash("Book not found.")

        elif book["quantity"] <= 0:
            connection.rollback()
            flash("Sorry, this book is currently unavailable.")

        else:
            connection.execute("""
                UPDATE books
                SET quantity = quantity - 1,
                    available = CASE
                        WHEN quantity - 1 > 0 THEN 1
                        ELSE 0
                    END
                WHERE id = ?
            """, (book_id,))

            connection.execute("""
                INSERT INTO borrowing_records
                    (book_id, borrower_name)
                VALUES (?, ?)
            """, (book_id, borrower_name))

            connection.commit()
            flash("Book borrowed successfully!")

    except sqlite3.Error:
        connection.rollback()
        flash("A database error occurred. Please try again.")

    finally:
        connection.close()

    return redirect(url_for("home"))




# Donate a book
@app.route("/donate", methods=["POST"])
def donate_book():
    donor_name = request.form.get("donor_name", "").strip()
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    category = request.form.get("category", "").strip()
    quantity_text = request.form.get("quantity", "1").strip()

    if not donor_name or not title or not author:
        flash("Please fill in your name, book title, and author.")
        return redirect(url_for("home"))

    try:
        quantity = int(quantity_text)
        if quantity < 1:
            raise ValueError
    except ValueError:
        flash("Quantity must be a whole number greater than zero.")
        return redirect(url_for("home"))

    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO donations
                (donor_name, title, author, category, quantity)
            VALUES (?, ?, ?, ?, ?)
        """, (donor_name, title, author, category, quantity))

        connection.commit()
        flash("Thank you! Your book donation has been recorded.")

    except sqlite3.Error:
        connection.rollback()
        flash("Could not save the donation. Please try again.")

    finally:
        connection.close()

    return redirect(url_for("home"))




# My Borrowed Books page
@app.route("/my-borrowed-books")
def my_borrowed_books():
    connection = get_db_connection()

    records = connection.execute("""
        SELECT
            borrowing_records.id AS record_id,
            borrowing_records.borrower_name,
            borrowing_records.status,
            borrowing_records.borrowed_at,
            borrowing_records.returned_at,
            books.title,
            books.author
        FROM borrowing_records
        JOIN books ON borrowing_records.book_id = books.id
        ORDER BY borrowing_records.borrowed_at DESC
    """).fetchall()

    connection.close()

    return render_template(
        "my_borrowed_books.html",
        records=records
    )


# Return a borrowed book
@app.route("/return/<int:record_id>", methods=["POST"])
def return_book(record_id):
    connection = get_db_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        record = connection.execute("""
            SELECT book_id, status
            FROM borrowing_records
            WHERE id = ?
        """, (record_id,)).fetchone()

        if record is None:
            connection.rollback()
            flash("Borrowing record not found.")

        elif record["status"] != "Borrowed":
            connection.rollback()
            flash("This book has already been returned.")

        else:
            connection.execute("""
                UPDATE books
                SET quantity = quantity + 1,
                    available = 1
                WHERE id = ?
            """, (record["book_id"],))

            connection.execute("""
                UPDATE borrowing_records
                SET status = 'Returned',
                    returned_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (record_id,))

            connection.commit()
            flash("Book returned successfully!")

    except sqlite3.Error:
        connection.rollback()
        flash("A database error occurred. Please try again.")

    finally:
        connection.close()

    return redirect(url_for("home"))


    # Donation History

# Donation History
@app.route("/donation-history")
def donation_history():
    connection = get_db_connection()

    donations = connection.execute("""
        SELECT *
        FROM donations
        ORDER BY donated_at DESC
    """).fetchall()

    pending_count = connection.execute("""
        SELECT COUNT(*) FROM donations
        WHERE status = 'Pending'
    """).fetchone()[0]

    approved_count = connection.execute("""
        SELECT COUNT(*) FROM donations
        WHERE status = 'Approved'
    """).fetchone()[0]

    rejected_count = connection.execute("""
        SELECT COUNT(*) FROM donations
        WHERE status = 'Rejected'
    """).fetchone()[0]

    connection.close()

    return render_template(
        "donation_history.html",
        donations=donations,
        pending_count=pending_count,
        approved_count=approved_count,
        rejected_count=rejected_count
    )



# Librarian dashboard
@app.route("/librarian")
def librarian_dashboard():
    connection = get_db_connection()

    # Get pending donations
    donations = connection.execute("""
        SELECT *
        FROM donations
        WHERE status = 'Pending'
        ORDER BY donated_at DESC
    """).fetchall()

    # Get all book exchange listings
    exchanges = connection.execute("""
        SELECT *
        FROM book_exchanges
        ORDER BY created_at DESC
    """).fetchall()

    # Count pending exchange requests
    pending_requests = connection.execute("""
        SELECT COUNT(*)
        FROM exchange_requests
        WHERE status = 'Pending'
    """).fetchone()[0]

    # Dashboard statistics
    total_books = connection.execute("""
    SELECT COUNT(*)
    FROM books
""").fetchone()[0]

    borrowed_books = connection.execute("""
        SELECT COUNT(*)
        FROM borrowing_records
        WHERE status = 'Borrowed'
    """).fetchone()[0]

    total_donations = connection.execute("""
        SELECT COUNT(*)
        FROM donations
    """).fetchone()[0]

    total_exchanges = connection.execute("""
        SELECT COUNT(*)
        FROM book_exchanges
    """).fetchone()[0]

    connection.close()

    return render_template(
        "librarian.html",
        donations=donations,
        exchanges=exchanges,
        pending_requests=pending_requests,
        total_books=total_books,
        borrowed_books=borrowed_books,
        total_donations=total_donations,
        total_exchanges=total_exchanges
    )


# Approve a donation
@app.route("/approve-donation/<int:donation_id>", methods=["POST"])
def approve_donation(donation_id):
    connection = get_db_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        donation = connection.execute("""
            SELECT *
            FROM donations
            WHERE id = ? AND status = 'Pending'
        """, (donation_id,)).fetchone()

        if donation is None:
            connection.rollback()
            flash("Donation not found or already reviewed.")
            return redirect(url_for("librarian_dashboard"))

        connection.execute("""
            INSERT INTO books
                (title, author, available, quantity, category,image_url)
            VALUES (?, ?, 1, ?, ?,?)
        """, (
            donation["title"],
            donation["author"],
            donation["quantity"],
            donation["category"],
            donation["image_url"]
        
        ))

        connection.execute("""
            UPDATE donations
            SET status = 'Approved'
            WHERE id = ?
        """, (donation_id,))

        connection.commit()
        flash("Donation approved and added to the catalogue!")

    except sqlite3.Error:
        connection.rollback()
        flash("Could not approve the donation. Please check the database.")

    finally:
        connection.close()

    return redirect(url_for("librarian_dashboard"))


# Reject a donation
@app.route("/reject-donation/<int:donation_id>", methods=["POST"])
def reject_donation(donation_id):
    connection = get_db_connection()

    connection.execute("""
        UPDATE donations
        SET status = 'Rejected'
        WHERE id = ? AND status = 'Pending'
    """, (donation_id,))

    connection.commit()
    connection.close()

    flash("Donation rejected.")
    return redirect(url_for("librarian_dashboard"))


    
# Display Book Exchange Page
@app.route("/book-exchange")
def book_exchange():
    connection = get_db_connection()

    exchanges = connection.execute("""
        SELECT *
        FROM book_exchanges
        WHERE status = 'Available'
        ORDER BY created_at DESC
    """).fetchall()

    connection.close()

    return render_template(
        "book_exchange.html",
        exchanges=exchanges
    )


# Add a New Book Exchange
@app.route("/add-exchange", methods=["POST"])
def add_exchange():
    owner_name = request.form.get("owner_name", "").strip()
    offered_title = request.form.get("offered_title", "").strip()
    offered_author = request.form.get("offered_author", "").strip()
    desired_title = request.form.get("desired_title", "").strip()
    category = request.form.get("category", "").strip()
    book_condition = request.form.get("book_condition", "").strip()
    description = request.form.get("description", "").strip()

    if not owner_name or not offered_title or not offered_author or not desired_title:
        flash("Please fill in all required fields.")
        return redirect(url_for("book_exchange"))

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO book_exchanges
        (owner_name, offered_title, offered_author, desired_title,
         category, book_condition, description)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        owner_name,
        offered_title,
        offered_author,
        desired_title,
        category,
        book_condition,
        description
    ))

    connection.commit()
    connection.close()

    flash("Your book has been submitted for exchange successfully!")

    return redirect(url_for("book_exchange"))

    
# Submit an Exchange Request
@app.route("/request-exchange/<int:exchange_id>", methods=["POST"])
def request_exchange(exchange_id):
    requester_name = request.form.get("requester_name", "").strip()
    message = request.form.get("message", "").strip()

    if not requester_name:
        flash("Please enter your name.")
        return redirect(url_for("book_exchange"))

    connection = get_db_connection()

    exchange = connection.execute("""
        SELECT * FROM book_exchanges
        WHERE id = ? AND status = 'Available'
    """, (exchange_id,)).fetchone()

    if exchange is None:
        connection.close()
        flash("This book is no longer available for exchange.")
        return redirect(url_for("book_exchange"))

    connection.execute("""
        INSERT INTO exchange_requests
        (exchange_id, requester_name, message)
        VALUES (?, ?, ?)
    """, (exchange_id, requester_name, message))

    connection.commit()
    connection.close()

    flash("Your exchange request has been submitted successfully!")

    return redirect(url_for("book_exchange"))

    
# View All Exchange Requests
@app.route("/exchange-requests")
def exchange_requests():
    connection = get_db_connection()

    requests = connection.execute("""
        SELECT
            exchange_requests.*,
            book_exchanges.owner_name,
            book_exchanges.offered_title,
            book_exchanges.offered_author,
            book_exchanges.desired_title
        FROM exchange_requests
        JOIN book_exchanges
        ON exchange_requests.exchange_id = book_exchanges.id
        ORDER BY exchange_requests.requested_at DESC
    """).fetchall()

    connection.close()

    return render_template(
        "exchange_requests.html",
        requests=requests
    )

    
# Exchange History

# Exchange History
@app.route("/exchange-history")
def exchange_history():
    connection = get_db_connection()

    history = connection.execute("""
        SELECT
            exchange_requests.*,
            book_exchanges.owner_name,
            book_exchanges.offered_title,
            book_exchanges.offered_author,
            book_exchanges.desired_title
        FROM exchange_requests
        JOIN book_exchanges
        ON exchange_requests.exchange_id = book_exchanges.id
        ORDER BY exchange_requests.requested_at DESC
    """).fetchall()

    summary = connection.execute("""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END), 0) AS pending,
            COALESCE(SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END), 0) AS accepted,
            COALESCE(SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END), 0) AS rejected
        FROM exchange_requests
    """).fetchone()

    connection.close()

    return render_template(
        "exchange_history.html",
        history=history,
        summary=summary
    )



    
# Accept or Reject Exchange Requests
@app.route("/respond-exchange/<int:request_id>", methods=["POST"])
def respond_exchange(request_id):
    action = request.form.get("action")

    if action not in ["Accepted", "Rejected"]:
        flash("Invalid exchange action.")
        return redirect(url_for("exchange_requests"))

    connection = get_db_connection()

    exchange_request = connection.execute("""
        SELECT *
        FROM exchange_requests
        WHERE id = ?
    """, (request_id,)).fetchone()

    if exchange_request is None:
        connection.close()
        flash("Exchange request not found.")
        return redirect(url_for("exchange_requests"))

    if exchange_request["status"] != "Pending":
        connection.close()
        flash("This request has already been handled.")
        return redirect(url_for("exchange_requests"))

    connection.execute("""
        UPDATE exchange_requests
        SET status = ?, responded_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (action, request_id))

    if action == "Accepted":
        connection.execute("""
            UPDATE book_exchanges
            SET status = 'Exchanged'
            WHERE id = ?
        """, (exchange_request["exchange_id"],))

        connection.execute("""
            UPDATE exchange_requests
            SET status = 'Rejected',
                responded_at = CURRENT_TIMESTAMP
            WHERE exchange_id = ?
            AND id != ?
            AND status = 'Pending'
        """, (exchange_request["exchange_id"], request_id))

    connection.commit()
    connection.close()

    flash("Exchange request " + action.lower() + " successfully!")

    return redirect(url_for("exchange_requests"))



# Start the application
if __name__ == "__main__":
    create_tables()
    app.run(debug=True)

