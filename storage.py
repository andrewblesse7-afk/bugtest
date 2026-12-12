import json  # Массив ошибок кодируем в одном текстовом поле.
from datetime import datetime, timezone  # Датируем проверки по общему времени UTC.
import os  # Переменная окружения позволяет тестам выбрать временный файл.
import sqlite3  # SQLite хранит настройки и результаты между запусками.
from contextlib import contextmanager  # Помогает закрыть подключение даже после ошибки.


@contextmanager  # Позволяем выполнять несколько запросов в одном блоке with.
def connect():  # Открываем отдельное подключение для каждой операции.
    path = os.getenv("MONITOR_DB", "monitor.db")  # По умолчанию база лежит в рабочей папке.
    db = sqlite3.connect(path, timeout=10)  # Даём другой записи время освободить файл.
    db.row_factory = sqlite3.Row  # Обращаемся к полям результата по имени.
    db.execute("PRAGMA foreign_keys = ON")  # Запрещаем ссылки на несуществующие API.
    try:  # Закрываем базу при любом исходе.
        with db:  # При успехе сохраняем изменения, при исключении откатываем их.
            yield db  # Передаём подключение вызывающему коду до конца его блока with.
    finally:  # Этот блок сработает и при исключении.
        db.close()  # Освобождаем файловый ресурс.


def setup():  # Создаём недостающие таблицы при старте приложения.
    with connect() as db:  # Применяем обе команды к одной базе.
        db.execute(  # Настройки конечных точек храним отдельно от наблюдений.
            "CREATE TABLE IF NOT EXISTS apis ("  # Повторный запуск сохраняет данные.
            "id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL, "  # ID различает одноимённые API.
            "method TEXT CHECK(method IN ('GET','POST')), expected INTEGER NOT NULL, "  # Поддерживаем два метода.
            "expect_json INTEGER, timeout REAL, max_ms REAL, body TEXT, "  # Храним условия и тело запроса.
            "created TEXT DEFAULT CURRENT_TIMESTAMP, archived INTEGER DEFAULT 0)"  # Новые записи активны.
        )
        db.execute(  # Журнал содержит снимок настроек на момент проверки.
            "CREATE TABLE IF NOT EXISTS checks ("  # Каждой попытке соответствует одна строка.
            "id INTEGER PRIMARY KEY, api_id INTEGER REFERENCES apis(id), "  # Синтетическая запись может существовать отдельно.
            "name TEXT, url TEXT, method TEXT, stamp TEXT NOT NULL, "  # История сохраняет старые названия и адреса.
            "code INTEGER, expected INTEGER, ms REAL, passed INTEGER, "  # NULL вместо кода означает отсутствие ответа.
            "issues TEXT, advice TEXT, json_check TEXT, "  # Ошибки будут храниться массивом JSON.
            "source TEXT NOT NULL CHECK(source IN ('Real Data','Demo Data')))"  # Источник задаём явно.
        )
        db.execute("CREATE INDEX IF NOT EXISTS timeline ON checks(stamp)")  # Ускоряем выборку периода.
        db.execute("CREATE INDEX IF NOT EXISTS by_code ON checks(code)")  # Быстро находим точный статус и диапазон.
        db.execute("CREATE INDEX IF NOT EXISTS by_source ON checks(source,stamp)")  # Разделяем хронологию по источнику.
        db.execute("CREATE INDEX IF NOT EXISTS last_api ON checks(api_id,source,stamp)")  # Быстро находим последнее состояние.


def add_api(db, api):  # Принимаем подключение, чтобы загрузка нескольких API была атомарной.
    cursor = db.execute(  # Передаём только разрешённые столбцы, токена среди них нет.
        "INSERT INTO apis(name,url,method,expected,expect_json,timeout,max_ms,body) "  # Задаём порядок полей.
        "VALUES(:name,:url,:method,:expected,:expect_json,:timeout,:max_ms,:body)", api  # SQLite берёт значения по ключам.
    )
    return cursor.lastrowid  # ID понадобится для привязки токена в памяти сеанса.


def active_apis():  # Возвращаем доступные для запуска конфигурации.
    with connect() as db:  # Читаем актуальное состояние с диска.
        rows = db.execute("SELECT * FROM apis WHERE archived=0 ORDER BY name,id")  # Исключаем архив из выбора.
        return [dict(row) for row in rows]  # После закрытия базы обычные словари остаются доступны.


