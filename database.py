import hashlib
import hmac
import os
import secrets
from contextlib import contextmanager
from typing import NamedTuple

try:
    import mysql.connector
except ImportError:
    mysql = None
else:
    mysql = mysql.connector


STUDENT = 1
TEACHER = 2
PASSWORD_ITERATIONS = 600_000
_account_id = None


class Account(NamedTuple):
    id: int
    username: str
    role: int

    @property
    def is_teacher(self):
        return self.role == TEACHER


def _mysql_connection():
    if mysql is None:
        raise RuntimeError(
            "mysql-connector-python is not installed. "
            "Install it with: pip install mysql-connector-python"
        )
    return mysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "braintraining_app"),
        password=os.getenv("DB_PASSWORD", "root"),
        database=os.getenv("DB_NAME", "mydb"),
    )


@contextmanager
def _cursor(write=False):
    connection = _mysql_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        yield cursor
        if write:
            connection.commit()
    except Exception:
        if write:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def _select_all(query, params=()):
    with _cursor() as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()


def _execute(query, params=()):
    with _cursor(write=True) as cursor:
        cursor.execute(query, params)
        return cursor.rowcount


def _username(value):
    value = value.strip()
    if not 1 <= len(value) <= 45:
        raise ValueError("The username must contain 1 to 45 characters.")
    return value


