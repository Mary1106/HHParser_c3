import json
import os
from typing import Dict, List, Optional, Union

import psycopg2


class DBManager:
    def __init__(self, params: dict) -> None:
        """Инициализация с параметрами подключения"""
        self.params: dict = params
        self.connection = None
        self.cursor = None

    def _connect(self) -> None:
        """Соединение с БД"""
        self.connection = psycopg2.connect(**self.params)
        self.cursor = self.connection.cursor()  # type: ignore

    def _close(self) -> None:
        """Закрытие соединения с БД"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()

    def get_companies_and_vacancies_count(self) -> list | str:
        """Получение списка всех компаний и количества вакансий у каждой компании"""
        try:
            self._connect()
            self.cursor.execute(  # type: ignore
                """
                    SELECT e.employer_name,
                    COUNT(v.vacancy_id) as vacancies_count
                    FROM employers e
                    LEFT JOIN vacancies v ON e.employer_id = v.employer_id
                    GROUP BY e.employer_id, e.employer_name
                    ORDER BY vacancies_count DESC
                """
            )

            result = self.cursor.fetchall()  # type: ignore
            processed_result = []

            for row in result:
                try:
                    # Обработка каждого элемента строки
                    company_name = row[0].encode("utf-8", errors="replace").decode("utf-8")
                    vacancies_count = row[1]
                    processed_result.append({"company": company_name, "vacancies_count": vacancies_count})
                except Exception as e:
                    print(f"Ошибка при обработке строки: {e}")

            for item in processed_result:
                print(f"{item['company']} - вакансий: {item['vacancies_count']:,}")

            return processed_result

        except Exception as e:
            print(f"Ошибка при получении данных: {e}")
            return []

        finally:
            self._close()

    def get_all_vacancies(self, limit: int = 15) -> list:
        """
        Получение списка всех вакансий с указанием названия компании, названия вакансии, зарплаты и ссылки на вакансию.
        Выводит в консоль ограниченное количество строк, полные данные выгружает в json-файл.
        """
        try:
            self._connect()
            self.cursor.execute(  # type: ignore
                """
                SELECT
                    v.vacancy_name AS vacancy,
                    e.employer_name AS company,
                    v.salary_from,
                    v.salary_to,
                    v.url
                FROM vacancies v
                LEFT JOIN employers e ON v.employer_id = e.employer_id
            """
            )

            result = self.cursor.fetchall()  # type: ignore
            processed_result = []
            data_for_json = []

            # Создаем директорию для данных, если её нет
            data_dir = os.path.join("src", "..", "data")
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)

            for idx, row in enumerate(result):
                if limit is not None and idx >= limit:
                    break

                try:
                    vacancy = row[0]
                    company = row[1]
                    salary_from = row[2]
                    salary_to = row[3]
                    url = row[4]

                    # Форматируем строку с учетом наличия зарплаты
                    if salary_from is not None and salary_to is not None:
                        salary_text = f"от {salary_from} до {salary_to}"
                    elif salary_from is not None:
                        salary_text = f"от {salary_from}"
                    elif salary_to is not None:
                        salary_text = f"до {salary_to}"
                    else:
                        salary_text = "не указана"

                    formatted_string = f"{vacancy} в компании {company}, " f"зарплата {salary_text}. " f"Ссылка: {url}"

                    processed_result.append(formatted_string)
                    print(formatted_string)

                    # Собираем данные для JSON
                    data_for_json.append(
                        {
                            "vacancy": vacancy,
                            "company": company,
                            "salary_from": salary_from,
                            "salary_to": salary_to,
                            "url": url,
                        }
                    )

                except Exception as e:
                    print(f"Ошибка при обработке строки: {e}")

            # Сохраняем в JSON
            file_path = os.path.join(data_dir, "all_vacancies.json")
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data_for_json, f, ensure_ascii=False, indent=4)
            print(f"\nПолные данные успешно сохранены в файл: {file_path}")

            return processed_result

        except Exception as e:
            print(f"Ошибка при получении данных: {e}")
            return []

        finally:
            self._close()

    def counting_avg_salary(self) -> Optional[float]:
        """Рассчитывает среднюю зарплату по всем выгруженным вакансиям"""
        try:
            self._connect()

            # Обновленный SQL-запрос с учетом новой логики расчета
            self.cursor.execute(  # type: ignore
                """
                SELECT
                    CASE
                        WHEN salary_from IS NOT NULL AND salary_to IS NOT NULL THEN (salary_from + salary_to) / 2
                        WHEN salary_from IS NOT NULL THEN salary_from
                        WHEN salary_to IS NOT NULL THEN salary_to
                    END AS average_salary
                FROM vacancies
                WHERE (salary_from IS NOT NULL OR salary_to IS NOT NULL)
            """
            )

            # Получаем все строки с рассчитанными средними зарплатами
            rows = self.cursor.fetchall()  # type: ignore

            # Фильтруем None значения и считаем среднее
            salaries = [row[0] for row in rows if row[0] is not None]

            if salaries:
                # Считаем среднее арифметическое
                average: float = sum(salaries) / len(salaries)
                return float(round(average, 2))
            else:
                return None  # Возвращаем None, если данных недостаточно

        except Exception as e:
            print(f"Ошибка при получении средней зарплаты: {e}")
            return None

        finally:
            self._close()

    def get_avg_salary(self) -> None:
        """Вывод средней зарплаты по вакансиям"""

        result = self.counting_avg_salary()
        print(f"\nСредняя зарплата по всем вакансиям: {result}")

    def get_vacancies_with_higher_salary(self, limit: int = 10) -> list:
        """
        Получение списка вакансий, у которых зарплаты выше средней по всем вакансиям.
        Выводит в консоль ограниченное количество строк, полные данные выгружает в json-файл.
        """
        try:
            # Получаем среднюю зарплату через существующий метод
            avg_salary = self.counting_avg_salary()

            if avg_salary is None:
                return []

            self._connect()

            # Формируем путь к папке data
            current_dir = os.path.dirname(os.path.abspath(__file__))
            root_dir = os.path.dirname(current_dir)
            data_dir = os.path.join(root_dir, "data")

            # Получаем вакансии с зарплатой выше средней
            self.cursor.execute(  # type: ignore
                """
                SELECT
                    v.vacancy_name AS vacancy,
                    e.employer_name AS company,
                    v.salary_from,
                    v.salary_to,
                    v.url
                FROM vacancies v
                LEFT JOIN employers e ON v.employer_id = e.employer_id
                WHERE (salary_from + salary_to) / 2 > %s
                AND salary_from IS NOT NULL
                AND salary_to IS NOT NULL
                ORDER BY (salary_from + salary_to) / 2 DESC
            """,
                (avg_salary,),
            )

            result = self.cursor.fetchall()  # type: ignore
            processed_result = []
            data_for_json = []

            # Создаем директорию для данных, если её нет
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)
                print(f"Создана директория: {data_dir}")

            for idx, row in enumerate(result):
                if limit is not None and idx >= limit:
                    break

                try:
                    vacancy = row[0]
                    company = row[1]
                    salary_from = row[2]
                    salary_to = row[3]
                    url = row[4]

                    # Форматируем строку с учетом наличия зарплаты
                    if salary_from is not None and salary_to is not None:
                        salary_text = f"от {salary_from} до {salary_to}"
                    elif salary_from is not None:
                        salary_text = f"от {salary_from}"
                    elif salary_to is not None:
                        salary_text = f"до {salary_to}"
                    else:
                        salary_text = "не указана"

                    formatted_string = f"{vacancy} в компании {company}, " f"зарплата {salary_text}. " f"Ссылка: {url}"

                    processed_result.append(formatted_string)
                    print(formatted_string)

                    # Собираем данные для JSON
                    data_for_json.append(
                        {
                            "vacancy": vacancy,
                            "company": company,
                            "salary_from": salary_from,
                            "salary_to": salary_to,
                            "url": url,
                        }
                    )

                except Exception as e:
                    print(f"Ошибка при обработке строки: {e}")

            # Сохраняем в JSON
            file_path = os.path.join(data_dir, "vacancies_with_higher_salary.json")
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data_for_json, f, ensure_ascii=False, indent=4)
            print(f"\nПолные данные о вакансиях с зарплатой выше средней сохранены в файл: {file_path}")

            return processed_result

        except Exception as e:
            print(f"Ошибка при получении вакансий с зарплатой выше средней: {e}")
            return []

        finally:
            self._close()

    def get_vacancies_with_keyword(
        self, keyword: str, limit: int = 10
    ) -> List[Dict[str, Optional[Union[int, str, float]]]] | str:
        """
        Получает список всех вакансий, в названии которых содержится переданное в метод слово.
        Выводит в консоль ограниченное количество строк, полные данные выгружает в json-файл.
        """
        try:
            self._connect()

            # Формируем путь к папке data
            current_dir = os.path.dirname(os.path.abspath(__file__))
            root_dir = os.path.dirname(current_dir)
            data_dir = os.path.join(root_dir, "data")

            self.cursor.execute(  # type: ignore
                """
            SELECT
                v.vacancy_id,
                v.vacancy_name,
                v.employer_id,
                v.salary_from,
                v.salary_to,
                v.url,
                e.employer_name AS company_name
            FROM vacancies v
            LEFT JOIN employers e ON v.employer_id = e.employer_id
            WHERE v.vacancy_name ILIKE %s
            ORDER BY (COALESCE(v.salary_from, 0) + COALESCE(v.salary_to, 0)) / 2 DESC
            """,
                (f"%{keyword}%",),
            )

            result = self.cursor.fetchall()  # type: ignore
            processed_result: List[Dict[str, Optional[Union[int, str, float]]]] = []
            data_for_json: List[Dict[str, Optional[Union[int, str, float]]]] = []

            # Создаем директорию для данных, если её нет
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)
                print(f"Создана директория: {data_dir}")

            for idx, row in enumerate(result):
                if limit is not None and idx >= limit:
                    break

                try:
                    # Форматируем зарплату
                    salary_from = row[3]
                    salary_to = row[4]

                    if salary_from is not None and salary_to is not None:
                        salary_text = f"от {salary_from} до {salary_to}"
                    elif salary_from is not None:
                        salary_text = f"от {salary_from}"
                    elif salary_to is not None:
                        salary_text = f"до {salary_to}"
                    else:
                        salary_text = "не указана"

                    # Формируем итоговую строку
                    formatted_string = (
                        f"{row[1]} в компании {row[6]}, " f"зарплата {salary_text}. " f"Ссылка: {row[5]}"
                    )

                    print(formatted_string)

                    # Добавляем в результат
                    processed_result.append(
                        {
                            "vacancy_id": row[0],
                            "vacancy_name": row[1],
                            "company_id": row[2],
                            "company_name": row[6],
                            "salary_from": row[3],
                            "salary_to": row[4],
                            "url": row[5],
                            "formatted_info": formatted_string,
                        }
                    )

                    # Собираем данные для JSON
                    data_for_json.append(
                        {
                            "vacancy_id": row[0],
                            "vacancy_name": row[1],
                            "company_id": row[2],
                            "company_name": row[6],
                            "salary_from": row[3],
                            "salary_to": row[4],
                            "url": row[5],
                        }
                    )

                except Exception as e:
                    return f"Ошибка при обработке строки: {e}"

            # Сохраняем в JSON, если флаг установлен
            file_path = os.path.join(data_dir, f"vacancies_with_keyword_{keyword}.json")
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data_for_json, f, ensure_ascii=False, indent=4)
            print(f"\nПолные данные по запросу '{keyword}' сохранены в файл: {file_path}")

        except Exception as e:
            print(f"Ошибка при поиске вакансий по ключевому слову '{keyword}': {e}")

        finally:
            self._close()
