import demo  # Загружаем настройки для локального набора проверок.
from presentation import results_table  # Показываем все поля последнего запуска.
from checker import run_and_save  # Пакет выполняет запросы и записывает снимки в SQLite.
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
            if item:  # При смене URL удаляем токен прежней конфигурации.
                tokens.pop((key, item["url"]), None)  # Исключаем повторное использование секрета.
            tokens[(key, url)] = token  # Сохраняем секрет отдельно от базы.
            st.rerun()  # Обновляем таблицу сразу после сохранения.


def execute(group, confirmed=False):  # Запускаем выбранный набор с явным флагом подтверждения.
    with st.spinner("Checking endpoints…"):  # Показываем ожидание при медленных ответах.
        st.session_state.last_run = run_and_save(group, tokens, confirmed)  # Результат переживает перерисовку страницы.
    st.rerun()  # Закрываем диалог и показываем итог.


@st.dialog("Confirm POST requests")  # Предупреждаем об изменении данных на сервере.
def confirm(group):  # Проверяем согласие на конкретный список операций.
    st.write("These POST requests may change server data. Confirm you have permission to send them.")  # Объясняем риск.
    for api in group:  # Даём проверить каждый адрес.
        if api["method"] == "POST":  # Для просмотра достаточно запросов записи.
            st.text(api["name"] + " • " + api["url"])  # Показываем адрес без заголовков.
    if st.button("Confirm and run"):  # Ожидаем явного действия пользователя.
        execute(group, confirmed=True)  # Разрешаем только данный запуск.


def start(group):  # Общий вход для одиночной и групповой проверки.
    if any(api["method"] == "POST" for api in group):  # Один POST требует согласия на весь запуск.
        confirm(group)  # Даём возможность закрыть диалог без отправки.
    else:  # В группе есть только GET.
        execute(group)  # Запускаем сразу.


add, load, launch = st.columns(3)  # Собираем общие действия над таблицей.
if load.button("Load Demo APIs"):  # Добавляем все маршруты локального сервера.
    demo.load()  # Сохраняем конфигурации до чтения текущего списка.
    st.success("Demo APIs ready. Start FastAPI on port 8765 before testing.")  # Напоминаем о тестовом сервере.
if add.button("Add API", type="primary"):  # Открываем форму создания новой записи.
    editor({})  # Используем исходные настройки.
apis = storage.active_apis()  # Загружаем список для таблицы.
search = st.text_input("Search by API name or URL").strip().casefold()  # Игнорируем регистр в запросе.
matches = {}  # По ID различаем даже одинаковые имена.
for api in apis:  # Просматриваем конфигурации независимо от истории.
    if search in api["name"].casefold() or search in api["url"].casefold():  # Ищем в обоих полях.
        matches[api["id"]] = api  # Сохраняем подходящее описание для выбора.
if matches:  # Строим таблицу только при наличии адресов.
    st.dataframe([{"API Name": a["name"], "Method": a["method"], "URL": a["url"],  # Выводим только открытые поля.
                   "Expected": a["expected"]} for a in matches.values()], hide_index=True)  # Скрываем служебный индекс.
    selected = st.selectbox("Select API", matches.keys(),  # Сохраняем выбор по ID вместо номера строки.
                            format_func=lambda key: f"{matches[key]['name']} (#{key})")  # Показываем имя и уникальный номер.
    current = matches[selected]  # Работаем с выбранной конфигурацией.
    edit, archive, test = st.columns(3)  # Располагаем действия в одной строке.
    if test.button("Test API"):  # Запускаем только выбранный адрес.
        start([current])  # Одиночная проверка также проходит через общий механизм.
    if edit.button("Edit API"):  # Пользователь хочет обновить параметры.
        editor(current)  # Передаём сохранённые значения в форму.
    if archive.button("Archive API", help="Keep existing check history."):  # Объясняем эффект архивации.
        storage.archive(selected)  # Исключаем запись из последующих запусков.
        tokens.pop((selected, current["url"]), None)  # Очищаем токен из памяти сеанса.
        st.rerun()  # Загружаем обновлённый список.
else:  # Список пуст или поиск не дал результатов.
    st.info("No matching APIs." if search else "Add an API to start testing.")  # Подсказываем первое действие.

if launch.button("Test All APIs", disabled=not apis, help="Includes all active APIs, even outside the search."):  # Проверяем весь список.
    start(apis)  # Передаём исходные конфигурации без поискового ограничения.
if st.session_state.get("last_run"):  # Сеанс содержит завершённый запуск.
    st.write("Checks saved:", len(st.session_state.last_run))  # Подтверждаем запись результатов.
    st.dataframe(results_table(st.session_state.last_run), hide_index=True)  # Одна строка на проверенный API.
