import argparse  # Требуем подтверждения POST до начала эксперимента.
import asyncio  # Запускаем параллельный вариант в отдельном цикле событий.
import csv  # Загружаем независимую разметку сценариев до запросов.
from pathlib import Path  # Находим файлы относительно расположения скрипта.
from time import perf_counter  # Измеряем длительность полного прохода по сценариям.

import httpx  # Выполняем реальный запрос для базового подхода.
import pandas as pd  # Сохраняем наблюдения и итоговые метрики в CSV.
from checker import batch, check_sync, options  # Используем одинаковые параметры запросов для сравнения.
from demo import presets  # Получаем только настройки локального сервера, без истории.

ROOT = Path(__file__).resolve().parent  # Скрипт можно вызвать и из другой рабочей папки.


def basic(api, confirmed=False):  # Базовое правило считает успешным любой ответ 2xx.
    params = options(api, confirmed, token="")  # Используем то же тело, метод и время ожидания.
    with httpx.Client(trust_env=False) as client:  # Обращаемся напрямую к локальному серверу.
        try:  # Различаем отсутствие ответа и полученный код.
            response = client.request(**params)  # Читаем весь ответ без проверки структуры.
        except httpx.RequestError:  # Причину отсутствия ответа базовый алгоритм не уточняет.
            return {"code": None, "issues": ["No HTTP Response"]}  # Фиксируем только сам факт сбоя.
    code = response.status_code  # Используем единственный признак ответа.
    issues = [] if 200 <= code < 300 else ["HTTP Error"]  # Группа успеха определяется без знания ожиданий.
    return {"code": code, "issues": issues}  # Сохраняем решение для независимой оценки.


def score(truth, results):  # Сравниваем заранее заданные метки с фактическими решениями.
    faulty = detected = exact = false_alarms = 0  # Начинаем подсчёт заново для каждого метода.
    for expected, result in zip(truth, results, strict=True):  # Требуем один ответ для каждого сценария.
        actual = set(result["issues"])  # Порядок перечисления ошибок не влияет на оценку.
        if expected:  # По разметке это проблемный сценарий.
            faulty += 1  # Увеличиваем знаменатель для обнаружения и классификации.
            if actual:  # Любая метка означает обнаружение.
                detected += 1  # Учитываем даже неточную классификацию.
            if actual == expected:  # Для точности должны совпасть все типы ошибок.
                exact += 1  # Учитываем полностью правильный набор.
        elif actual:  # Исправный сценарий ошибочно отмечен проблемным.
            false_alarms += 1  # Регистрируем ложное срабатывание.
    healthy = len(truth) - faulty  # Считаем число контрольных случаев.
    return {  # Доли выражены числами от нуля до единицы.
        "Failure Detection Rate": detected / faulty if faulty else None,  # Доля найденных сбоев.
        "Classification Accuracy": exact / faulty if faulty else None,  # Точные наборы среди всех сбоев.
        "False Positive Rate": false_alarms / healthy if healthy else None,  # Ложные тревоги среди исправных.
    }


def experiment():  # Выполняем все три подхода на одинаковых адресах.
    parser = argparse.ArgumentParser(description="Three passes including POST /success on 127.0.0.1:8765")  # Объясняем объём операций.
    parser.add_argument("--confirm-post", action="store_true", help="Allow local POST requests")  # Согласие задаётся явно.
    if not parser.parse_args().confirm_post:  # До подтверждения никакие запросы не выполняются.
        parser.error("Pass --confirm-post to allow POST /success on the local demo server.")  # Объясняем способ запуска.
    configs = {(a["method"], a["url"].split("/")[-1]): a for a in presets()}  # Различаем методы на одном пути.
    with (ROOT / "scenarios.csv").open(encoding="utf-8", newline="") as file:  # Читаем независимый эталон.
        cases = list(csv.DictReader(file))  # Обращаемся к полям сценария по имени.
    apis, truth = [], []  # Проверяющему коду передаём настройки без правильных ответов.
    for case in cases:  # Сохраняем порядок сопоставления наблюдений.
        config = configs[case["method"], case["path"]]  # Используем только известные маршруты.
        apis.append(dict(config, expected=int(case["expected"])))  # У одного пути могут быть разные ожидания.
        truth.append(set(filter(None, case["problems"].split("|"))))  # Пустая ячейка означает норму.
    if not check_sync(configs["GET", "success"])["passed"]:  # Проверяем доступность сервера вне замера.
        raise SystemExit("Start demo_server:app on 127.0.0.1:8765 first.")  # Не измеряем отказ всего стенда.
    summary, observations = [], []  # Запишем итог и подробные наблюдения отдельно.
    for method in ["Basic", "Full sync", "Full async"]:  # Каждому методу даём свой реальный проход.
        start = perf_counter()  # Начинаем измерение до отправки первого запроса.
        if method == "Basic":  # Проверяем лишь получение ответа и код 2xx.
            results = [basic(api, confirmed=True) for api in apis]  # Запускаем последовательно.
        elif method == "Full sync":  # Применяем все правила в том же порядке.
            results = [check_sync(api, confirmed=True) for api in apis]  # Дожидаемся каждого ответа.
        else:  # Сохраняем правила, меняя способ выполнения.
            results = asyncio.run(batch(apis, confirmed=True))  # Ожидаем группу без записи в базу.
        seconds = perf_counter() - start  # Подсчёт метрик и файловый ввод-вывод исключены из замера.
        summary.append({"Method": method, "Execution Time (s)": seconds, **score(truth, results)})  # Итог подхода.
        for case, result in zip(cases, results):  # Связываем наблюдение с названием сценария.
            observations.append({"Method": method, "Case": case["case"], "Status": result["code"],  # Сохраняем фактический код.
                                 "Detected": "|".join(result["issues"])})  # Записываем только предсказанные метки.
    output = ROOT / "experiment-output"  # Отдельная папка исключена из Git.
    output.mkdir(exist_ok=True)  # Допускаем повторные запуски.
    pd.DataFrame(observations).to_csv(output / "observations.csv", index=False)  # Даём проверить каждый случай.
    metrics = pd.DataFrame(summary)  # Преобразуем сводку в таблицу.
    metrics.to_csv(output / "metrics.csv", index=False)  # Записываем измеренные значения без округления.
    print(metrics.to_string(index=False))  # Отображаем результаты в терминале.


if __name__ == "__main__":  # Импорт функций не должен запускать HTTP-запросы.
    experiment()  # Запускаем исследование только по команде пользователя.
