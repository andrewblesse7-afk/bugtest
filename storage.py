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
