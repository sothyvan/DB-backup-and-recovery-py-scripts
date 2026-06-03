import csv
from datetime import datetime
from pathlib import Path


LOG_FILE = Path(__file__).parent / "database_operations_log.csv"
LOG_COLUMNS = [
    "timestamp",
    "operation",
    "database_name",
    "backup_status",
    "recovery_status",
    "file_path",
    "error_message",
]


def record_log(
    operation,
    database_name,
    backup_status="",
    recovery_status="",
    file_path="",
    error_message="",
):
    """Record backup and recovery activity in a CSV log file."""
    log_exists = LOG_FILE.exists()

    with LOG_FILE.open("a", newline="", encoding="utf-8") as log_file:
        writer = csv.DictWriter(log_file, fieldnames=LOG_COLUMNS)

        if not log_exists:
            writer.writeheader()

        writer.writerow(
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "operation": operation,
                "database_name": database_name,
                "backup_status": backup_status,
                "recovery_status": recovery_status,
                "file_path": str(file_path),
                "error_message": error_message,
            }
        )


if __name__ == "__main__":
    record_log(
        operation="TEST",
        database_name="sample_database",
        backup_status="Success",
        recovery_status="",
        file_path="sample_backup.sql",
        error_message="",
    )
    print(f"Test log written to {LOG_FILE}")
