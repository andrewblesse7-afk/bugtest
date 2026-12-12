import httpx  # HTTPX выполняет запросы и проверяет сертификаты HTTPS.


def options(api, confirmed):  # Собираем параметры запроса из настроек и согласия на POST.
    method = api["method"]  # Метод определяет, можно ли передавать тело.
    if method not in ("GET", "POST"):  # Ограничиваем набор поддерживаемых операций.
        raise ValueError("Choose GET or POST.")  # Прерываем вызов до обращения к сети.
    if method == "POST" and not confirmed:  # POST может менять состояние сервера.
        raise ValueError("Confirm the POST request first.")  # Требуем явное подтверждение.
    params = {"method": method, "url": api["url"]}  # Передадим именованные аргументы в HTTPX.
    if method == "POST" and api.get("body"):  # Пустое поле оставляет POST без тела.
        params["content"] = api["body"].encode("utf-8")  # Сохраняем исходную запись JSON, включая null.
        params["headers"] = {"Content-Type": "application/json"}  # Сообщаем серверу формат тела.
    return params  # Один способ подготовки запроса подойдёт обоим клиентам.


def fetch(client, api, confirmed=False):  # Клиент можно заменить локальным транспортом при проверке.
    params = options(api, confirmed)  # Проверяем разрешение перед отправкой.
    return client.request(**params)  # Получаем ответ целиком, включая ответы 4xx и 5xx.
