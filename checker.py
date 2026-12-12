from time import perf_counter  # Монотонные часы защищают замер от перевода системного времени.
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
    params["timeout"] = api["timeout"]  # Лимит ожидания сетевой операции задаём в секундах.
    params["follow_redirects"] = False  # Проверяем исходный код перенаправления.
    return params  # Один способ подготовки запроса подойдёт обоим клиентам.


def fetch(client, api, confirmed=False):  # Клиент можно заменить локальным транспортом при проверке.
    params = options(api, confirmed)  # Проверяем разрешение перед отправкой.
    start = perf_counter()  # Запускаем часы после подготовки параметров.
    try:  # Перехватываем сбой только во время отправки.
        response = client.request(**params)  # Читаем тело до завершения замера.
        error = None  # Даже при статусе 500 соединение состоялось.
    except httpx.TimeoutException:  # Тайм-аут входит в RequestError, проверяем его первым.
        response, error = None, "Timeout"  # При превышении лимита код ответа неизвестен.
    except (httpx.RequestError, httpx.InvalidURL):  # Обрабатываем недоступный адрес или разрыв связи.
        response, error = None, "Connection Error"  # Скрываем подробности исключения с адресом.
    elapsed = (perf_counter() - start) * 1000  # Учитываем время ожидания и при сбое.
    return response, elapsed, error  # Отдаём наблюдение для дальнейшего анализа.
