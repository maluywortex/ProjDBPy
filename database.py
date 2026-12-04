import os

try:
    import mysql.connector
except ImportError:
    mysql = None
else:
    mysql = mysql.connector


def _mysql_connection():
    if mysql is None:
        raise RuntimeError(
            "mysql-connector-python n'est pas installé. "
            "Installe-le avec : pip install mysql-connector-python"
        )

    return mysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
<<<<<<< HEAD
        user=os.getenv("DB_USER", "braintraining_app"),
        password=os.getenv("DB_PASSWORD", "root"),
=======
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
>>>>>>> ad6b4aef294d3bbd41164edfbee547ea0888dba5
        database=os.getenv("DB_NAME", "mydb"),
    )


def save_result(exercice, pseudo, nb_essais, nb_reussites, duree=0):
    pseudo = (pseudo or "Anonyme").strip() or "Anonyme"
    exercice = (exercice or "Inconnu").strip() or "Inconnu"

    duree_secondes = max(0, int(duree))
    minutes, secondes = divmod(duree_secondes, 60)
    duree_texte = f"{minutes:02d}:{secondes:02d}"

    connection = _mysql_connection()
    cursor = None
    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT IGNORE INTO `User` (`username`, `password`, `role_level`)
            VALUES (%s, '', 0)
            """,
            (pseudo,),
        )
        cursor.execute(
            "SELECT `id` FROM `User` WHERE `username` = %s",
            (pseudo,),
        )
        user_row = cursor.fetchone()
        if user_row is None:
            raise RuntimeError(f"Impossible de retrouver l'utilisateur {pseudo!r}.")
        user_id = user_row[0]

        cursor.execute(
            """
            INSERT IGNORE INTO `Exercice` (`name`)
            VALUES (%s)
            """,
            (exercice,),
        )
        cursor.execute(
            "SELECT `id` FROM `Exercice` WHERE `name` = %s",
            (exercice,),
        )
        exercise_row = cursor.fetchone()
        if exercise_row is None:
            raise RuntimeError(f"Impossible de retrouver l'exercice {exercice!r}.")
        exercise_id = exercise_row[0]

        cursor.execute(
            """
            INSERT INTO `Result`
                (`Users_id`, `Exercices_idExercices`, `date_time`,
                 `duration`, `nb_tries`, `nb_win`)
            VALUES (%s, %s, NOW(), %s, %s, %s)
            """,
            (user_id, exercise_id, duree_texte, nb_essais, nb_reussites),
        )
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def _select_all(query, params=()):
    """Exécute un SELECT et renvoie toutes les lignes (liste de tuples)."""
    connection = _mysql_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(query, params)
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_users():
    """Liste des pseudos (pour le filtre « élève »)."""
    rows = _select_all("SELECT `username` FROM `User` ORDER BY `username`")
    return [row[0] for row in rows]


def get_exercises():
    """Liste des noms d'exercices (pour le filtre « exercice »)."""
    rows = _select_all("SELECT `name` FROM `Exercice` ORDER BY `name`")
    return [row[0] for row in rows]


def get_results(pseudo=None, exercice=None, date_debut=None, date_fin=None):
    """
    Renvoie les résultats, triés par date croissante, sous forme de tuples :
        (pseudo, date_time, duration "MM:SS", exercice, nb_tries, nb_win, id)

    Tous les filtres sont facultatifs :
      - pseudo / exercice : texte contenu dans le nom (insensible à la casse)
      - date_debut / date_fin : objets datetime.date, bornes incluses
    """
    query = """
        SELECT u.`username`, r.`date_time`, r.`duration`, e.`name`,
               r.`nb_tries`, r.`nb_win`, r.`id`
        FROM `Result` r
        JOIN `User` u ON u.`id` = r.`Users_id`
        JOIN `Exercice` e ON e.`id` = r.`Exercices_idExercices`
        WHERE 1 = 1
    """
    params = []

    if pseudo:
        query += " AND u.`username` LIKE %s"
        params.append(f"%{pseudo}%")
    if exercice:
        query += " AND e.`name` LIKE %s"
        params.append(f"%{exercice}%")
    if date_debut:
        query += " AND r.`date_time` >= %s"
        params.append(f"{date_debut:%Y-%m-%d} 00:00:00")
    if date_fin:
        # borne incluse : on prend jusqu'à 23:59:59 du jour choisi
        query += " AND r.`date_time` <= %s"
        params.append(f"{date_fin:%Y-%m-%d} 23:59:59")

    query += " ORDER BY r.`date_time`, r.`id`"
    return _select_all(query, tuple(params))


# ---------------------------------------------------------------- CRUD
def _execute(query, params=()):
    """Exécute un INSERT / UPDATE / DELETE, valide la transaction et renvoie le nb de lignes touchées."""
    connection = _mysql_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(query, params)
        connection.commit()
        return cursor.rowcount
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def create_result(exercice, pseudo, nb_essais, nb_reussites, duree=0):
    """CREATE : ajoute un résultat (date = maintenant). Crée aussi l'élève / l'exercice s'ils n'existent pas."""
    return save_result(exercice, pseudo, nb_essais, nb_reussites, duree)


def update_result(result_id, duree, nb_essais, nb_reussites):
    """UPDATE : modifie seulement le temps (en secondes), le nb d'essais total et le nb de réussites."""
    minutes, secondes = divmod(max(0, int(duree)), 60)
    return _execute(
        "UPDATE `Result` SET `duration` = %s, `nb_tries` = %s, `nb_win` = %s WHERE `id` = %s",
        (f"{minutes:02d}:{secondes:02d}", nb_essais, nb_reussites, result_id),
    )


def delete_result(result_id):
    """DELETE : supprime un résultat."""
    return _execute("DELETE FROM `Result` WHERE `id` = %s", (result_id,))