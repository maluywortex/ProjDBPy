from getpass import getpass

import database


def main():
    teacher = database.login(input("Teacher username: "), getpass("Password: "))
    result_id = None
    try:
        result_id = database.create_result("GEO01", teacher.username, 10, 7, 120)
        result = next(row for row in database.get_results() if row[6] == result_id)
        assert result[2:6] == ("02:00", "GEO01", 10, 7)

        database.update_result(result_id, 180, 15, 12)
        result = next(row for row in database.get_results() if row[6] == result_id)
        assert result[2:6] == ("03:00", "GEO01", 15, 12)

        database.delete_result(result_id)
        assert all(row[6] != result_id for row in database.get_results())
        result_id = None
        print("Result CRUD verified.")
    finally:
        try:
            if result_id is not None:
                database.delete_result(result_id)
        finally:
            database.logout()


if __name__ == "__main__":
    main()

