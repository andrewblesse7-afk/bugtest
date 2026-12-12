import asyncio  # Запускаем асинхронный код из обычного теста.
import httpx  # Подменяем сеть управляемым транспортом.
import pytest  # Проверяем отказ без согласия на POST.
from checker import batch  # Тестируем полный пакет запросов.


def test_batch():  # Проверяем лимит, порядок и устойчивость к двум видам сбоя.
    active = peak = 0  # Считаем текущие и максимальные одновременные обращения.

    async def receive(request):  # Имитируем локальный сервер с разными маршрутами.
        nonlocal active, peak  # Все вызовы используют общие счётчики теста.
        active += 1  # Один запрос поступил в обработку.
        peak = max(active, peak)  # Запоминаем наибольшее число открытых запросов.
        try:  # При отмене по тайм-ауту счётчик тоже нужно уменьшить.
            if request.url.path == "/0":  # Первый запрос заведомо медленный.
                await asyncio.sleep(1)  # Даём сработать общему лимиту ожидания.
            await asyncio.sleep(0.01)  # Позволяем остальным задачам занять слоты.
            if request.url.path == "/1":  # Имитируем независимый сбой второго узла.
                raise httpx.ConnectError("offline")  # Проверяем классификацию отказа.
            return httpx.Response(200, json={})  # Остальные обращения успешны.
        finally:  # Освобождаем счётчик даже при отмене.
            active -= 1  # Запрос завершён.

    endpoints = []  # Создаём больше запросов, чем разрешено выполнять одновременно.
    for index in range(9):  # Идентификатор совпадает с номером маршрута.
        endpoints.append(dict(id=index, name=str(index), url=f"https://unit.test/{index}",  # Связываем адрес с ID.
                              method="GET", expected=200, expect_json=True, timeout=0.2, max_ms=500))  # Задаём условия.
    results = asyncio.run(batch(endpoints, transport=httpx.MockTransport(receive)))  # Запускаем без внешней сети.
    assert peak == 5 and active == 0  # Проверяем лимит и завершение всех задач.
    assert results[0]["issues"] == ["Timeout"]  # Первая задача превысила лимит.
    assert results[1]["issues"] == ["Connection Error"]  # Вторая не установила соединение.
    assert sum(row["passed"] for row in results) == 7  # Проверяем независимость остальных ответов.
    endpoints[-1]["method"] = "POST"  # Добавляем запрос, требующий согласия.
    with pytest.raises(ValueError):  # Подтверждение необходимо для всего пакета.
        asyncio.run(batch(endpoints, transport=httpx.MockTransport(receive)))  # Согласие не передано.
