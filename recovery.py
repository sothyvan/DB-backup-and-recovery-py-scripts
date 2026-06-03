import subprocess
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from db_config import get_db_config, mysql_auth_args
from db_logger import record_log


@contextmanager
def sql_file_for_restore(input_file):
    """Yield a SQL file path from either a raw .sql file or a .zip backup."""
    input_path = Path(input_file)

    if input_path.suffix.lower() != ".zip":
        yield input_path
        return

    with zipfile.ZipFile(input_path) as backup_zip:
        sql_files = [
            name
            for name in backup_zip.namelist()
            if not name.endswith("/") and Path(name).suffix.lower() == ".sql"
        ]

        if not sql_files:
            raise ValueError(f"No .sql backup file found inside {input_path}.")

        sql_name = sql_files[0]
        with tempfile.TemporaryDirectory() as temp_dir:
            extracted_path = Path(temp_dir) / Path(sql_name).name
            with backup_zip.open(sql_name) as source, extracted_path.open("wb") as target:
                target.write(source.read())

            yield extracted_path


def quote_mysql_identifier(identifier):
    if not identifier:
        raise ValueError("Database name cannot be empty.")

    return f"`{identifier.replace('`', '``')}`"


def dump_defines_database(sql_file):
    """Return True when the dump already contains database selection commands."""
    with open(sql_file, "r", encoding="utf-8", errors="ignore") as infile:
        sample = infile.read(1024 * 256)

    normalized = sample.upper()
    return "CREATE DATABASE" in normalized or "\nUSE " in normalized


def create_database_if_missing(host, user, password, db_name):
    command = [
        "mysql",
        *mysql_auth_args(host, user, password),
        "--execute",
        f"CREATE DATABASE IF NOT EXISTS {quote_mysql_identifier(db_name)}",
    ]

    return subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def restore_database(host, user, password, db_name, input_file):
    print(f"Starting restore from {input_file}...")

    try:
        with sql_file_for_restore(input_file) as sql_file:
            create_result = create_database_if_missing(host, user, password, db_name)
            if create_result.returncode != 0:
                error_message = create_result.stderr.strip()
                print(f"Error: {error_message}")
                record_log(
                    operation="RECOVERY",
                    database_name=db_name,
                    recovery_status="Failed",
                    file_path=input_file,
                    error_message=error_message,
                )
                return

            command = [
                "mysql",
                *mysql_auth_args(host, user, password),
            ]
            if not dump_defines_database(sql_file):
                command.append(db_name)

            with open(sql_file, "rb") as infile:
                result = subprocess.run(
                    command,
                    stdin=infile,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
    except (FileNotFoundError, zipfile.BadZipFile, ValueError) as error:
        error_message = str(error)
        print(f"Error: {error_message}")
        record_log(
            operation="RECOVERY",
            database_name=db_name,
            recovery_status="Failed",
            file_path=input_file,
            error_message=error_message,
        )
        return

    if result.returncode == 0:
        print(f"Restore successful from {input_file}.")
        record_log(
            operation="RECOVERY",
            database_name=db_name,
            recovery_status="Success",
            file_path=input_file,
        )
    else:
        error_message = result.stderr.decode("utf-8", errors="replace")
        print(f"Error: {error_message}")
        record_log(
            operation="RECOVERY",
            database_name=db_name,
            recovery_status="Failed",
            file_path=input_file,
            error_message=error_message,
        )


if __name__ == "__main__":
    config = get_db_config()
    restore_database(
        **config,
        input_file=Path("backups") / f"{config['db_name']}_backup.zip",
    )
