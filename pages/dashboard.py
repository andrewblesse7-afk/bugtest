from collections import Counter  # Считаем частоту меток у последних проверок.
from presentation import labels  # Читаем каждую проблему отдельно.
import plotly.express as px  # Строим диаграмму распределения успешных и неуспешных проверок.
import storage  # Читаем сохранённые наблюдения для расчёта показателей.
from presentation import results_table  # Показываем детали в общем формате.
import streamlit as st  # Отображаем состояние активных API.

st.title("Dashboard")  # Показываем название текущего раздела.
st.caption("Based on saved real checks for active APIs. All times are UTC.")  # Уточняем источник данных.
latest = storage.latest_per_api()  # Загружаем состояние каждого активного API.
tested = [row for row in latest if row["id"] is not None]  # Отделяем записи без проверок.
failed = [row for row in tested if not row["passed"]]  # Учитываем ошибки любого типа.
healthy = len(tested) - len(failed)  # Исключаем из числа успешных непроверенные адреса.
times = [row["ms"] for row in tested if row["code"] is not None]  # Учитываем только полученные ответы.
average = f"{sum(times) / len(times):.1f} ms" if times else "—"  # Избегаем деления на ноль.
cards = st.columns(5)  # Выравниваем основные показатели в одну строку.
cards[0].metric("Total APIs", len(latest))  # Размер активного списка.
cards[1].metric("Healthy APIs", healthy)  # Число успешных последних проверок.
cards[2].metric("APIs with Problems", len(failed))  # Число проблемных адресов.
cards[3].metric("Untested APIs", len(latest) - len(tested))  # Адреса без истории.
cards[4].metric("Average Response Time", average)  # Средняя задержка последних ответов.
if not tested:  # Не рисуем графики без наблюдений.
    st.info("Run a check on API Testing to see real results.")  # Объясняем, где получить данные.
    st.stop()  # Останавливаем только отрисовку этой страницы.
st.subheader("Latest Checks")  # Показываем отдельные события, включая повторы.
st.dataframe(results_table(storage.recent()), hide_index=True)  # Загружаем до двадцати строк.
outcomes, distribution = st.columns(2)  # Показываем доли и причины рядом для сравнения.
outcomes.subheader("Latest Check Outcomes")  # Каждый проверенный API даёт один голос.
pie = px.pie(names=["Passed", "Failed"], values=[healthy, len(failed)],  # Используем те же количества, что в карточках.
             color_discrete_sequence=["#168263", "#ce4a48"])  # Цвета помогают отличить ошибки.
outcomes.plotly_chart(pie)  # Доли интерактивно показываются при наведении.
st.subheader("Endpoints Needing Attention")  # Выносим проблемы в отдельный список.
if failed:  # Показываем подробности только для неуспешных адресов.
    st.dataframe(results_table(failed), hide_index=True)  # Список включает рекомендации.
else:  # Все последние проверки прошли.
    st.success("All tested endpoints passed their latest check.")  # Уточняем, что речь только о проверенных API.
frequency = Counter()  # В начале все частоты равны нулю.
for row in failed:  # При нескольких проблемах учитываем все метки.
    frequency.update(labels(row))  # Добавляем единицу каждому типу ошибки.
if frequency:  # При отсутствии ошибок достаточно статуса успешности.
    distribution.subheader("Failure Distribution")  # Показываем, какие проблемы встречаются чаще.
    chart = px.bar(x=list(frequency), y=list(frequency.values()), labels={"x": "Failure", "y": "APIs"})  # Сравниваем частоты.
    distribution.plotly_chart(chart)  # Рисуем столбцы для имеющихся меток.
else:  # Нет меток для построения столбцов.
    distribution.subheader("Failure Distribution")  # Показываем состояние второго графика.
    distribution.info("No failures in the latest checks.")  # Объясняем отсутствие ошибок.
daily = storage.active_trend()  # Запрашиваем усреднённые значения по дням.
if daily:  # Для графика нужен хотя бы один полученный ответ.
    st.subheader("Response Time Trend")  # Динамика задержки по всем активным адресам.
    curve = px.line(daily, x="day", y="average", markers=True,  # Маркеры видны даже для одного дня.
                    labels={"day": "Date (UTC)", "average": "Daily average (ms)"})  # Подписываем единицы.
    st.plotly_chart(curve)  # Отображаем временной ряд.
