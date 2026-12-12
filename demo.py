from datetime import datetime, timezone  # Отсчитываем год от текущего момента в UTC.
import random  # Выбираем сценарии синтетических проверок.
import pandas as pd  # Вычисляем календарную границу в двенадцать месяцев.
from analysis_rules import evaluate  # Согласуем метки синтетических строк с правилами системы.
import storage  # Используем общее хранилище для загрузки локальных маршрутов.

BASE = "http://127.0.0.1:8765"  # Фиксируем адрес сервера, который запускается на том же компьютере.
PATHS = ["success", "server-error", "not-found", "unauthorized",  # Обычный ответ и ошибки статуса.
         "unavailable", "slow", "timeout", "invalid-json"]  # Задержки и нарушение формата.


def presets():  # Формируем новые настройки при каждом вызове.
    routes = [("GET", path) for path in PATHS]  # Для каждого пути поддерживаем чтение.
    routes.append(("POST", "success"))  # На пути успеха есть и отдельная операция POST.
    items = []  # Собираем конфигурации для интерфейса и эксперимента.
    for index, (method, path) in enumerate(routes):  # Различаем сценарии по методу и пути.
        items.append({  # Временный ID служит для запуска без базы.
            "id": index, "name": f"{method} /{path}",  # Различаем операции на одном URL.
            "method": method, "url": f"{BASE}/{path}",  # Собираем полный локальный адрес.
            "expected": 200, "expect_json": True,  # По умолчанию ожидаем успешный JSON.
            "timeout": 0.3 if path == "timeout" else 5,  # Один маршрут должен превысить время ожидания.
            "max_ms": 200 if path == "slow" else 2000,  # Отдельный порог медленного ответа.
            "body": '{"lesson": 1}' if method == "POST" else "",  # Тестовые данные без секретов.
        })
    return items  # Порядок стабилен для повторного исследования.


def load():  # Повторный запуск должен давать тот же список адресов.
    with storage.connect() as db:  # Применяем весь набор за одну транзакцию.
        db.execute("BEGIN IMMEDIATE")  # Сериализуем поиск и вставку при одновременных нажатиях.
        for api in presets():  # Сверяем каждую пару метода и URL с базой.
            row = db.execute("SELECT id FROM apis WHERE method=? AND url=? ORDER BY archived,id LIMIT 1",  # Предпочитаем активный API.
                             (api["method"], api["url"])).fetchone()  # Передаём значения параметрами.
            if row:  # Найденную запись используем повторно.
                db.execute("UPDATE apis SET archived=0 WHERE id=?", (row["id"],))  # Возвращаем API из архива при необходимости.
            else:  # Для нового маршрута нужен постоянный номер.
                storage.add_api(db, api)  # SQLite сама назначит уникальный ID.


def examples():  # Генератор выдаёт строки по одной, не занимая память всем журналом.
    now = datetime.now(timezone.utc)  # Привязываем все даты к единому моменту.
    start = (now - pd.DateOffset(months=12)).to_pydatetime()  # Учитываем реальную длину календарного года.
    step = (now - start) / 10000  # Равномерно распределяем проверки по периоду.
    choices = presets()  # Читаем шаблоны без добавления API в активный список.
    rng = random.Random(17)  # Повторяем распределение для занятий с одинаковыми фильтрами.
    for index in range(10000):  # Получаем ровно десять тысяч синтетических событий.
        api = rng.choice(choices)  # Чередуем маршруты независимо от текущих настроек.
        code = rng.choice([200, 200, 201, 302, 401, 404, 429, 500, 503, None])  # Включаем случай без HTTP-ответа.
        duration = rng.uniform(10, 6800)  # Покрываем и порог свыше пяти секунд.
        error = None  # При наличии ответа сеть считается доступной.
        if code is None:  # Имитируем две разные причины отсутствия статуса.
            error = rng.choice(["Timeout", "Connection Error"])  # Сохраняем выбранный тип сбоя.
        content = b"{" if rng.random() < 0.1 else b"{}"  # В части наблюдений нарушаем формат.
        result = evaluate(api, code, content, duration, error)  # Рассчитываем все признаки для строки.
        result.update(api_id=None, name=api["name"], url=api["url"], method=api["method"])  # Отделяем пример от реальных API.
        result["stamp"] = (now - step * index).isoformat(timespec="microseconds")  # Сдвигаем время к началу периода.
        yield result  # Передаём очередную запись функции вставки.


def generate():  # Повторная генерация заменяет только синтетический набор.
    with storage.connect() as db:  # При ошибке вставки восстанавливаем предыдущее состояние.
        db.execute("DELETE FROM checks WHERE source=?", ("Demo Data",))  # Убираем старые примеры.
        storage.write_checks(db, examples(), "Demo Data")  # Все новые строки получают явную метку.


def clear():  # Очищаем демонстрационные записи по команде пользователя.
    with storage.connect() as db:  # Фиксируем удаление одной транзакцией.
        db.execute("DELETE FROM checks WHERE source=?", ("Demo Data",))  # Реальные наблюдения остаются в журнале.
