from flask import Flask, render_template, request, redirect, url_for, flash
from decimal import Decimal
import time
from database import get_connection, create_tables

app = Flask(__name__)
app.secret_key = "banking_secret_key"

# Wait for PostgreSQL container to start before creating tables
for _ in range(10):
    try:
        create_tables()
        break
    except Exception:
        time.sleep(2)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["POST"])
def register():
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO customer (full_name, email, phone, address) VALUES (%s, %s, %s, %s) RETURNING customer_id",
            (request.form["name"], request.form["email"], request.form["phone"], request.form["address"])
        )
        cid = cur.fetchone()[0]
        conn.commit()
        flash(f"Customer registered successfully! Customer ID: {cid}", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("index"))

@app.route("/create_account", methods=["POST"])
def create_account():
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO account (customer_id, account_type) VALUES (%s, %s) RETURNING account_number",
            (int(request.form["customer_id"]), request.form["account_type"])
        )
        acc_num = cur.fetchone()[0]
        conn.commit()
        flash(f"Account created! Account Number: {acc_num}", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("index"))

@app.route("/deposit", methods=["POST"])
def deposit():
    acc_num = int(request.form["account_number"])
    amount = Decimal(request.form["amount"])
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT account_id FROM account WHERE account_number = %s AND status = 'Active' FOR UPDATE", (acc_num,))
        res = cur.fetchone()
        if not res:
            flash("Account not found or inactive.", "error")
        else:
            cur.execute("UPDATE account SET balance = balance + %s WHERE account_id = %s", (amount, res[0]))
            cur.execute("INSERT INTO transactions (account_id, transaction_type, amount, description) VALUES (%s, 'Deposit', %s, 'Money deposited')", (res[0], amount))
            conn.commit()
            flash(f"Deposited Rs. {amount} successfully!", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("index"))

@app.route("/withdraw", methods=["POST"])
def withdraw():
    acc_num = int(request.form["account_number"])
    amount = Decimal(request.form["amount"])
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT account_id, balance FROM account WHERE account_number = %s AND status = 'Active' FOR UPDATE", (acc_num,))
        res = cur.fetchone()
        if not res:
            flash("Account not found or inactive.", "error")
        elif res[1] < amount:
            flash("Insufficient balance!", "error")
        else:
            cur.execute("UPDATE account SET balance = balance - %s WHERE account_id = %s", (amount, res[0]))
            cur.execute("INSERT INTO transactions (account_id, transaction_type, amount, description) VALUES (%s, 'Withdrawal', %s, 'Money withdrawn')", (res[0], amount))
            conn.commit()
            flash(f"Withdrew Rs. {amount} successfully!", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("index"))

@app.route("/transfer", methods=["POST"])
def transfer():
    sender = int(request.form["sender"])
    receiver = int(request.form["receiver"])
    amount = Decimal(request.form["amount"])
    if sender == receiver:
        flash("Sender and receiver cannot be the same.", "error")
        return redirect(url_for("index"))
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT account_id, account_number, balance, status FROM account WHERE account_number IN (%s, %s) ORDER BY account_number FOR UPDATE", (sender, receiver))
        accounts = {row[1]: row for row in cur.fetchall()}
        if sender not in accounts or receiver not in accounts:
            flash("Sender or receiver account not found.", "error")
        elif accounts[sender][3] != "Active" or accounts[receiver][3] != "Active":
            flash("Both accounts must be active.", "error")
        elif accounts[sender][2] < amount:
            flash("Insufficient balance!", "error")
        else:
            cur.execute("UPDATE account SET balance = balance - %s WHERE account_id = %s", (amount, accounts[sender][0]))
            cur.execute("UPDATE account SET balance = balance + %s WHERE account_id = %s", (amount, accounts[receiver][0]))
            cur.execute("INSERT INTO transactions (account_id, transaction_type, amount, related_account_number, description) VALUES (%s, 'Transfer Out', %s, %s, 'Money transferred')", (accounts[sender][0], amount, receiver))
            cur.execute("INSERT INTO transactions (account_id, transaction_type, amount, related_account_number, description) VALUES (%s, 'Transfer In', %s, %s, 'Money received')", (accounts[receiver][0], amount, sender))
            conn.commit()
            flash(f"Transferred Rs. {amount} to {receiver}!", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error: {e}", "error")
    finally:
        cur.close()
        conn.close()
    return redirect(url_for("index"))

@app.route("/balance", methods=["POST"])
def balance():
    acc_num = int(request.form["account_number"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.full_name, a.account_number, a.account_type, a.balance, a.status
        FROM account a JOIN customer c ON a.customer_id = c.customer_id
        WHERE a.account_number = %s
    """, (acc_num,))
    res = cur.fetchone()
    cur.close()
    conn.close()
    if not res:
        flash("Account not found.", "error")
        return redirect(url_for("index"))
    return render_template("index.html", balance_info=res)

@app.route("/statement", methods=["POST"])
def statement():
    acc_num = int(request.form["account_number"])
    limit = 5 if request.form.get("mode") == "mini" else None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.transaction_id, t.transaction_type, t.amount, t.related_account_number, t.description, t.created_at
        FROM transactions t JOIN account a ON t.account_id = a.account_id
        WHERE a.account_number = %s
        ORDER BY t.created_at DESC, t.transaction_id DESC LIMIT %s
    """, (acc_num, limit))
    txs = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("index.html", transactions=txs, stmt_title="Mini Statement (Last 5)" if limit else "Complete Transaction History")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
