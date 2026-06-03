import getpass
import os
from pathlib import Path


ENV_FILE = Path(__file__).parent / ".env"


def load_env_file(env_file=ENV_FILE):
    """Load simple KEY=VALUE pairs from a local .env file."""
    if not env_file.exists():
        return {}

    values = {}
    with env_file.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")

    return values


def get_setting(name, default="", env_values=None):
    return os.getenv(name) or (env_values or {}).get(name, default)


def get_db_config(prompt_for_password=True):
    """Read database connection settings without hardcoding secrets."""
    env_values = load_env_file()
    password = get_setting("DB_PASSWORD", None, env_values)

    if password is None and prompt_for_password:
        password = getpass.getpass("MySQL password: ")

    return {
        "host": get_setting("DB_HOST", "localhost", env_values),
        "user": get_setting("DB_USER", "root", env_values),
        "password": password or "",
        "db_name": get_setting("DB_NAME", "bank", env_values),
    }


def mysql_auth_args(host, user, password):
    """Build shared MySQL CLI authentication arguments."""
    args = [
        f"--host={host}",
        f"--user={user}",
    ]

    if password:
        args.append(f"--password={password}")

    return args
