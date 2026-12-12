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
