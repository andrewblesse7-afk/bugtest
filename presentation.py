import json  # Читаем список ошибок, который SQLite хранит как строку.
import pandas as pd  # Подготавливаем общую таблицу для экрана и экспорта.
from analysis_rules import CATEGORIES  # Используем те же названия категорий, что и при анализе.


def labels(row):  # Согласуем представление свежего результата и сохранённой строки.
    issues = row["issues"]  # Получаем все метки одной проверки.
    if isinstance(issues, str):  # В базе список записан в формате JSON.
        return json.loads(issues)  # Восстанавливаем массив меток.
    return issues  # В памяти результат уже содержит список.


def results_table(rows):  # Выбираем только открытые поля для отчёта.
    records = []  # Каждая проверка займёт одну строку.
    for row in rows:  # Преобразуем результаты в удобную для чтения форму.
        code = row["code"]  # Может отсутствовать при сбое сети.
        records.append({  # Порядок ключей задаёт порядок столбцов.
            "Date and Time (UTC)": row["stamp"],  # Даём сравнить время разных запусков.
            "Source": row.get("source", "Real Data"),  # Свежий сетевой запрос всегда реальный.
            "API Name": row["name"], "URL": row["url"],  # Берём снимок, а не текущую конфигурацию.
            "HTTP Method": row["method"],  # Различаем GET и POST одного маршрута.
            "HTTP Status": code, "Expected Status": row["expected"],  # Показываем причину несовпадения.
            "Category": CATEGORIES.get(code // 100, "Unknown") if code else "No HTTP Response",  # Описываем класс ответа.
            "Response Time (ms)": round(row["ms"], 2),  # Округляем только отображаемое значение.
            "JSON Validation": row["json_check"],  # Отмечаем и пропущенные проверки.
            "Test Result": "Passed" if row["passed"] else "Failed",  # Переводим флаг в текст.
            "Failure Type": ", ".join(labels(row)),  # Перечисляем все найденные проблемы.
            "Recommendation": row["advice"],  # Показываем сохранённые действия.
        })
    frame = pd.DataFrame(records)  # Строим таблицу из словарей.
    if records:  # У пустого набора ещё нет столбцов.
        frame["HTTP Status"] = frame["HTTP Status"].astype("Int64")  # Сохраняем пропуски и целые коды.
    return frame  # Этот же формат применим и для CSV.
