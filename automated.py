import schedule
import subprocess
import time
import zipfile
from datetime import datetime
from pathlib import Path
from db_config import get_db_config, mysql_auth_args
from db_logger import record_log


def compress_backup(sql_file):
    """Compress a .sql backup file into a .zip, then delete the original .sql."""
    sql_path = Path(sql_file)
    zip_path = sql_path.with_suffix(".zip")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.write(sql_path, sql_path.name)

    sql_path.unlink()
    print(f"[{datetime.now()}] Compressed backup: {zip_path}")
    return str(zip_path)


def backup_database(host, user, password, db_name, output_file=None):
    """Create a MySQL database backup using mysqldump."""
    backup_dir = Path(__file__).parent / "backups"
    backup_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if output_file is None:
        output_file = backup_dir / f"{db_name}_backup_{timestamp}.sql"

    command = [
        "mysqldump",
        *mysql_auth_args(host, user, password),
        "--databases",
        db_name,
        f"--result-file={output_file}",
    ]

    print(f"[{datetime.now()}] Starting backup...")
    try:
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        error_message = "mysqldump was not found in PATH."
        print(f"[{datetime.now()}] Backup failed: {error_message}")
        record_log(
            operation="BACKUP",
            database_name=db_name,
            backup_status="Failed",
            file_path=output_file,
            error_message=error_message,
        )
        return None

    if result.returncode == 0:
        print(f"[{datetime.now()}] Backup successful: {output_file}")
        try:
            zip_file = compress_backup(output_file)
        except OSError as error:
            error_message = f"Backup created but compression failed: {error}"
            print(f"[{datetime.now()}] {error_message}")
            record_log(
                operation="BACKUP",
                database_name=db_name,
                backup_status="Failed",
                file_path=output_file,
                error_message=error_message,
            )
            return None

        record_log(
            operation="BACKUP",
            database_name=db_name,
            backup_status="Success",
            file_path=zip_file,
        )
        return zip_file

    error = result.stderr.decode("utf-8", errors="replace")
    print(f"[{datetime.now()}] Backup failed: {error}")
    record_log(
        operation="BACKUP",
        database_name=db_name,
        backup_status="Failed",
        file_path=output_file,
        error_message=error,
    )
    return None


def backup_on_first_day(host, user, password, db_name):
    """Run the monthly backup only on the first day of the month."""
    if datetime.now().day == 1:
        return backup_database(host, user, password, db_name)
    return None


def setup_schedule():
    """Setup all backup schedules."""
    db_config = get_db_config()

    schedule.every().day.at("02:00").do(backup_database, **db_config)
    schedule.every().monday.at("03:00").do(backup_database, **db_config)

    # The schedule package has no monthly scheduler, so check daily.
    schedule.every().day.at("04:00").do(backup_on_first_day, **db_config)

    schedule.every(6).hours.do(backup_database, **db_config)
    schedule.every().hour.at(":30").do(backup_database, **db_config)
    schedule.every(10).seconds.do(backup_database, **db_config)
    

if __name__ == "__main__":
    setup_schedule()

    print("Backup Scheduler Started")
    print("Schedule:")
    print("   - Daily at 2:00 AM")
    print("   - Every Monday at 3:00 AM")
    print("   - 1st of month at 4:00 AM")
    print("   - Every 6 hours")
    print("   - Every hour at 30 minutes")
    print("   - Every 10 seconds")
    print("\nPress Ctrl+C to stop\n")

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nBackup Scheduler Stopped")
