import subprocess
import zipfile
from datetime import datetime
from pathlib import Path

from db_config import get_db_config, mysql_auth_args
from db_logger import record_log


def compress_backup(sql_file):
    """Compress a SQL backup file into a ZIP file, then remove the SQL file."""
    sql_path = Path(sql_file)
    zip_path = sql_path.with_suffix(".zip")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.write(sql_path, sql_path.name)

    sql_path.unlink()
    print(f"Backup compressed. File saved as {zip_path}.")
    return str(zip_path)


def backup_database(host, user, password, db_name, output_file):
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        "mysqldump",
        *mysql_auth_args(host, user, password),
        "--databases",
        db_name,
        f"--result-file={output_path}",
    ]

    print(f"[{datetime.now()}] Starting backup for {db_name}...")

    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except FileNotFoundError:
        error_message = "mysqldump was not found in PATH."
        print(f"Error: {error_message}")
        record_log(
            operation="BACKUP",
            database_name=db_name,
            backup_status="Failed",
            file_path=output_path,
            error_message=error_message,
        )
        return None

    if result.returncode == 0:
        print(f"Backup successful. File saved as {output_path}.")
        try:
            zip_file = compress_backup(output_path)
        except OSError as error:
            error_message = f"Backup created but compression failed: {error}"
            print(f"Error: {error_message}")
            record_log(
                operation="BACKUP",
                database_name=db_name,
                backup_status="Failed",
                file_path=output_path,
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

    error_message = result.stderr.strip() or "mysqldump failed without an error message."
    print(f"Error: {error_message}")
    record_log(
        operation="BACKUP",
        database_name=db_name,
        backup_status="Failed",
        file_path=output_path,
        error_message=error_message,
    )
    return None


if __name__ == "__main__":
    config = get_db_config()
    backup_database(
        **config,
        output_file=Path("backups") / f"{config['db_name']}_backup.sql",
    )
