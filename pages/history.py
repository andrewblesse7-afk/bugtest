import demo  # Управляем примерами независимо от реальных запросов.
import plotly.express as px  # Строим график по отфильтрованным точкам.
from datetime import datetime, time, timedelta, timezone  # Границы интервалов считаем в UTC.
import pandas as pd  # Календарное смещение учитывает високосные годы.
import reports  # Выполняем поиск средствами SQLite.
from presentation import results_table  # Форматируем найденные записи.
import streamlit as st  # Строим страницу отчётов средствами Streamlit.


def reset():  # Очищаем только состояние отчёта, сохраняя секреты в памяти сеанса.
    for key in list(st.session_state):  # Копируем ключи перед удалением.
        if key.startswith("filter_"):  # Выбираем только поля отчёта.
            del st.session_state[key]  # Возвращаем виджет к исходному значению.



st.title("History & Reports")  # Отмечаем раздел просмотра истории.
generate, clear, reset_column = st.columns(3)  # Группируем действия с демонстрационной историей.
if generate.button("Generate Demo History"):  # Пользователь запросил годовую выборку.
    demo.generate()  # Создаём набор без обращений к серверу.
    reset()  # Убираем прошлые ограничения для показа всех примеров.
    st.session_state.filter_source = "Demo Data"  # Сразу открываем созданную выборку.
    st.success("Generated 10,000 synthetic checks.")  # Подтверждаем размер после завершения записи.
if clear.button("Clear Demo Data"):  # Удаляем только сгенерированные строки.
    demo.clear()  # Отбор по источнику выполняется внутри транзакции.
    reset()  # Возвращаемся к оставшимся данным.
    st.success("Demo history cleared.")  # Подтверждаем завершение очистки.
reset_column.button("Reset Filters", on_click=reset)  # Сбрасываем поля перед следующим обновлением.
left, center, right = st.columns(3)  # Распределяем семь полей по компактным группам.
filters = {}  # Записываем выбор пользователя для всех запросов отчёта.
filters["source"] = left.selectbox("Data Source", ["All", "Real Data", "Demo Data"], key="filter_source")  # Различаем реальные проверки и примеры.
filters["search"] = st.text_input("Search by API name or URL", key="filter_search")  # Поддерживаем и часть пути.
periods = ["All Time", "Last 24 Hours", "Last 7 Days", "Last 30 Days", "Last 12 Months", "Custom Date Range"]  # Доступные интервалы.
period = center.selectbox("Date Range", periods, key="filter_period")  # Выбираем период отчёта.
now = datetime.now(timezone.utc)  # Используем общее время для всех границ.
days = {"Last 24 Hours": 1, "Last 7 Days": 7, "Last 30 Days": 30}  # Переводим короткие интервалы в дни.
if period in days:  # Скользящее окно сохраняет точное время суток.
    filters["start"] = (now - timedelta(days=days[period])).isoformat()  # Отсчитываем интервал от текущего момента.
elif period == "Last 12 Months":  # Длина календарного года может различаться.
    filters["start"] = (now - pd.DateOffset(months=12)).isoformat()  # Берём тот же месяц прошлого года.
elif period == "Custom Date Range":  # Обе выбранные даты должны войти полностью.
    dates = center.date_input("Dates (UTC)", (now.date(), now.date()), key="filter_dates")  # Ожидаем две даты.
    if len(dates) != 2:  # Пользователь ещё выбирает конец.
        st.info("Select both dates.")  # Поясняем недостающий ввод.
        st.stop()  # Откладываем запрос до готовности диапазона.
    filters["start"] = datetime.combine(dates[0], time.min, timezone.utc).isoformat()  # Начало первого дня.
    next_day = dates[1] + timedelta(days=1)  # Находим день за последним выбранным.
    filters["end"] = datetime.combine(next_day, time.min, timezone.utc).isoformat()  # Исключающая верхняя граница.
