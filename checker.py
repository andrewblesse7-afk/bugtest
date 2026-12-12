from urllib.parse import parse_qsl, urlsplit  # Разбираем адрес и проверяем параметры до сохранения.
from analysis_rules import valid_json  # Формат POST проверяем тем же парсером, что и ответы.
import storage  # Снимки результатов связываем с сохранёнными API.
import asyncio  # Планировщик переключается на другие запросы при ожидании сети.
from analysis_rules import evaluate  # Общие правила нужны обоим способам отправки.
from time import perf_counter  # Монотонные часы защищают замер от перевода системного времени.
import httpx  # HTTPX выполняет запросы и проверяет сертификаты HTTPS.


def options(api, confirmed, token):  # Собираем параметры запроса из настроек и согласия на POST.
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
    if token:  # Авторизуем только запросы, для которых ввели токен.
        if not api["url"].lower().startswith("https://") or not token.isascii() or not token.isprintable() or " " in token:  # Защищаем транспорт и формат заголовка.
            raise ValueError("Use HTTPS and a valid bearer token.")  # Секрет в сообщение не включаем.
        headers = params.setdefault("headers", {})  # Сохраняем Content-Type, если передаём JSON.
        headers["Authorization"] = "Bearer " + token  # Помещаем токен только в заголовок запроса.
    return params  # Один способ подготовки запроса подойдёт обоим клиентам.


def fetch(client, api, confirmed=False, token=""):  # Клиент можно заменить локальным транспортом при проверке.
    params = options(api, confirmed, token)  # Проверяем разрешение перед отправкой.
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


def use_environment(url):  # Выбираем настройки клиента для адреса назначения.
    host = httpx.URL(url).host  # HTTPX отделяет имя узла от порта и пути.
    return host not in ("127.0.0.1", "localhost", "::1")  # Локальный сервер доступен напрямую без прокси.


def interpret(api, response, elapsed, error):  # Превращаем ответ HTTPX в данные для общих правил.
    if response is None:  # При обрыве связи нет ни кода, ни тела.
        return evaluate(api, None, b"", elapsed, error)  # Сохраняем длительность ожидания.
    return evaluate(api, response.status_code, response.content, elapsed)  # Проверяем исходные байты.


def check_sync(api, confirmed=False, token=""):  # Последовательная проверка нужна для эксперимента.
    with httpx.Client(trust_env=use_environment(api["url"])) as client:  # Закрываем соединение после запроса.
        observation = fetch(client, api, confirmed, token)  # Измеряем ответ указанного API.
    return interpret(api, *observation)  # Распаковываем ответ, длительность и ошибку.


async def check_one(api, confirmed=False, token="", transport=None):  # Корутина проверяет один API, транспорт можно подменить в тесте.
    params = options(api, confirmed, token)  # Проверяем согласие на POST до сетевой операции.
    start = perf_counter()  # Запасная точка отсчёта для ошибки в адресе.
    try:  # Превращаем сбои сети в обычные результаты для журнала.
        env = use_environment(api["url"])  # Для локальных адресов отключаем системный прокси.
        async with httpx.AsyncClient(trust_env=env, transport=transport) as client:  # Отдельный клиент изолирует cookie.
            start = perf_counter()  # Засекаем время непосредственно перед отправкой.
            async with asyncio.timeout(api["timeout"]):  # Ограничиваем суммарное время чтения ответа.
                response = await client.request(**params)  # Пока сервер отвечает, цикл событий выполняет другие задачи.
            elapsed = (perf_counter() - start) * 1000  # Вычисляем длительность до разбора JSON.
    except (TimeoutError, httpx.TimeoutException):  # Учитываем и общий лимит, и тайм-аут HTTPX.
        return interpret(api, None, (perf_counter() - start) * 1000, "Timeout")  # Отмечаем превышение времени.
    except (httpx.RequestError, httpx.InvalidURL, UnicodeError):  # Один недоступный адрес не мешает остальным.
        return interpret(api, None, (perf_counter() - start) * 1000, "Connection Error")  # Возвращаем безопасную метку.
    return interpret(api, response, elapsed, None)  # Используем общие правила с синхронной версией.


async def batch(apis, tokens=None, confirmed=False, transport=None):  # Принимаем набор API и временные токены сеанса.
    if not confirmed and any(api["method"] == "POST" for api in apis):  # Проверяем весь список до запуска первого запроса.
        raise ValueError("Confirm all POST requests first.")  # Возвращаем управление форме подтверждения.
    tokens = tokens or {}  # По умолчанию работаем без авторизации.
    slots = asyncio.Semaphore(5)  # Разрешаем пяти задачам одновременно пользоваться сетью.

    async def run(api):  # Каждой задаче соответствует один снимок настроек.
        async with slots:  # Ждём свободное место и освобождаем его после завершения.
            token = tokens.get((api["id"], api["url"]), "")  # Привязываем секрет к конкретному адресу.
            result = await check_one(api, confirmed, token, transport)  # Ждём ответ без блокирования остальных задач.
            return storage.snapshot(api, result)  # Запоминаем название и метод при проверке.

    tasks = [run(api) for api in apis]  # Готовим корутины в порядке выбранных API.
    return await asyncio.gather(*tasks)  # Запускаем вместе и собираем результаты в исходном порядке.


def run_and_save(apis, tokens, confirmed=False):  # Точка входа из синхронного интерфейса.
    results = asyncio.run(batch(apis, tokens, confirmed))  # Создаём цикл событий до завершения пакета.
    storage.record(results)  # Одна транзакция сохраняет успехи и ошибки вместе.
    return results  # Показываем пользователю только что записанный пакет.


def validate(api, token):  # Проверяем введённые данные до записи на диск.
    try:  # Перехватываем некорректный адрес без показа исходной строки.
        address = urlsplit(api["url"])  # Разделяем схему, узел и параметры.
        parsed = httpx.URL(api["url"])  # Проверяем совместимость адреса с клиентом.
        port = address.port  # Получение порта проверяет диапазон и числовой формат.
    except (ValueError, httpx.InvalidURL):  # Некорректная запись порта или узла.
        raise ValueError("Check the URL and port.") from None  # Не выводим содержимое запроса.
    if not api["name"] or not parsed.host or parsed.scheme not in ("http", "https") or port == 0:  # Требуем доступный формат.
        raise ValueError("Enter a name and a valid HTTP(S) URL.")  # Помогаем исправить обязательные поля.
    if address.username is not None or address.fragment or "\\" in api["url"]:  # Исключаем встроенные пароли и неоднозначный путь.
        raise ValueError("Remove embedded credentials, backslashes and fragments.")  # Для авторизации есть своё поле.
    for key, value in parse_qsl(address.query):  # Ищем распространённые названия секретов в URL.
        if key.lower().replace("-", "_") in ("key", "api_key", "apikey", "token", "access_token", "password", "signature"):
            raise ValueError("Remove secrets from the URL.")  # Адрес попадает в историю и CSV.
    if token and any(token in api[field] for field in ("name", "url", "body")):  # Блокируем случайную вставку секрета.
        raise ValueError("Use the access token field only.")  # Токен должен остаться в памяти.
    if api["body"] and not valid_json(api["body"]):  # Пустое тело POST допустимо.
        raise ValueError("Check the JSON body.")  # Сохраняем только корректный JSON.
    options(api, True, token)  # Проверяем совместимость заголовков без отправки запроса.
