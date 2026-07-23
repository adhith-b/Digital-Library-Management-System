# =========================================================
# MINI PROJECT: DIGITAL LIBRARY MANAGEMENT SYSTEM
# Built using Python Flask and JSON File Handling
# =========================================================

import os
import json
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session

app = Flask(__name__)
app.secret_key = "simple_library_secret_key"

# Path configuration for JSON data storage
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BOOKS_FILE = os.path.join(DATA_DIR, "books.json")
MEMBERS_FILE = os.path.join(DATA_DIR, "members.json")
TRANSACTIONS_FILE = os.path.join(DATA_DIR, "transactions.json")
RESERVATIONS_FILE = os.path.join(DATA_DIR, "reservations.json")

FINE_PER_DAY = 10.0  # ₹10 fine per day after due date


# ---------------------------------------------------------
# CUSTOM EXCEPTION CLASSES
# ---------------------------------------------------------
class DuplicateISBNError(Exception):
    """Raised when a book with the same ISBN already exists."""
    pass

class BookNotFoundError(Exception):
    """Raised when a requested book is not found in the file."""
    pass

class MemberNotFoundError(Exception):
    """Raised when a requested member is not found."""
    pass

class InsufficientCopiesError(Exception):
    """Raised when no copies of a book are available to issue."""
    pass


# ---------------------------------------------------------
# FILE HANDLING FUNCTIONS (JSON Read/Write)
# ---------------------------------------------------------
def read_json_file(filename, default_value=[]):
    """Reads data from a JSON file with exception handling for missing files."""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    if not os.path.exists(filename):
        write_json_file(filename, default_value)
        return default_value

    try:
        with open(filename, "r") as file:
            return json.load(file)
    except Exception as error:
        print(f"File Error: Could not read {filename}. Details: {error}")
        return default_value

def write_json_file(filename, data):
    """Writes data to a JSON file."""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    try:
        with open(filename, "w") as file:
            json.dump(data, file, indent=4)
    except Exception as error:
        print(f"File Error: Could not write to {filename}. Details: {error}")


# ---------------------------------------------------------
# HELPER FUNCTIONS & FINE CALCULATION LOGIC
# ---------------------------------------------------------
def get_current_date():
    """Returns today's date in YYYY-MM-DD format."""
    return date.today().strftime("%Y-%m-%d")

def calculate_fine(due_date_string, return_date_string=None):
    """
    Calculates fine amount at ₹10 per day after the due date.
    Returns (overdue_days, fine_amount).
    """
    if not due_date_string:
        return 0, 0.0

    try:
        due_dt = datetime.strptime(due_date_string, "%Y-%m-%d").date()
        
        if return_date_string:
            actual_dt = datetime.strptime(return_date_string, "%Y-%m-%d").date()
        else:
            actual_dt = date.today()

        days_diff = (actual_dt - due_dt).days

        if days_diff > 0:
            fine_amount = days_diff * FINE_PER_DAY
            return days_diff, fine_amount
        else:
            return 0, 0.0
    except ValueError:
        return 0, 0.0


# ---------------------------------------------------------
# ROUTE 1: DASHBOARD (HOME PAGE)
# ---------------------------------------------------------
@app.route("/")
def index():
    books = read_json_file(BOOKS_FILE)
    members = read_json_file(MEMBERS_FILE)
    transactions = read_json_file(TRANSACTIONS_FILE)

    # Basic loop calculations
    total_books_count = len(books)
    total_copies_sum = 0
    for b in books:
        total_copies_sum += b.get("total_copies", 0)

    total_members_count = len(members)

    active_borrowed_count = 0
    overdue_count = 0
    total_pending_fine = 0.0
    overdue_list = []

    for tx in transactions:
        if tx.get("status") == "Borrowed":
            active_borrowed_count += 1
            days_overdue, fine = calculate_fine(tx.get("due_date"))
            
            tx["days_overdue"] = days_overdue
            tx["calculated_fine"] = fine
            tx["is_overdue"] = (days_overdue > 0)

            if days_overdue > 0:
                overdue_count += 1
                total_pending_fine += fine
                overdue_list.append(tx)
        else:
            tx["days_overdue"] = 0
            tx["calculated_fine"] = tx.get("fine_amount", 0.0)
            tx["is_overdue"] = False

    # Top 5 most borrowed books
    sorted_books = sorted(books, key=lambda item: item.get("borrow_count", 0), reverse=True)
    top_5_books = sorted_books[:5]

    available_books = []
    for b in books:
        if b.get("available_copies", 0) > 0:
            available_books.append(b)

    return render_template(
        "index.html",
        total_books=total_books_count,
        total_copies=total_copies_sum,
        total_members=total_members_count,
        active_borrowed=active_borrowed_count,
        overdue_count=overdue_count,
        total_pending_fine=total_pending_fine,
        overdue_list=overdue_list,
        recent_transactions=transactions[-5:],
        top_books=top_5_books,
        available_books=available_books,
        members=members
    )


