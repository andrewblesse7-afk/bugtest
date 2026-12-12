from presentation import results_table  # Экспорт использует названия и формат столбцов интерфейса.
from storage import connect  # Общая база содержит и архивные проверки.


def conditions(filters):  # Строим единый набор SQL-условий для таблицы, графика и экспорта.
    parts = ["1"]  # Без фильтров условие истинно для всех строк.
    args = []  # Значения пользователя передаём отдельно от текста SQL.
    text = filters.get("search", "").strip()  # Пробелы по краям не влияют на поиск.
    if text:  # Пустую строку искать не нужно.
        parts.append("(instr(lower(name), lower(?)) OR instr(lower(url), lower(?)))")  # Ищем подстроку без шаблонов LIKE.
        args.extend([text, text])  # Заполняем оба знака вопроса одной строкой.
    if filters.get("start"):  # Выбран период с нижней границей.
        parts.append("stamp >= ?")  # Включаем начало диапазона.
        args.append(filters["start"])  # Передаём время UTC в формате базы.
    if filters.get("end"):  # Учитываем и верхнюю границу при её наличии.
        parts.append("stamp < ?")  # Исключаем полночь следующего дня.
        args.append(filters["end"])  # Конец диапазона также параметризован.
    status = filters.get("status", "All")  # Допускаем точный код, категорию и отсутствие ответа.
    if status == "No HTTP Response":  # При сетевой ошибке значение отсутствует.
        parts.append("code IS NULL")  # NULL проверяем специальным оператором SQL.
    elif str(status).endswith("xx"):  # Категория охватывает сто кодов.
        lower = int(status[0]) * 100  # Для 4xx получаем 400.
        parts.append("code BETWEEN ? AND ?")  # Обе границы входят в диапазон.
        args.extend([lower, lower + 99])  # Например, от 400 до 499.
    elif status != "All":  # Остался режим точного сравнения.
        parts.append("code = ?")  # Ищем только выбранный код.
        args.append(int(status))  # Передаём числовой статус.
    if filters.get("issue", "All") != "All":  # В записи может быть сразу несколько ошибок.
        parts.append("EXISTS (SELECT 1 FROM json_each(issues) WHERE value = ?)")  # Сравниваем целую метку из массива.
        args.append(filters["issue"])  # Подставляем выбранную причину.
    if filters.get("over") is not None:  # Значение None означает любой интервал.
        parts.append("ms > ?")  # Учитываем только строгое превышение.
        args.append(filters["over"])  # Порог уже задан в миллисекундах.
    if filters.get("source", "All") != "All":  # Можно просмотреть один источник или оба.
        parts.append("source = ?")  # Условие применяется и к графику, и к экспорту.
        args.append(filters["source"])  # Передаём выбранную метку отдельно.
    return " WHERE " + " AND ".join(parts), args  # Все дополнительные условия должны выполняться вместе.


def count(filters):  # Считаем все совпадения без загрузки строк в Python.
    clause, args = conditions(filters)  # Используем тот же фильтр, что и у таблицы.
    with connect() as db:  # Получаем единственное число из SQLite.
        return db.execute("SELECT COUNT(*) FROM checks" + clause, args).fetchone()[0]  # Берём первый столбец.


def read(filters, page=1, oldest=False):  # Нумеруем страницы с единицы.
    clause, args = conditions(filters)  # Готовим параметры для выбранных условий.
    order = "ASC" if oldest else "DESC"  # Для SQL выбираем из двух фиксированных вариантов.
    query = "SELECT * FROM checks" + clause + f" ORDER BY stamp {order}, id {order}"  # ID устраняет неоднозначность дат.
    if page is not None:  # Для CSV запрашиваем всю выборку без разбиения.
        query += " LIMIT 20 OFFSET ?"  # Загружаем до двадцати совпадений после пропуска.
        args.append((page - 1) * 20)  # Для второй страницы пропускаем первые двадцать записей.
    with connect() as db:  # Выполняем выборку только текущей страницы.
        return [dict(row) for row in db.execute(query, args)]  # Возвращаем данные для таблицы.


def export(filters, oldest=False):  # Формируем файл только при явном запросе пользователя.
    data = results_table(read(filters, None, oldest))  # Передаём None вместо номера страницы для полного экспорта.
    for column in ["API Name", "URL"]:  # Эти значения поступают от пользователя.
        for index, value in data[column].items():  # Проверяем каждую ячейку с внешним текстом.
            if value.lstrip().startswith(("=", "+", "-", "@")):  # Табличный редактор может выполнить формулу.
                data.at[index, column] = "'" + value  # Принудительно указываем текстовый формат.
    return data.to_csv(index=False).encode("utf-8-sig")  # Сохраняем кириллицу и исключаем индекс Pandas.


def points(filters, total):  # Выбираем детализацию по количеству совпадений.
    clause, args = conditions(filters)  # Сохраняем все ограничения отчёта.
    clause += " AND code IS NOT NULL"  # При тайм-ауте ответа для графика нет.
    if total > 200:  # Большую историю группируем по дням.
        query = "SELECT substr(stamp,1,10) AS moment, AVG(ms) AS latency FROM checks"  # Среднее за день.
        query += clause + " GROUP BY moment ORDER BY moment"  # Вычисляем после фильтрации.
    else:  # Для небольшого набора сохраняем каждую точку.
        query = "SELECT stamp AS moment, ms AS latency FROM checks" + clause + " ORDER BY stamp,id"  # Сортируем по времени.
    with connect() as db:  # Загружаем только оси графика.
        return [dict(row) for row in db.execute(query, args)]  # Передаём список точек в Plotly.
