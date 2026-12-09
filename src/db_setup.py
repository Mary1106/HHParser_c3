from typing import Dict, List, Optional, Any

import psycopg2


class DBSetup:
    def __init__(self, params: Dict[str, str]) -> None:
        """Инициализация с параметрами подключения"""
        self.params: Dict[str, str] = params
        self.connection: Optional[Any] = None
        self.cursor: Optional[Any] = None

    def create_database(self, database_name: str) -> None:
        """Создание БД"""
        try:
            # Создаем подключение
            params = self.params.copy()

            self.connection = psycopg2.connect(**params)  # type: ignore
            self.connection.autocommit = True
            self.cursor = self.connection.cursor()

            # Отключаем все активные сессии
            self.cursor.execute(
                """
                        SELECT pg_terminate_backend(pid)
                        FROM pg_stat_activity
                        WHERE datname = %s
                        AND pid <> pg_backend_pid()
                    """,
                (database_name,),
            )

            # Безопасный DROP
            self.cursor.execute(f"DROP DATABASE IF EXISTS {database_name};")

            # Создаем БД
            self.cursor.execute(
                f"""
                CREATE DATABASE {database_name}
                WITH ENCODING = 'UTF8';
                """
            )

            self.connection.autocommit = False
            # Подключаемся к новой БД
            params["dbname"] = database_name
            self.connection = psycopg2.connect(**params)  # type: ignore
            self.cursor = self.connection.cursor()

            # Создаем таблицы
            self._create_employers_table()
            self._create_vacancies_table()

            self.connection.commit()

        except Exception as e:
            print(f"Произошла ошибка при создании БД: {e}")

        finally:
            self.close_connection()

    def _create_employers_table(self) -> None:
        """Создание таблицы для данных о работодателях"""
        self.cursor.execute(  # type: ignore
            """
            CREATE TABLE IF NOT EXISTS employers (
                employer_id SERIAL PRIMARY KEY,
                employer_name TEXT NOT NULL
            )
        """
        )

    def _create_vacancies_table(self) -> None:
        """Создание таблицы для данных о вакансиях"""
        self.cursor.execute(  # type: ignore
            """
            CREATE TABLE IF NOT EXISTS vacancies (
                vacancy_id VARCHAR(100) PRIMARY KEY,
                employer_id INT REFERENCES employers(employer_id),
                vacancy_name TEXT NOT NULL,
                salary_from INTEGER,
                salary_to INTEGER,
                url TEXT
            )
        """
        )

    def save_data_to_database(self, employers: List[Dict], vacancies: List[Dict]) -> None:
        """Сохранение работодателей и вакансий в соответствующие таблицы в БД"""
        try:
            self.connection = psycopg2.connect(**self.params)  # type: ignore
            self.cursor = self.connection.cursor()

            # Сохраняем работодателей
            for employer in employers:
                try:
                    self._save_employer(employer)  # Сохраняем одного работодателя
                except Exception as e:
                    print(f"Ошибка при сохранении работодателя: {e}")

            # Сохраняем вакансии
            for vacancy in vacancies:
                try:
                    self._save_vacancy(vacancy)  # Сохраняем одну вакансию
                except Exception as e:
                    print(f"Ошибка при сохранении вакансии: {e}")

            self.connection.commit()

        except Exception as e:
            print(f"Произошла ошибка при сохранении данных: {e}")

        finally:
            self.close_connection()

    def _save_employer(self, employer: Dict) -> None:
        """Сохранение записи об одном работодателе"""
        try:
            employer_id = employer.get("id")
            employer_name = employer.get("name")

            self.cursor.execute(  # type: ignore
                """
                INSERT INTO employers (employer_id, employer_name)
                VALUES (%s, %s)
                ON CONFLICT (employer_id) DO NOTHING
            """,
                (employer_id, employer_name),
            )

        except Exception as e:
            print(f"Ошибка при сохранении работодателя {employer.get('name')}: {e}")

    def _save_vacancy(self, vacancy: Dict) -> None:
        """Сохранение записи об одной вакансии"""
        try:
            vacancy_id = vacancy.get("id")
            employer_id = vacancy.get("employer", {}).get("id")
            vacancy_name = vacancy.get("name")

            # Валидируем и обрабатываем зарплату
            def validate_salary(value: Any) -> int | float | None:
                if isinstance(value, (int, float)):
                    if value > 0:
                        return value
                    else:
                        return None
                else:
                    return None

            raw_salary_from = (vacancy.get("salary") or {}).get("from", 0)
            raw_salary_to = (vacancy.get("salary") or {}).get("to", 0)

            salary_from = validate_salary(raw_salary_from)
            salary_to = validate_salary(raw_salary_to)

            url = vacancy.get("alternate_url")

            self.cursor.execute(  # type: ignore
                """
                INSERT INTO vacancies (vacancy_id, employer_id, vacancy_name, salary_from, salary_to, url)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (vacancy_id) DO NOTHING
            """,
                (vacancy_id, employer_id, vacancy_name, salary_from, salary_to, url),
            )

        except Exception as e:
            print(f"Ошибка при сохранении вакансии {vacancy.get('name')}: {e}")

    def close_connection(self) -> None:
        """Закрытие соединения с БД"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
