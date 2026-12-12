import reports  # Выполняем поиск средствами SQLite.
from presentation import results_table  # Форматируем найденные записи.
import streamlit as st  # Строим страницу отчётов средствами Streamlit.

st.title("History & Reports")  # Отмечаем раздел просмотра истории.
filters = {}  # Записываем выбор пользователя для всех запросов отчёта.
filters["search"] = st.text_input("Search by API name or URL", key="filter_search")  # Поддерживаем и часть пути.
rows = reports.read(filters)  # Загружаем первую страницу результатов.
if rows:  # Показываем таблицу при наличии совпадений.
    st.dataframe(results_table(rows), hide_index=True)  # Используем общие названия столбцов.
else:  # База пуста или поиск не дал результатов.
    st.info("No matching checks.")  # Сообщаем об отсутствии данных.