# ---------------------------------------------------------
# ROUTE 2: BOOK CATALOG & SEARCH
# ---------------------------------------------------------
@app.route("/books")
def books():
    books_data = read_json_file(BOOKS_FILE)
    members_data = read_json_file(MEMBERS_FILE)
    
    search_query = request.args.get("search", "").strip().lower()

    # Search filter logic using loop
    filtered_books = []
    if search_query:
        for book in books_data:
            title = book.get("title", "").lower()
            author = book.get("author", "").lower()
            isbn = book.get("isbn", "").lower()
            
            if (search_query in title) or (search_query in author) or (search_query in isbn):
                filtered_books.append(book)
    else:
        filtered_books = books_data

    return render_template("books.html", books=filtered_books, members=members_data, search_query=search_query)


@app.route("/books/add", methods=["POST"])
def add_book():
    # Simple admin check
    if not session.get("is_admin"):
        flash("Only Admin can add new books! Please login as Admin.", "danger")
        return redirect(url_for("login"))

    try:
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        category = request.form.get("category", "General").strip()
        copies = int(request.form.get("copies", 1))

        if not title or not author or not isbn:
            flash("Error: Title, Author, and ISBN are required!", "danger")
            return redirect(url_for("books"))

        books_data = read_json_file(BOOKS_FILE)

        # Exception Handling for Duplicate ISBN
        for b in books_data:
            if b.get("isbn") == isbn:
                raise DuplicateISBNError(f"Duplicate ISBN Error: Book with ISBN '{isbn}' already exists!")

        new_book = {
            "isbn": isbn,
            "title": title,
            "author": author,
            "category": category,
            "total_copies": copies,
            "available_copies": copies,
            "borrow_count": 0
        }

        books_data.append(new_book)
        write_json_file(BOOKS_FILE, books_data)
        flash(f"Book '{title}' added successfully!", "success")

    except DuplicateISBNError as err:
        flash(str(err), "danger")
    except Exception as err:
        flash(f"An error occurred: {err}", "danger")

    return redirect(url_for("books"))


@app.route("/books/delete/<isbn>", methods=["POST"])
def delete_book(isbn):
    if not session.get("is_admin"):
        flash("Only Admin can delete books!", "danger")
        return redirect(url_for("login"))

    books_data = read_json_file(BOOKS_FILE)
    updated_books = []
    found = False

    for b in books_data:
        if b.get("isbn") == isbn:
            found = True
        else:
            updated_books.append(b)

    if found:
        write_json_file(BOOKS_FILE, updated_books)
        flash(f"Book with ISBN '{isbn}' deleted.", "success")
    else:
        flash("Book not found!", "danger")

    return redirect(url_for("books"))


# ---------------------------------------------------------
# ROUTE 3: MEMBERS MANAGEMENT
# ---------------------------------------------------------
@app.route("/members")
def members():
    members_data = read_json_file(MEMBERS_FILE)
    return render_template("members.html", members=members_data)


