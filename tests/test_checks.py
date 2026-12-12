import httpx  # Имитируем ответы без обращения к внешней сети.
import pytest  # Проверяем исключения и наборы входных данных.
from checker import fetch, interpret  # Используем те же функции, что и при реальной проверке.
from analysis_rules import evaluate  # Передаём известное время для точной проверки порога.

API = dict(url="https://unit.test", method="GET", timeout=1, expected=200, expect_json=True, max_ms=100)  # Задаём условия.


def test_contract():  # Проверяем точное совпадение статусов и необязательный JSON.
    custom = dict(API, expected=404, expect_json=False)  # Разрешаем текстовый ответ 404.
    assert evaluate(custom, 404, b"text", 100)["passed"]  # Граница времени допустима.
    assert not evaluate(dict(API, expected=201), 200, b"{}", 1)["passed"]  # Два кода успеха могут различаться.


def test_multiple_errors():  # Сбой одного критерия не должен скрывать остальные.
    result = evaluate(API, 503, b"{", 101)  # Совмещаем отказ, обрыв JSON и задержку.
    assert result["issues"] == ["Unexpected HTTP Status", "Server Error", "Malformed JSON", "Slow Response"]  # Проверяем все метки.
    assert "availability" in result["advice"] and "performance" in result["advice"]  # Оба совета доступны.


def test_post():  # Проверяем согласие, передачу тела и отсутствие секрета в результатах.
    api = dict(API, method="POST", body='{"x":1}')  # Настраиваем запрос записи.

    def reply(request):  # Получаем запрос через локальный транспорт.
        assert request.method == "POST" and request.content == b'{"x":1}'  # Проверяем отправленные байты.
        assert request.headers["authorization"] == "Bearer sample"  # Заголовок дошёл до обработчика.
        return httpx.Response(200, json={})  # Возвращаем допустимый JSON.

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:  # Исключаем внешние зависимости.
        with pytest.raises(ValueError):  # Требуем запрет до подтверждения.
            fetch(client, api)  # Пробуем отправить запрос без согласия.
        result = interpret(api, *fetch(client, api, True, "sample"))  # Подтверждаем отправку.
        assert result["passed"] and "sample" not in str(result)  # Проверяем безопасность отчёта.


@pytest.mark.parametrize("failure, label", [(httpx.ReadTimeout, "Timeout"), (httpx.ConnectError, "Connection Error")])  # Два вида сетевых сбоев.
def test_network(failure, label):  # Ожидаем свою метку для каждого исключения.
    def fail(request):  # Имитируем обрыв вместо ответа.
        raise failure("offline")  # Воспроизводим конкретный вид сбоя.

    with httpx.Client(transport=httpx.MockTransport(fail)) as client:  # Запускаем изолированный запрос.
        result = interpret(API, *fetch(client, API))  # Получаем итог после обработки исключения.
        assert result["code"] is None and result["issues"] == [label]  # Без ответа статус отсутствует.