def _hash_password(password):
    if not 8 <= len(password) <= 128:
        raise ValueError("The password must contain 8 to 128 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def _matches_password(password, stored):
    if not stored or len(password) > 128:
        return False
    try:
        algorithm, iterations, salt, expected = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (ValueError, OverflowError):
        return False


def _write_username(query, params):
    try:
        return _execute(query, params)
    except Exception as exc:
        if getattr(exc, "errno", None) == 1062:
            raise ValueError("This username is already in use.") from exc
        raise


def register(username, password):
    """Create a student account. Existing usernames must be managed by a teacher."""
    _write_username(
        "INSERT INTO `User` (`username`, `password`, `role_level`) VALUES (%s, %s, %s)",
        (_username(username), _hash_password(password), STUDENT),
    )


def login(username, password):
    global _account_id
    rows = _select_all(
        "SELECT `id`, `username`, `role_level`, `password` "
        "FROM `User` WHERE `username` = %s",
        (_username(username),),
    )
    if not rows or rows[0][2] not in (STUDENT, TEACHER) or not _matches_password(password, rows[0][3]):
        raise ValueError("Incorrect username or password.")
    account = Account(*rows[0][:3])
    _account_id = account.id
    return account


def logout():
    global _account_id
    _account_id = None


def current_account():
    if _account_id is None:
        return None
    rows = _select_all(
        "SELECT `id`, `username`, `role_level` FROM `User` "
        "WHERE `id` = %s AND `role_level` IN (%s, %s)",
        (_account_id, STUDENT, TEACHER),
    )
    return Account(*rows[0]) if rows else None


def _require_account():
    account = current_account()
    if account is None:
        raise PermissionError("Sign in first.")
    return account


def _require_teacher():
    account = _require_account()
    if not account.is_teacher:
        raise PermissionError("A teacher account is required.")
    return account


def get_users():
    """List usernames for the teacher's result filters."""
    _require_teacher()
    rows = _select_all("SELECT `username` FROM `User` ORDER BY `username`")
    return [row[0] for row in rows]


def get_exercises():
    _require_account()
    rows = _select_all("SELECT `name` FROM `Exercice` ORDER BY `name`")
    return [row[0] for row in rows]


def get_results(pseudo=None, exercice=None, date_debut=None, date_fin=None):
    """Return results in date order, restricted to the signed-in student when applicable."""
    account = _require_account()
    query = """
        SELECT u.`username`, r.`date_time`, r.`duration`, e.`name`,
               r.`nb_tries`, r.`nb_win`, r.`id`
        FROM `Result` r
        JOIN `User` u ON u.`id` = r.`Users_id`
        JOIN `Exercice` e ON e.`id` = r.`Exercices_idExercices`
        WHERE 1 = 1
    """
    params = []
    if not account.is_teacher:
        query += " AND r.`Users_id` = %s"
        params.append(account.id)
    elif pseudo:
        query += " AND u.`username` LIKE %s"
        params.append(f"%{pseudo}%")
    if exercice:
        query += " AND e.`name` LIKE %s"
        params.append(f"%{exercice}%")
    if date_debut:
        query += " AND r.`date_time` >= %s"
        params.append(f"{date_debut:%Y-%m-%d} 00:00:00")
    if date_fin:
        query += " AND r.`date_time` <= %s"
        params.append(f"{date_fin:%Y-%m-%d} 23:59:59")

    query += " ORDER BY r.`date_time`, r.`id`"
    return _select_all(query, tuple(params))


def _result_values(duree, nb_essais, nb_reussites):
    duree, nb_essais, nb_reussites = int(duree), int(nb_essais), int(nb_reussites)
    if duree < 0 or not 0 <= nb_reussites <= nb_essais:
        raise ValueError("Check the duration and number of tries.")
    minutes, secondes = divmod(duree, 60)
    return f"{minutes:02d}:{secondes:02d}", nb_essais, nb_reussites


def _insert_result(user_id, exercice, nb_essais, nb_reussites, duree):
    exercice = exercice.strip()
    if not 1 <= len(exercice) <= 100:
        raise ValueError("The exercise name must contain 1 to 100 characters.")
    values = _result_values(duree, nb_essais, nb_reussites)
    with _cursor(write=True) as cursor:
        cursor.execute("INSERT IGNORE INTO `Exercice` (`name`) VALUES (%s)", (exercice,))
        cursor.execute("SELECT `id` FROM `Exercice` WHERE `name` = %s", (exercice,))
        exercise_id = cursor.fetchone()[0]
        cursor.execute(
            """
            INSERT INTO `Result`
                (`Users_id`, `Exercices_idExercices`, `date_time`, `duration`, `nb_tries`, `nb_win`)
            VALUES (%s, %s, NOW(), %s, %s, %s)
            """,
            (user_id, exercise_id, *values),
        )
        return cursor.lastrowid


def save_result(exercice, nb_essais, nb_reussites, duree=0):
    """Save a played exercise for the signed-in account."""
    return _insert_result(_require_account().id, exercice, nb_essais, nb_reussites, duree)


def create_result(exercice, pseudo, nb_essais, nb_reussites, duree=0):
    _require_teacher()
    rows = _select_all("SELECT `id` FROM `User` WHERE `username` = %s", (_username(pseudo),))
    if not rows:
        raise ValueError("Select an existing username.")
    return _insert_result(rows[0][0], exercice, nb_essais, nb_reussites, duree)


def update_result(result_id, duree, nb_essais, nb_reussites):
    _require_teacher()
    values = _result_values(duree, nb_essais, nb_reussites)
    return _execute(
        "UPDATE `Result` SET `duration` = %s, `nb_tries` = %s, `nb_win` = %s WHERE `id` = %s",
        (*values, result_id),
    )


def delete_result(result_id):
    _require_teacher()
    return _execute("DELETE FROM `Result` WHERE `id` = %s", (result_id,))


def list_managed_users():
    _require_teacher()
    rows = _select_all(
        "SELECT `id`, `username`, `role_level` FROM `User` ORDER BY `username`"
    )
    return [Account(*row) for row in rows]


def create_student(username, password):
    _require_teacher()
    register(username, password)


def update_student(user_id, username, password=""):
    _require_teacher()
    username = _username(username)
    if password:
        return _write_username(
            "UPDATE `User` SET `username` = %s, `password` = %s, `role_level` = %s "
            "WHERE `id` = %s AND `role_level` IN (0, %s)",
            (username, _hash_password(password), STUDENT, user_id, STUDENT),
        )
    return _write_username(
        "UPDATE `User` SET `username` = %s WHERE `id` = %s AND `role_level` = %s",
        (username, user_id, STUDENT),
    )


def promote_student(user_id):
    _require_teacher()
    if not _execute(
        "UPDATE `User` SET `role_level` = %s WHERE `id` = %s AND `role_level` = %s",
        (TEACHER, user_id, STUDENT),
    ):
        raise ValueError("Select an active student account.")


def delete_student(user_id):
    _require_teacher()
    with _cursor(write=True) as cursor:
        cursor.execute(
            "SELECT `id` FROM `User` WHERE `id` = %s AND `role_level` IN (0, %s) FOR UPDATE",
            (user_id, STUDENT),
        )
        if cursor.fetchone() is None:
            raise ValueError("Select a student account or a legacy username.")
        cursor.execute("DELETE FROM `Result` WHERE `Users_id` = %s", (user_id,))
        cursor.execute("DELETE FROM `User` WHERE `id` = %s", (user_id,))

