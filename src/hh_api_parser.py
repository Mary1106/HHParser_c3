import logging
from typing import Any, Dict, List

import requests

logging.basicConfig(level=logging.INFO)
logging.getLogger("urllib3").setLevel(logging.WARNING)


class HHAPIParser:
    """Парсер для работы с API HeadHunter"""

    def __init__(self, file_manager: Any) -> None:
        """Инициализация парсера"""
        self.file_manager = file_manager
        self.url: str = "https://api.hh.ru/"
        self.headers: Dict[str, str] = {"User-Agent": "Mozilla/5.0"}
        self.params: Dict[str, Any] = {"per_page": 100, "search_field": "name"}
        self.vacancies: list[dict] = []
        self.logger = logging.getLogger(__name__)

    def get_employers(self, employer_ids: list) -> List[Dict[str, Any]]:
        """Получение данных о работодателях по ID в списке ID"""
        employers = []
        for employer_id in employer_ids:
            url = f"{self.url}employers/{employer_id}"
            try:
                response = requests.get(url, headers=self.headers)
                response.encoding = "utf-8"
                response.raise_for_status()
                employer_data = response.json()
                # Обработка специальных символов
                employer_data = self._clean_data(employer_data)
                print(f'Получены данные о работодателе: {employer_data.get("name")}')
                employers.append(employer_data)
            except requests.exceptions.RequestException as e:
                print(f"Ошибка при получении данных работодателя {employer_id}: {e}")
            except UnicodeDecodeError as e:
                print(f"Ошибка декодирования данных работодателя {employer_id}: {e}")
        return employers

    def get_vacancies(self, employer_ids: list) -> List[Dict[str, Any]]:
        """Получение списка вакансий работодателя по его ID"""
        vacancies = []
        for employer_id in employer_ids:
            page = 0  # первая страница
            pages = 1  # Конечная страница

            while page < pages:
                params = {"employer_id": employer_id, "page": page, "per_page": 100}
                try:
                    response = requests.get(f"{self.url}vacancies", headers=self.headers, params=params)
                    response.encoding = "utf-8"
                    response.raise_for_status()
                    data = response.json()
                    # Обработка специальных символов
                    data["items"] = [self._clean_data(item) for item in data["items"]]
                    vacancies.extend(data["items"])
                    pages = data["pages"]
                    page += 1
                except requests.exceptions.RequestException as e:
                    print(f"Ошибка при получении вакансий работодателя {employer_id}: {e}")
                except UnicodeDecodeError as e:
                    print(f"Ошибка декодирования данных вакансий работодателя {employer_id}: {e}")
        return vacancies

    def _clean_data(self, data: Dict[str, Any]) -> Any:
        """Очистка данных от проблемных символов"""

        if isinstance(data, dict):
            return {k: self._clean_data(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._clean_data(v) for v in data]
        elif isinstance(data, str):
            try:
                return data.encode("utf-8", errors="ignore").decode("utf-8")
            except UnicodeEncodeError:
                return data
        return data
