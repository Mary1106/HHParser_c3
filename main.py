import os
from src.db_setup import DBSetup
from src.db_manager import DBManager
from src.hh_api_parser import HHAPIParser
from config import config
import logging


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


def main():
    logger.info(f'Старт')
    employer_ids = [
        '80',
        '4233',
        '2180',
        '49357',
        '15478',
        '2292',
        '136929',
        '3391691',
        '2460946',
        '2880362'
    ]
    params = config()
    database_name = 'hh_vacancies'

    db_setup = DBSetup(params)
    logger.info(f'Создаем БД')

    try:
        db_setup.create_database(database_name)
        logger.info(f'БД {database_name} создана')

        # Обновляем параметры подключения с именем новой БД
        params['dbname'] = database_name
        db_setup.params = params

    except Exception as e:
        logger.error(f'Ошибка при создании БД: {e}')
        return

    logger.info(f'Подключаемся к API hh.ru')
    parser = HHAPIParser(db_setup)

    logger.info(f'Получаем данные о работодателях')
    employer_data = parser.get_employers(employer_ids)

    logger.info(f'Получаем данные о вакансиях')
    vacancy_data = parser.get_vacancies(employer_ids)

    try:
        db_setup.save_data_to_database(employer_data, vacancy_data)
        logger.info(f'Данные сохранены в БД')
    except Exception as e:
        logger.error(f"Ошибка при сохранении данных: {e}")
        logger.debug(f"Проблемные данные: {employer_data}, {vacancy_data}")

    db_manager = DBManager(params)
    logger.info(f'Готовы делать запросы')

    print('\nПосчитали количество размещенных вакансий у работодателей из списка:')
    db_manager.get_companies_and_vacancies_count()
    print('-' * 160)
    print('\nМы вывели 15 из полученных вакансий:')
    db_manager.get_all_vacancies()
    print('-' * 160)
    db_manager.get_avg_salary()
    print('-' * 160)
    print('\nМы вывели 10 вакансий с самыми высокими зарплатами:')
    db_manager.get_vacancies_with_higher_salary()
    print('-' * 160)

    keyword = 'python'
    print(f"Мы вывели 10 вакансий по запросу '{keyword}' и постарались выбрать с высокими зарплатами:")
    db_manager.get_vacancies_with_keyword(keyword)


if __name__ == "__main__":
    main()
    logger.info(f'Программа завершена.')