@app.route("/members/add", methods=["POST"])
def add_member():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    role = request.form.get("role", "Student").strip()

    if not name or not email:
        flash("Error: Name and Email are required!", "danger")
        return redirect(url_for("members"))

    members_data = read_json_file(MEMBERS_FILE)

    # Generate Simple Member ID (e.g. MEM-101)
    new_id_number = 101 + len(members_data)
    member_id = f"MEM-{new_id_number}"

    new_member = {
        "id": member_id,
        "name": name,
        "email": email,
        "phone": phone,
        "role": role,
        "joined_date": get_current_date()
    }

    members_data.append(new_member)
    write_json_file(MEMBERS_FILE, members_data)
    flash(f"Member registered successfully! ID: {member_id}", "success")
    
    return redirect(url_for("members"))


# ---------------------------------------------------------
# ROUTE 4: BORROW & RETURN CIRCULATION (FINE ₹10/DAY)
# ---------------------------------------------------------
@app.route("/transactions")
def transactions():
    transactions_data = read_json_file(TRANSACTIONS_FILE)
    books_data = read_json_file(BOOKS_FILE)
    members_data = read_json_file(MEMBERS_FILE)

    # Calculate live overdue days & fines for display
    for tx in transactions_data:
        if tx.get("status") == "Borrowed":
            days_overdue, fine = calculate_fine(tx.get("due_date"))
            tx["days_overdue"] = days_overdue
            tx["calculated_fine"] = fine
            tx["is_overdue"] = (days_overdue > 0)
        else:
            tx["days_overdue"] = 0
            tx["calculated_fine"] = tx.get("fine_amount", 0.0)
            tx["is_overdue"] = False

    available_books = []
    for b in books_data:
        if b.get("available_copies", 0) > 0:
            available_books.append(b)

    return render_template(
        "transactions.html",
        transactions=transactions_data,
        available_books=available_books,
        members=members_data,
        today=get_current_date()
    )


@app.route("/transactions/issue", methods=["POST"])
def issue_book():
    try:
        isbn = request.form.get("isbn", "").strip()
        member_id = request.form.get("member_id", "").strip()
        days_borrowed = int(request.form.get("days", 14))

        books_data = read_json_file(BOOKS_FILE)
        members_data = read_json_file(MEMBERS_FILE)
        transactions_data = read_json_file(TRANSACTIONS_FILE)

        # Find book
        selected_book = None
        for b in books_data:
            if b.get("isbn") == isbn:
                selected_book = b
                break

        if not selected_book:
            raise BookNotFoundError("Book not found!")

        if selected_book.get("available_copies", 0) <= 0:
            raise InsufficientCopiesError("No copies available for this book right now!")

        # Find member
        selected_member = None
        for m in members_data:
            if m.get("id") == member_id:
                selected_member = m
                break

        if not selected_member:
            raise MemberNotFoundError("Member not found!")

        # Generate Transaction ID (e.g. TX-101)
        tx_id = f"TX-{101 + len(transactions_data)}"
        
        today_date = date.today()
        due_date = today_date + timedelta(days=days_borrowed)

        new_transaction = {
            "id": tx_id,
            "isbn": isbn,
            "book_title": selected_book.get("title"),
            "member_id": member_id,
            "member_name": selected_member.get("name"),
            "issue_date": today_date.strftime("%Y-%m-%d"),
            "due_date": due_date.strftime("%Y-%m-%d"),
            "return_date": None,
            "status": "Borrowed",
            "fine_amount": 0.0
        }

        # Update available copies & total borrow count
        selected_book["available_copies"] -= 1
        selected_book["borrow_count"] = selected_book.get("borrow_count", 0) + 1

        transactions_data.append(new_transaction)

        write_json_file(BOOKS_FILE, books_data)
        write_json_file(TRANSACTIONS_FILE, transactions_data)

        flash(f"Book '{selected_book['title']}' issued to {selected_member['name']}. Due Date: {due_date}", "success")

    except (BookNotFoundError, InsufficientCopiesError, MemberNotFoundError) as err:
        flash(str(err), "danger")
    except Exception as err:
        flash(f"Issue Failed: {err}", "danger")

    return redirect(url_for("transactions"))


