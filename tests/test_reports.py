import io  # Читаем экспорт из памяти без временного CSV на диске.
import pandas as pd  # Проверяем результаты экспорта по столбцам.
import demo  # Создаём и очищаем демонстрационный набор.
import reports  # Проверяем выборку через функции страницы отчётов.
import storage  # Используем настоящую схему SQLite.
from analysis_rules import evaluate  # Формируем контрольный результат по правилам приложения.


def test_history(tmp_path, monkeypatch):  # Подменяем путь к базе только на время теста.
    monkeypatch.setenv("MONITOR_DB", str(tmp_path / "report.db"))  # Направляем все запросы во временный файл.
    storage.setup()  # Создаём индексы и таблицы.
    demo.load()  # Загружаем настройки обоих методов.
    demo.load()  # Повторяем операцию, чтобы обнаружить дубликаты.
    assert len(storage.active_apis()) == 9  # Проверяем число уникальных пар.
    api = storage.active_apis()[0]  # Выбираем сохранённый API для контрольной записи.
    row = storage.snapshot(api, evaluate(api, 200, b"{}", 12))  # Создаём результат с известной задержкой.
    storage.record([row])  # Имитируем запись через тот же путь, что при сетевом запуске.
    demo.generate()  # Добавляем синтетическую выборку.
    demo.generate()  # Повторная команда должна заменить предыдущие примеры.
    sample = {"source": "Demo Data"}  # Работаем только с синтетическими строками.
    assert reports.count(sample) == 10000  # Убеждаемся в постоянном размере набора.
    first = reports.read(sample)  # Запрашиваем первую страницу в обратном порядке времени.
    last = reports.read(sample, 500)  # Загружаем последнюю допустимую страницу.
    assert len(first) == len(last) == 20  # Контролируем размер обеих страниц.
    assert not reports.read(sample, 501)  # За пределами выдачи данных нет.
    assert reports.read(sample, oldest=True)[0] == last[-1]  # Сортировка меняет порядок предсказуемо.
    filters = dict(sample, search="/success", status="5xx", issue="Server Error", over=2000,  # Совмещаем пять ограничений.
                   start=last[0]["stamp"], end=first[-1]["stamp"])  # Ограничиваем период с обеих сторон.
    total = reports.count(filters)  # Считаем совпадения напрямую в SQLite.
    assert total > 20  # Экспорт должен выходить за пределы первой страницы.
    data = pd.read_csv(io.BytesIO(reports.export(filters)))  # Читаем точно те байты, которые получает браузер.
    assert len(data) == total and set(data["Source"]) == {"Demo Data"}  # Все строки принадлежат набору.
    assert data["URL"].str.endswith("/success").all()  # Проверяем поиск по маршруту.
    assert data["HTTP Status"].between(500, 599).all()  # Проверяем категорию ответа.
    assert data["Failure Type"].str.contains("Server Error").all()  # Учитываем и составные ошибки.
    assert data["Response Time (ms)"].min() >= 2000  # Выгрузка округляет миллисекунды.
    assert all(point["latency"] > 2000 for point in reports.points(filters, total))  # График учитывает порог.
    assert reports.count(dict(filters, status=404)) == 0  # Несовместимые условия дают пустой результат.
    assert reports.count(dict(sample, status="No HTTP Response")) > 0  # Находим отказы сети с NULL.
    assert len(storage.recent()) == 1  # На Dashboard попадает только контрольная проверка.
    demo.clear()  # Удаляем все синтетические записи.
    assert reports.count({}) == 1 and reports.read({})[0]["ms"] == 12  # Проверяем сохранность контроля.
