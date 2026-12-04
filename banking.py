from database import get_connection
from decimal import Decimal, InvalidOperation
import psycopg2


def get_amount():

    try:
        amount = Decimal(input("Enter amount: "))

        if not amount.is_finite() or amount <= 0:
            print("Amount must be greater than zero.")
            return None

        if amount != amount.quantize(Decimal("0.01")):
            print("Amount can have a maximum of two decimal places.")
            return None

        return amount

    except InvalidOperation:
        print("Please enter a valid amount.")
        return None


# 1. Register Customer
def register_customer():

    name = input("Enter customer name: ")
    email = input("Enter email: ")
    phone = input("Enter phone: ")
    address = input("Enter address: ")

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            INSERT INTO customer
            (full_name, email, phone, address)
            VALUES (%s, %s, %s, %s)
            RETURNING customer_id
        """, (name, email, phone, address))

        customer_id = cursor.fetchone()[0]

        connection.commit()

        print("Customer registered successfully!")
        print("Customer ID:", customer_id)

    except Exception as e:

        connection.rollback()
        print("Error:", e)

    finally:

        cursor.close()
        connection.close()


# 2. Create Bank Account
def create_account():

    try:
        customer_id = int(input("Enter Customer ID: "))
    except ValueError:
        print("Invalid customer ID.")
        return

    account_type = input("Enter account type (Savings/Current): ").capitalize()

    if account_type not in ("Savings", "Current"):
        print("Invalid account type.")
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            INSERT INTO account (customer_id, account_type)
            VALUES (%s, %s)
            RETURNING account_number
        """, (customer_id, account_type))

        account_number = cursor.fetchone()[0]

        connection.commit()

        print("Bank account created successfully!")
        print("Account Number:", account_number)

    except psycopg2.Error as e:

        connection.rollback()
        print("Error:", e)

    finally:

        cursor.close()
        connection.close()


# 3. Deposit Money
def deposit_money():

    try:
        account_number = int(input("Enter account number: "))
    except ValueError:
        print("Invalid account number.")
        return

    amount = get_amount()

    if amount is None:
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT account_id
            FROM account
            WHERE account_number = %s
              AND status = 'Active'
            FOR UPDATE
        """, (account_number,))

        result = cursor.fetchone()

        if result is None:
            print("Account not found or inactive.")
            return

        account_id = result[0]

        cursor.execute("""
            UPDATE account
            SET balance = balance + %s
            WHERE account_id = %s
        """, (amount, account_id))

        cursor.execute("""
            INSERT INTO transactions
            (account_id, transaction_type, amount, description)
            VALUES (%s, 'Deposit', %s, 'Money deposited')
        """, (account_id, amount))

        connection.commit()

        print("Money deposited successfully!")

    except Exception as e:

        connection.rollback()
        print("Error:", e)

    finally:

        cursor.close()
        connection.close()


# 4. Withdraw Money
def withdraw_money():

    try:
        account_number = int(input("Enter account number: "))
    except ValueError:
        print("Invalid account number.")
        return

    amount = get_amount()

    if amount is None:
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT account_id, balance
            FROM account
            WHERE account_number = %s
              AND status = 'Active'
            FOR UPDATE
        """, (account_number,))

        result = cursor.fetchone()

        if result is None:
            print("Account not found or inactive.")
            return

        account_id, balance = result

        if balance < amount:
            print("Insufficient balance!")
            return

        cursor.execute("""
            UPDATE account
            SET balance = balance - %s
            WHERE account_id = %s
        """, (amount, account_id))

        cursor.execute("""
            INSERT INTO transactions
            (account_id, transaction_type, amount, description)
            VALUES (%s, 'Withdrawal', %s, 'Money withdrawn')
        """, (account_id, amount))

        connection.commit()

        print("Withdrawal successful!")

    except Exception as e:

        connection.rollback()
        print("Error:", e)

    finally:

        cursor.close()
        connection.close()