codes = ["All", "1xx", "2xx", "3xx", "4xx", "5xx", "Specific code", "No HTTP Response"]  # Режимы отбора.
status = right.selectbox("HTTP Status", codes, key="filter_status")  # Выбираем категорию или конкретный код.
if status == "Specific code":  # Для точного поиска нужен номер.
    status = right.number_input("HTTP code", 100, 599, 200, key="filter_code")  # Ограничиваем допустимым диапазоном.
filters["status"] = status  # Передаём выбранное условие SQL-запросу.
issues = ["All", "Unexpected HTTP Status", "Client Error", "Server Error",  # Сначала перечисляем статусные ошибки.
          "Timeout", "Connection Error", "Malformed JSON", "Slow Response"]  # Добавляем сетевые и содержательные проблемы.
filters["issue"] = left.selectbox("Failure Type", issues, key="filter_issue")  # Выбираем одну метку из набора.
filters["over"] = center.selectbox("Response Time", [None, 500, 1000, 2000, 5000], key="filter_over",  # Храним число для SQL.
                               format_func=lambda value: f"Over {value} ms" if value else "All")  # Подписываем порог для пользователя.
sort = right.selectbox("Sort by date", ["Newest first", "Oldest first"], key="filter_sort")  # Определяем направление.
oldest = sort == "Oldest first"  # Превращаем текст в логический параметр.
selection = (filters["source"], filters["search"], period, filters.get("end"), status, filters["issue"], filters["over"], sort)  # Запоминаем выбор.
if period == "Custom Date Range":  # Изменение только начальной даты тоже сбрасывает страницу.
    selection += (filters["start"],)  # У скользящих диапазонов начало меняется каждую секунду.
if selection != st.session_state.get("filter_selection"):  # После смены условий возвращаемся к началу.
    st.session_state.filter_selection = selection  # Запоминаем параметры между обновлениями.
    st.session_state.filter_page = 1  # Выбираем первую страницу новой выдачи.
total = reports.count(filters)  # Узнаём размер выборки до пагинации.
st.write(f"Matching results: {total:,}")  # Показываем количество найденных проверок.
if not total:  # Не создаём навигацию при пустой выборке.
    st.info("No matching checks.")  # Объясняем отсутствие строк.
    st.stop()  # Прекращаем выполнение текущей страницы.
pages = (total + 19) // 20  # Учитываем неполную последнюю страницу.
if st.session_state.get("filter_page", 1) > pages:  # История могла уменьшиться после очистки.
    st.session_state.filter_page = pages  # Ограничиваем номер существующими страницами.
page = st.number_input(f"Page of {pages}", 1, pages, key="filter_page")  # Выбираем страницу без выхода за границы.
rows = reports.read(filters, page, oldest)  # Загружаем до двадцати строк в заданном порядке.
st.dataframe(results_table(rows), hide_index=True)  # Отображаем только запрошенную страницу.
if st.button("Export CSV"):  # Готовим все строки только при экспорте.
    file_data = reports.export(filters, oldest)  # Сохраняем выбранный порядок и условия.
    st.download_button("Download CSV", file_data, "checks.csv", "text/csv", on_click="ignore")  # Передаём файл браузеру.
st.subheader("Response Time Over Time")  # Показываем изменения задержки в пределах выборки.
points = reports.points(filters, total)  # Получаем измерения или средние за день.
if points:  # Для графика требуется полученный HTTP-ответ.
    axis = "Daily mean (ms)" if total > 200 else "Response time (ms)"  # Подписываем вид агрегации.
    st.plotly_chart(px.line(points, x="moment", y="latency", markers=True,  # Отмечаем видимые значения.
                            labels={"moment": "Time (UTC)", "latency": axis}))  # Указываем единицы времени.
else:  # Фильтры могли выбрать только сетевые ошибки.
    st.info("No HTTP responses in this selection.")  # Объясняем отсутствие точек.
