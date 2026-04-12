import sqlite3

DB_PATH = "launcher.db"

COLUMN_DEFINITIONS = [
    ("email", "TEXT"),
    ("is_active", "INTEGER DEFAULT 1"),
    ("last_login", "TEXT"),
    ("premium", "INTEGER DEFAULT 0"),
    ("created_at", "TEXT")
]


def get_existing_columns(cursor: sqlite3.Cursor) -> set[str]:
    cursor.execute("PRAGMA table_info(users)")
    return {row[1] for row in cursor.fetchall()}


def add_missing_columns(cursor: sqlite3.Cursor, existing_columns: set[str]) -> None:
    for column_name, column_type in COLUMN_DEFINITIONS:
        if column_name in existing_columns:
            print(f"Skipping existing column: {column_name}")
            continue

        try:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {column_name} {column_type}")
            print(f"Added column: {column_name} {column_type}")
        except sqlite3.OperationalError as e:
            print(f"Could not add {column_name}: {e}")


def main() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        try:
            existing_columns = get_existing_columns(cur)
        except sqlite3.OperationalError as exc:
            print(f"Error reading users table schema: {exc}")
            return

        add_missing_columns(cur, existing_columns)
        conn.commit()
        print("DB migration complete!")


if __name__ == "__main__":
    main()
