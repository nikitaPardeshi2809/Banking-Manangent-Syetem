from database import create_tables

from banking import (
    register_customer,
    create_account,
    deposit_money,
    withdraw_money,
    transfer_money,
    check_balance,
    transaction_history,
    mini_statement
)


def main():

    create_tables()

    while True:

        print("\n========== BANKING MANAGEMENT SYSTEM ==========")

        print("1. Register Customer")
        print("2. Create Bank Account")
        print("3. Deposit Money")
        print("4. Withdraw Money")
        print("5. Fund Transfer")
        print("6. Check Account Balance")
        print("7. Transaction History")
        print("8. Mini Statement")
        print("9. Exit")

        choice = input("\nEnter your choice: ")

        if choice == "1":
            register_customer()

        elif choice == "2":
            create_account()

        elif choice == "3":
            deposit_money()

        elif choice == "4":
            withdraw_money()

        elif choice == "5":
            transfer_money()

        elif choice == "6":
            check_balance()

        elif choice == "7":
            transaction_history()

        elif choice == "8":
            mini_statement()

        elif choice == "9":
            print("Thank you for using our Banking System!")
            break

        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()