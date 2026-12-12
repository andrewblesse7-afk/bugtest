from storage import connect  # Общая база содержит и архивные проверки.


def conditions(filters):  # Строим единый набор SQL-условий для таблицы, графика и экспорта.
    parts = ["1"]  # Без фильтров условие истинно для всех строк.
    args = []  # Значения пользователя передаём отдельно от текста SQL.
    text = filters.get("search", "").strip()  # Пробелы по краям не влияют на поиск.
    if text:  # Пустую строку искать не нужно.
        parts.append("(instr(lower(name), lower(?)) OR instr(lower(url), lower(?)))")  # Ищем подстроку без шаблонов LIKE.
        args.extend([text, text])  # Заполняем оба знака вопроса одной строкой.
    return " WHERE " + " AND ".join(parts), args  # Все дополнительные условия должны выполняться вместе.


def read(filters):  # Загружаем недавние совпадения из журнала.
    clause, args = conditions(filters)  # Получаем безопасные условия поиска.
    with connect() as db:  # Используем снимки даже после архивирования API.
        rows = db.execute("SELECT * FROM checks" + clause + " ORDER BY stamp DESC,id DESC LIMIT 20", args)  # Ограничиваем размер таблицы.
        return [dict(row) for row in rows]  # Возвращаем строки с названиями полей.