def save(api, api_id=None):  # Отсутствие ID означает добавление вместо редактирования.
    with connect() as db:  # Выполняем сохранение одной транзакцией.
        if api_id is None:  # Новому API база назначит номер.
            return add_api(db, api)  # Возвращаем созданный ID форме.
        change = db.execute(  # Обновляем параметры, сохраняя исходную дату создания.
            "UPDATE apis SET name=:name,url=:url,method=:method,expected=:expected, "  # Новый адрес и статус.
            "expect_json=:expect_json,timeout=:timeout,max_ms=:max_ms,body=:body "  # Настройки проверки и POST.
            "WHERE id=:id AND archived=0", dict(api, id=api_id)  # Не восстанавливаем случайно архивную запись.
        )
        if not change.rowcount:  # Другой сеанс мог успеть убрать запись.
            raise ValueError("This API is no longer active.")  # Сообщаем о конфликте форме.
        return api_id  # При редактировании номер сохраняется.


def archive(api_id):  # Скрываем API из активного списка, оставляя историю доступной.
    with connect() as db:  # Дожидаемся фиксации изменения.
        db.execute("UPDATE apis SET archived=1 WHERE id=?", (api_id,))  # Передаём ID отдельным параметром.


def snapshot(api, result):  # Сохраняем адрес на момент проверки, исключая тело и токен.
    return dict(result, api_id=api["id"], name=api["name"],  # Привязываем результат к исходному API.
                url=api["url"], method=api["method"],  # Сохраняем метод даже при будущей правке.
                stamp=datetime.now(timezone.utc).isoformat(timespec="microseconds"))  # Единый формат подходит для сортировки.


def write_checks(db, results, source):  # Группа результатов записывается внутри общей транзакции.
    for result in results:  # Обрабатываем реальные или синтетические наблюдения по одному.
        fields = dict(result, source=source, issues=json.dumps(result["issues"]))  # Превращаем список меток в JSON.
        db.execute(  # Перечисляем поля явно, чтобы исключить секретные данные.
            "INSERT INTO checks(api_id,name,url,method,stamp,code,expected,ms,passed,issues,advice,json_check,source) "
            "VALUES(:api_id,:name,:url,:method,:stamp,:code,:expected,:ms,:passed,:issues,:advice,:json_check,:source)",
            fields  # SQLite безопасно подставляет значения вместо именованных параметров.
        )


def record(results):  # Эту функцию вызываем после реальных HTTP-запросов.
    with connect() as db:  # При ошибке откатываем всю группу.
        write_checks(db, results, "Real Data")  # Источник задаёт программа, а не поля формы.


def recent():  # Выбираем последние проверки активных API для главной страницы.
    with connect() as db:  # Сопоставляем журнал с текущим списком API.
        rows = db.execute(  # Соединение исключает записи без действующего API.
            "SELECT c.* FROM checks c JOIN apis a ON c.api_id=a.id "  # Показываем сохранённый снимок.
            "WHERE c.source='Real Data' AND a.archived=0 "  # Исключаем синтетическую историю.
            "ORDER BY c.stamp DESC,c.id DESC LIMIT 20"  # ID задаёт порядок при одинаковом времени.
        )
        return [dict(row) for row in rows]  # Передаём таблице до двадцати наблюдений.


def latest_per_api():  # Находим ровно одну последнюю реальную проверку на активный API.
    with connect() as db:  # Читаем все состояния одним запросом.
        rows = db.execute(  # LEFT JOIN оставляет строку даже при отсутствии проверок.
            "SELECT c.* FROM apis a LEFT JOIN checks c ON c.id=("  # Подбираем ID нужного снимка.
            "SELECT id FROM checks WHERE api_id=a.id AND source='Real Data' "  # Демоданные исключаем до сортировки.
            "ORDER BY stamp DESC,id DESC LIMIT 1) WHERE a.archived=0"  # Берём последнее наблюдение.
        )
        return [dict(row) for row in rows]  # У непроверенных API поле id снимка пусто.


def active_trend():  # Агрегируем реальные ответы по UTC-дням без выгрузки истории.
    with connect() as db:  # Присоединяем настройки для проверки признака архива.
        rows = db.execute(  # Среднее рассчитывает сама SQLite.
            "SELECT substr(stamp,1,10) AS day, AVG(ms) AS average FROM checks c "  # Выделяем дату ISO.
            "JOIN apis a ON a.id=c.api_id WHERE a.archived=0 AND c.source='Real Data' "  # Ограничиваем активными API.
            "AND code IS NOT NULL GROUP BY day ORDER BY day"  # Исключаем ожидание без ответа.
        )
        return [dict(row) for row in rows]  # По одной точке на день с данными.
