import storage  # Загружаем настройки из SQLite между запусками.
from checker import validate  # Проверяем поля до сохранения.
import streamlit as st  # Виджеты страницы управляют списком API.

st.title("API Testing")  # Обозначаем страницу запуска запросов.
st.caption("Only test endpoints you have permission to access.")  # Напоминаем об условиях проверки.
tokens = st.session_state.setdefault("tokens", {})  # Секреты доступны только текущему сеансу.


@st.dialog("Endpoint settings")  # Показываем редактор поверх списка API.
def editor(item):  # Для нового API передаём пустой словарь с настройками по умолчанию.
    with st.form("settings"):  # Отправляем все поля одновременно по нажатию Save API.
        name = st.text_input("API Name", item.get("name", "")).strip()  # Убираем пробелы по краям имени.
        url = st.text_input("API URL", item.get("url", "")).strip()  # Получаем адрес для последующих проверок.
        method = st.selectbox("HTTP Method", ["GET", "POST"], index=int(item.get("method") == "POST"))  # Выбираем метод.
        expected = st.number_input("Expected HTTP Status", 100, 599, item.get("expected", 200))  # Допускаем все категории HTTP.
        expect_json = st.checkbox("Expected JSON Response", bool(item.get("expect_json", True)))  # Включаем проверку формата.
        timeout = st.number_input("Timeout (seconds)", 0.1, 300.0, float(item.get("timeout", 10)))  # Сколько ждать ответа.
        maximum = st.number_input("Maximum Response Time (ms)", 1, 300000, int(item.get("max_ms", 2000)))  # Порог медленного ответа.
        token = st.text_input("Access Token", type="password", help="Session only. Re-enter on edit. HTTPS required.")  # Скрываем ввод.
        body = st.text_area("JSON Body for POST (optional)", item.get("body", "")).strip()  # Принимаем исходный JSON.
        st.caption("Use only non-secret data in saved names, URLs and request bodies.")  # Обозначаем сохраняемые поля.
        if st.form_submit_button("Save API"):  # Записываем только по явной команде.
            api = dict(name=name, url=url, method=method, expected=expected, expect_json=expect_json,  # Условия проверки.
                       timeout=timeout, max_ms=maximum, body=body if method == "POST" else "")  # Исключаем тело у GET.
            try:  # Ошибку ввода показываем прямо в форме.
                validate(api, token)  # Исключаем недопустимые параметры до записи.
                key = storage.save(api, item.get("id"))  # Получаем постоянный идентификатор API.
            except ValueError as error:  # Обрабатываем сообщения проверки полей.
                st.error(str(error))  # Подсказываем, какое поле исправить.
                return  # Оставляем форму открытой.
            tokens[(key, url)] = token  # Сохраняем секрет отдельно от базы.
            st.rerun()  # Обновляем таблицу сразу после сохранения.


if st.button("Add API"):  # Открываем форму создания новой записи.
    editor({})  # Используем исходные настройки.
apis = storage.active_apis()  # Загружаем список для таблицы.
if apis:  # Строим таблицу только при наличии адресов.
    st.dataframe([{"API Name": a["name"], "Method": a["method"], "URL": a["url"],  # Выводим только открытые поля.
                   "Expected": a["expected"]} for a in apis], hide_index=True)  # Скрываем служебный индекс.
else:  # Новая база пока пустая.
    st.info("Add an API to start testing.")  # Подсказываем первое действие.
