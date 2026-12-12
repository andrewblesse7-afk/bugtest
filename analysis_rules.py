import json  # Проверяем формат ответа стандартным парсером Python.

CATEGORIES = {  # Первая цифра статуса определяет его смысл по HTTP.
    1: "Informational",  # Промежуточный ответ сервера.
    2: "Success",  # Сервер успешно обработал запрос.
    3: "Redirection",  # Для продолжения возможен переход на другой адрес.
    4: "Client Error",  # Сервер отклонил запрос клиента.
    5: "Server Error",  # Сервер сообщил о проблеме при обработке.
}


def status_issues(code, expected):  # Сравниваем полученный код с условием конкретного теста.
    if code == expected:  # Даже ожидаемый 404 соответствует условию.
        return []  # По статусу замечаний нет.
    issues = ["Unexpected HTTP Status"]  # Любое несовпадение важно, включая 200 вместо 201.
    group = code // 100  # Отбрасываем две последние цифры для поиска категории.
    if group in (4, 5):  # При отказе дополнительно указываем группу ошибки.
        issues.append(CATEGORIES[group])  # Оставляем обе метки для фильтрации.
    return issues  # Возвращаем все проблемы со статусом.


def invalid_number(value):  # Парсер вызывает функцию для NaN и бесконечности вне кавычек.
    raise json.JSONDecodeError("Invalid number", value, 0)  # Эти значения запрещены стандартом JSON.


def valid_json(content):  # Принимаем исходные байты ответа или текст из формы.
    try:  # Попытка разбора проверяет и структуру, и кодировку.
        json.loads(content, parse_constant=invalid_number)  # Поддерживаем объекты, массивы и одиночные значения.
    except (ValueError, RecursionError):  # Включает JSONDecodeError, ошибку кодировки и слишком глубокую вложенность.
        return False  # Некорректное тело не прерывает другие проверки.
    return True  # Успешный разбор подтверждает формат.


def json_verdict(content, required):  # Настройка API определяет необходимость разбора.
    if not required:  # Текстовые ответы допустимы при отключённой проверке.
        return "Skipped"  # Отличаем пропуск от успешной проверки.
    if valid_json(content):  # Вызываем парсер только для ожидаемого JSON.
        return "Valid"  # Возвращаем результат для таблицы.
    return "Invalid"  # Анализатор добавит отдельную метку ошибки.


def evaluate(api, code, content, milliseconds, error=None):  # Учитываем настройки, данные ответа и возможный сбой сети.
    verdict = "Skipped"  # Без ответа проверять формат нечего.
    if error:  # При сетевой ошибке HTTP-статус отсутствует.
        issues = [error]  # Причину сбоя фиксируем отдельно от медленного ответа.
    else:  # Полученный ответ проверяем по трём независимым критериям.
        issues = status_issues(code, api["expected"])  # Сначала учитываем контракт по статусу.
        verdict = json_verdict(content, api["expect_json"])  # Применяем настройку проверки JSON.
        if verdict == "Invalid":  # При пропуске проверки ошибки формата нет.
            issues.append("Malformed JSON")  # Сохраняем проблему вместе с ошибками статуса.
        if milliseconds > api["max_ms"]:  # Значение ровно на границе ещё допустимо.
            issues.append("Slow Response")  # Медленный ответ возможен даже при правильном коде.
    return {  # Собираем данные для отчёта без тела ответа и заголовков.
        "code": code, "expected": api["expected"],  # Сохраняем оба кода для сравнения.
        "ms": milliseconds, "json_check": verdict,  # Показываем время и проверку формата.
        "issues": issues, "passed": not issues,  # Успех требует отсутствия всех проблем.
    }