@app.route("/transactions/return/<tx_id>", methods=["POST"])
def return_book(tx_id):
    return_date_input = request.form.get("return_date", get_current_date())

    transactions_data = read_json_file(TRANSACTIONS_FILE)
    books_data = read_json_file(BOOKS_FILE)

    target_tx = None
    for tx in transactions_data:
        if tx.get("id") == tx_id:
            target_tx = tx
            break

    if not target_tx:
        flash("Transaction not found!", "danger")
        return redirect(url_for("transactions"))

    if target_tx.get("status") == "Returned":
        flash("Book has already been returned!", "info")
        return redirect(url_for("transactions"))

    # Calculate fine (₹10 per day overdue)
    days_overdue, fine_amount = calculate_fine(target_tx.get("due_date"), return_date_input)

    target_tx["return_date"] = return_date_input
    target_tx["status"] = "Returned"
    target_tx["fine_amount"] = fine_amount

    # Increase available copy count in book catalog
    isbn = target_tx.get("isbn")
    for b in books_data:
        if b.get("isbn") == isbn:
            b["available_copies"] += 1
            break

    write_json_file(TRANSACTIONS_FILE, transactions_data)
    write_json_file(BOOKS_FILE, books_data)

    if fine_amount > 0:
        flash(f"Book returned! Late by {days_overdue} days. Fine Collected: ₹{fine_amount:.2f}", "warning")
    else:
        flash("Book returned on time! No fine charged.", "success")

    return redirect(url_for("transactions"))


# ---------------------------------------------------------
# ROUTE 5: BOOK RESERVATION SYSTEM (BONUS)
# ---------------------------------------------------------
@app.route("/reservations")
def reservations():
    reservations_data = read_json_file(RESERVATIONS_FILE)
    books_data = read_json_file(BOOKS_FILE)
    members_data = read_json_file(MEMBERS_FILE)
    return render_template("reservations.html", reservations=reservations_data, books=books_data, members=members_data)


@app.route("/reservations/add", methods=["POST"])
def add_reservation():
    isbn = request.form.get("isbn")
    member_id = request.form.get("member_id")

    books_data = read_json_file(BOOKS_FILE)
    members_data = read_json_file(MEMBERS_FILE)
    reservations_data = read_json_file(RESERVATIONS_FILE)

    book = None
    for b in books_data:
        if b.get("isbn") == isbn:
            book = b
            break

    member = None
    for m in members_data:
        if m.get("id") == member_id:
            member = m
            break

    if not book or not member:
        flash("Invalid book or member for reservation!", "danger")
        return redirect(url_for("reservations"))

    res_id = f"RES-{501 + len(reservations_data)}"
    new_res = {
        "id": res_id,
        "isbn": isbn,
        "book_title": book.get("title"),
        "member_id": member_id,
        "member_name": member.get("name"),
        "date": get_current_date(),
        "status": "Pending"
    }

    reservations_data.append(new_res)
    write_json_file(RESERVATIONS_FILE, reservations_data)
    flash("Reservation recorded successfully!", "success")

    return redirect(url_for("reservations"))


# ---------------------------------------------------------
# ROUTE 6: REPORTS & MOST BORROWED BOOKS (BONUS)
# ---------------------------------------------------------
@app.route("/reports")
def reports():
    books_data = read_json_file(BOOKS_FILE)
    transactions_data = read_json_file(TRANSACTIONS_FILE)

    # Sort books by borrow count
    most_borrowed = sorted(books_data, key=lambda b: b.get("borrow_count", 0), reverse=True)

    # Calculate total collected fine
    total_fines_collected = 0.0
    for tx in transactions_data:
        if tx.get("status") == "Returned":
            total_fines_collected += tx.get("fine_amount", 0.0)

    return render_template(
        "reports.html",
        most_borrowed=most_borrowed,
        total_transactions=len(transactions_data),
        total_fines=total_fines_collected
    )


# ---------------------------------------------------------
# ROUTE 7: ADMIN LOGIN SIMULATION (BONUS)
# ---------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = request.form.get("username")
        pwd = request.form.get("password")

        if user == "admin" and pwd == "admin123":
            session["is_admin"] = True
            flash("Logged in as Admin!", "success")
            return redirect(url_for("index"))
        else:
            flash("Invalid admin credentials! (Use: admin / admin123)", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("is_admin", None)
    flash("Logged out of Admin session.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------
# MAIN APPLICATION ENTRY POINT
# ---------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, port=5000)
