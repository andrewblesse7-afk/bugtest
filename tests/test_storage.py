import sqlite3  # Проверяем ошибку внешнего ключа.
import pytest  # Получаем временный каталог для каждого теста.
import storage  # Используем публичные функции приложения.
from analysis_rules import evaluate  # Формируем результат для записи.


@pytest.fixture  # Создаём чистую базу перед тестом.
def endpoint(tmp_path, monkeypatch):  # Pytest управляет каталогом и окружением.
    monkeypatch.setenv("MONITOR_DB", str(tmp_path / "test.db"))  # Изолируем пользовательскую историю.
    storage.setup()  # Создаём таблицы и индексы как при запуске.
    api = dict(name="Shop", url="https://unit.test/a", method="GET",  # Сохраняем исходный адрес.
               timeout=2, max_ms=100, expect_json=True, expected=200, body="")  # Задаём условия проверки.
    storage.save(api)  # Записываем новый API.
    return storage.active_apis()[0]  # Получаем назначенный базой ID.


def test_snapshot(endpoint):  # Изменения настроек не должны менять старый результат.
    result = evaluate(endpoint, None, b"", 50, "Timeout")  # Имитируем отсутствие ответа.
    storage.record([storage.snapshot(endpoint, result)])  # Фиксируем имя и URL.
    storage.save(dict(endpoint, name="New", url="https://unit.test/b"), endpoint["id"])  # Меняем настройки.
    assert storage.active_apis()[0]["name"] == "New"  # Проверяем обновление.
    assert storage.recent()[0]["name"] == "Shop"  # Проверяем прежнее имя в истории.
    storage.archive(endpoint["id"])  # Скрываем API из списка.
    assert storage.active_apis() == []  # Проверяем архивирование.
    with storage.connect() as db:  # Проверяем строку напрямую после архивирования.
        row = db.execute("SELECT url,code FROM checks").fetchone()  # Извлекаем снимок.
        assert tuple(row) == (endpoint["url"], None)  # Адрес сохранён, статус равен NULL.


def test_batch_rollback(endpoint):  # Ошибка в конце пакета должна отменить предыдущие вставки.
    row = storage.snapshot(endpoint, evaluate(endpoint, 200, b"{}", 10))  # Первая запись допустима.
    with pytest.raises(sqlite3.IntegrityError):  # Ожидаем отказ для неизвестного API.
        storage.record([row, dict(row, api_id=-1)])  # Вторая запись нарушает внешний ключ.
    assert storage.recent() == []  # Проверяем отсутствие частичной записи.