# 5. Fund Transfer
def transfer_money():

    try:
        sender = int(input("Enter sender account number: "))
        receiver = int(input("Enter receiver account number: "))
    except ValueError:
        print("Invalid account number.")
        return

    if sender == receiver:
        print("Sender and receiver accounts cannot be the same.")
        return

    amount = get_amount()

    if amount is None:
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        # Lock both accounts in consistent order
        cursor.execute("""
            SELECT account_id, account_number, balance, status
            FROM account
            WHERE account_number IN (%s, %s)
            ORDER BY account_number
            FOR UPDATE
        """, (sender, receiver))

        results = cursor.fetchall()

        accounts = {
            row[1]: row for row in results
        }

        if sender not in accounts or receiver not in accounts:
            print("Sender or receiver account not found.")
            return

        sender_data = accounts[sender]
        receiver_data = accounts[receiver]

        if sender_data[3] != "Active" or receiver_data[3] != "Active":
            print("Both accounts must be active.")
            return

        if sender_data[2] < amount:
            print("Insufficient balance!")
            return

        sender_id = sender_data[0]
        receiver_id = receiver_data[0]

        cursor.execute("""
            UPDATE account
            SET balance = balance - %s
            WHERE account_id = %s
        """, (amount, sender_id))

        cursor.execute("""
            UPDATE account
            SET balance = balance + %s
            WHERE account_id = %s
        """, (amount, receiver_id))

        # Sender transaction
        cursor.execute("""
            INSERT INTO transactions
            (account_id, transaction_type, amount,
             related_account_number, description)
            VALUES (%s, 'Transfer Out', %s, %s, 'Money transferred')
        """, (sender_id, amount, receiver))

        # Receiver transaction
        cursor.execute("""
            INSERT INTO transactions
            (account_id, transaction_type, amount,
             related_account_number, description)
            VALUES (%s, 'Transfer In', %s, %s, 'Money received')
        """, (receiver_id, amount, sender))

        connection.commit()

        print("Fund transfer successful!")

    except Exception as e:

        connection.rollback()
        print("Transfer failed:", e)

    finally:

        cursor.close()
        connection.close()


# 6. Check Account Balance
def check_balance():

    try:
        account_number = int(input("Enter account number: "))
    except ValueError:
        print("Invalid account number.")
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT c.full_name,
                   a.account_number,
                   a.account_type,
                   a.balance,
                   a.status
            FROM account a
            JOIN customer c
            ON a.customer_id = c.customer_id
            WHERE a.account_number = %s
        """, (account_number,))

        result = cursor.fetchone()

        if result:
            print("\n----- Account Details -----")
            print("Customer Name:", result[0])
            print("Account Number:", result[1])
            print("Account Type:", result[2])
            print("Balance: Rs.", result[3])
            print("Status:", result[4])
        else:
            print("Account not found.")

    except Exception as e:
        print("Error:", e)

    finally:
        cursor.close()
        connection.close()


# 7. Transaction History and Mini Statement
def show_transactions(limit=None):

    try:
        account_number = int(input("Enter account number: "))
    except ValueError:
        print("Invalid account number.")
        return

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT t.transaction_id,
                   t.transaction_type,
                   t.amount,
                   t.related_account_number,
                   t.description,
                   t.created_at
            FROM transactions t
            JOIN account a
            ON t.account_id = a.account_id
            WHERE a.account_number = %s
            ORDER BY t.created_at DESC, t.transaction_id DESC
            LIMIT %s
        """, (account_number, limit))

        results = cursor.fetchall()

        if not results:
            print("No transactions found.")
            return

        print("\n----- Transaction Statement -----")

        for row in results:
            print("--------------------------------")
            print("Transaction ID:", row[0])
            print("Type:", row[1])
            print("Amount: Rs.", row[2])
            print("Related Account:", row[3])
            print("Description:", row[4])
            print("Date:", row[5])

    except Exception as e:
        print("Error:", e)

    finally:
        cursor.close()
        connection.close()


def transaction_history():
    show_transactions(None)


def mini_statement():
    show_transactions(5)