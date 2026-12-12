import streamlit as st  # Создаём веб-интерфейс с общей навигацией.
import storage  # Проверяем наличие локальных таблиц перед открытием страницы.

st.set_page_config(page_title="API Failure Detection and Analysis System", layout="wide")  # Даём таблицам ширину окна.
storage.setup()  # Создаём таблицы при первом запуске приложения.
menu = st.navigation([  # Помещаем три страницы в боковую панель.
    st.Page("pages/dashboard.py", title="Dashboard"),  # Обзор открывается первым.
    st.Page("pages/testing.py", title="API Testing"),  # Здесь запускаем проверки.
    st.Page("pages/history.py", title="History & Reports"),  # Здесь ищем сохранённые результаты.
])
menu.run()  # Выполняем код выбранной пользователем страницы.
