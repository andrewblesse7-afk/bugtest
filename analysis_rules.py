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
        "advice": advise(code, issues),  # Сохраняем советы на момент проверки.
        "issues": issues, "passed": not issues,  # Успех требует отсутствия всех проблем.
    }


BY_CODE = {  # Для распространённых кодов предлагаем конкретное действие.
    400: "Check request parameters.",  # Сервер мог отклонить формат запроса.
    401: "Check access token and authentication.",  # Проверка учётных данных.
    403: "Check permissions.",  # Уточнение прав доступа.
    404: "Verify the endpoint URL.",  # Проверка пути к ресурсу.
    405: "Check the HTTP method.",  # Сверка операции с документацией.
    408: "Review request timeout settings.",  # Лимит ожидания на стороне сервера.
    429: "Check API rate limits.",  # Проверка допустимой частоты запросов.
    500: "Check server logs.",  # Журналы помогают уточнить причину.
    502: "Check gateway configuration.",  # Проверка связи шлюза с приложением.
    503: "Check service availability.",  # Возможна временная недоступность.
    504: "Check gateway timeout settings.",  # Проверка времени ожидания шлюза.
}
BY_GROUP = {  # Используем подсказки для остальных статусов.
    1: "Check the final response.",  # Проверяем завершение обмена.
    2: "Review the expected success code.",  # Коды успеха имеют разные значения.
    3: "Review the redirect destination.",  # Перенаправления требуют проверки адреса.
    4: "Check request details and permissions.",  # Проверяем данные клиента.
    5: "Review server health and logs.",  # Проверяем состояние сервиса.
}
BY_ISSUE = {  # Для независимых от статуса ошибок нужны свои действия.
    "Timeout": "Check server availability and timeout settings.",  # Уточняем причину долгого ожидания.
    "Connection Error": "Check the address and network connection.",  # Проверяем доступность узла.
    "Malformed JSON": "Verify the response format.",  # Сверяем тип и структуру ответа.
    "Slow Response": "Investigate server performance.",  # Проверяем задержки сервиса.
}


def advise(code, issues):  # Собираем рекомендации по всем меткам одного ответа.
    advice = []  # У успешной проверки список останется пустым.
    for issue in issues:  # Одновременно могут потребоваться разные действия.
        if issue == "Unexpected HTTP Status":  # При ожидаемом 404 совет о смене URL не нужен.
            general = BY_GROUP.get(code // 100, "Check the expected HTTP status.")  # Запасной вариант по категории.
            advice.append(BY_CODE.get(code, general))  # Конкретная рекомендация имеет приоритет.
        elif issue in BY_ISSUE:  # Категории 4xx и 5xx уже учтены выше.
            advice.append(BY_ISSUE[issue])  # Добавляем совет по сети, времени или формату.
    return " ".join(advice)  # Объединяем предложения для одной ячейки таблицы.
