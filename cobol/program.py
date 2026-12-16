#!/usr/bin/env python3
"""Python re-implementation of cobol/src/program.cbl (BOOKFORUM).

Reads one transaction from src/INPUT.DAT and, if the buyer, seller and book
are valid and the seller owns the book, moves the amount between the two
accounts, transfers book ownership and appends a transaction record.

All files are GnuCOBOL ORGANIZATION SEQUENTIAL files: fixed-length records
stored back to back with no line separators.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_PATH = os.path.join(BASE_DIR, "data", "ACCOUNTS.DAT")
BOOKS_PATH = os.path.join(BASE_DIR, "data", "BOOKS.DAT")
TRANSACTIONS_PATH = os.path.join(BASE_DIR, "data", "TRANSACTIONS.DAT")
INPUT_PATH = os.path.join(BASE_DIR, "src", "INPUT.DAT")

ACCOUNT_LEN = 4 + 20 + 10   # ID X(4), NAME X(20), BALANCE 9(10)
BOOK_LEN = 4 + 20 + 4       # ID X(4), TITLE X(20), OWNER X(4)
INPUT_LEN = 4 + 4 + 4 + 10  # BUYER X(4), SELLER X(4), BOOK X(4), AMOUNT 9(10)

MOD10 = 10 ** 10


def read_file(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return b""


def records(data, size):
    """Split raw sequential data into fixed records.

    A short trailing record is padded with spaces (GnuCOBOL returns it with
    status 04, which still counts as a successful read)."""
    out = []
    for off in range(0, len(data), size):
        rec = data[off:off + size]
        if len(rec) < size:
            rec = rec + b" " * (size - len(rec))
        out.append(bytearray(rec))
    return out


def display_to_int(field):
    """Value of an unsigned DISPLAY numeric field (non-digits use low nibble)."""
    value = 0
    for b in field:
        d = b - 0x30 if 0x30 <= b <= 0x39 else (b & 0x0F) % 10
        value = value * 10 + d
    return value


def int_to_display(value, digits=10):
    """Store into an unsigned PIC 9(n): sign dropped, high digits truncated."""
    return str(abs(value) % (10 ** digits)).zfill(digits).encode("ascii")


def main():
    raw = read_file(INPUT_PATH)
    if not raw:
        print("Error: Input file is empty")
        return
    inp = records(raw[:INPUT_LEN], INPUT_LEN)[0]
    buyer = bytes(inp[0:4])
    seller = bytes(inp[4:8])
    book = bytes(inp[8:12])
    # PIC 9(10) -> PIC 9(10)V99: integer part preserved, fraction zero.
    amount = display_to_int(inp[12:22])

    # VALIDATE-USERS-AND-BOOK
    acc_data = read_file(ACCOUNTS_PATH)
    accounts = records(acc_data, ACCOUNT_LEN)
    buyer_found = any(bytes(r[0:4]) == buyer for r in accounts)
    seller_found = any(bytes(r[0:4]) == seller for r in accounts)

    book_data = read_file(BOOKS_PATH)
    books = records(book_data, BOOK_LEN)
    book_found = False
    valid_owner = False
    for r in books:
        if bytes(r[0:4]) == book:
            book_found = True
            if bytes(r[24:28]) == seller:
                valid_owner = True
    print(" ")

    if not (buyer_found and seller_found and book_found and valid_owner):
        print("Transaction failed due to validation errors")
        return

    # PROCESS-TRANSACTION: accounts
    acc_out = bytearray(acc_data)
    for i, r in enumerate(accounts):
        rid = bytes(r[0:4])
        changed = False
        balance = display_to_int(r[24:34])
        if rid == buyer:
            balance = display_to_int(int_to_display(balance - amount))
            changed = True
        if rid == seller:
            balance = display_to_int(int_to_display(balance + amount))
            changed = True
        if changed:
            r[24:34] = int_to_display(balance)
            off = i * ACCOUNT_LEN
            acc_out[off:off + ACCOUNT_LEN] = r
    with open(ACCOUNTS_PATH, "wb") as f:
        f.write(bytes(acc_out))

    # Books: transfer ownership
    book_out = bytearray(book_data)
    for i, r in enumerate(books):
        if bytes(r[0:4]) == book:
            r[24:28] = buyer
            off = i * BOOK_LEN
            book_out[off:off + BOOK_LEN] = r
    with open(BOOKS_PATH, "wb") as f:
        f.write(bytes(book_out))

    # Append transaction: BOOK X(4), AMOUNT 9(10), SELLER X(4), BUYER X(4)
    trans = book + int_to_display(amount) + seller + buyer
    with open(TRANSACTIONS_PATH, "ab") as f:
        f.write(trans)

    print("Transaction completed successfully")


if __name__ == "__main__":
    main()
