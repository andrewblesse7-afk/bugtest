import asyncio  # Имитируем задержку, пока сервер обслуживает другие запросы.
from fastapi import FastAPI, Request, Response  # Объявляем маршруты и читаем исходное тело POST.
from analysis_rules import valid_json  # Проверяем формат присланных данных стандартным парсером.

app = FastAPI(title="Local API test server")  # Отдельный сервер для контролируемых проверок.


@app.get("/success")  # Контрольный запрос без ошибок.
async def get_success():  # Сервер вызовет функцию при чтении ресурса.
    return {"ok": True}  # FastAPI сформирует JSON и статус 200.


@app.post("/success")  # Принимаем данные на том же пути методом POST.
async def post_success(request: Request, response: Response):  # Получаем запрос и возможность выбрать статус.
    content = await request.body()  # Ждём тело без блокировки других маршрутов.
    if content and not valid_json(content):  # Разрешаем пустое тело или корректный JSON.
        response.status_code = 400  # Сигнализируем об ошибке входных данных.
        return {"error": "Invalid JSON"}  # Не отражаем содержимое запроса в ответе.
    return {"accepted": True, "bytes": len(content)}  # Подтверждаем приём и размер тела.


@app.get("/server-error", status_code=500)  # Моделируем внутреннюю ошибку приложения.
async def server_error():  # Отдаём предсказуемый сбой без исключения сервера.
    return {"error": "Internal error"}  # Правильный формат изолирует проблему статуса.


@app.get("/not-found", status_code=404)  # Подходит также для проверки ожидаемого 404.
async def missing():  # Воспроизводим отсутствие ресурса.
    return {"error": "Resource missing"}  # Описываем некорректный путь.


@app.get("/unauthorized", status_code=401)  # Воспроизводим отказ в авторизации.
async def unauthorized():  # Реальные пароли для сценария не требуются.
    return {"error": "Authentication required"}  # Проверяем рекомендацию для 401.


@app.get("/unavailable", status_code=503)  # Временная недоступность сервиса.
async def unavailable():  # Воспроизводим контролируемую ошибку группы 5xx.
    return {"error": "Unavailable"}  # Сохраняем корректный JSON.


@app.get("/slow")  # Вызываем превышение порога без тайм-аута.
async def slow():  # Запрос завершается успешным ответом с задержкой.
    await asyncio.sleep(0.5)  # Уступаем управление другим запросам на полсекунды.
    return {"ok": True}  # Единственная ожидаемая проблема связана со временем.


@app.get("/timeout")  # Провоцируем срабатывание короткого лимита клиента.
async def long_wait():  # Демонстрируем ожидание ответа.
    await asyncio.sleep(3)  # Пауза превышает лимит демопроверки.
    return {"ok": True}  # Клиент с большим лимитом всё же получит ответ.


@app.get("/invalid-json")  # Отдаём 200 при ошибке содержимого.
async def truncated():  # Возвращаем ответ напрямую, обходя сериализацию FastAPI.
    return Response('{"value":', media_type="application/json")  # Обрываем документ после ключа.
