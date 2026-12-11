/*
 * Клиентская логика сайта кафедры Н2.
 *
 * HTML отвечает за структуру страницы, CSS — за внешний вид,
 * а этот файл — за запросы к API, формы, фильтры и интерактивность.
 */

// Короткий помощник для поиска элемента на странице.
const $ = (selector, root = document) => root.querySelector(selector);

// Безопасно вставляем текст сервера в HTML-карточки.
// Например, символы < и > не смогут превратиться в исполняемый код.
function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[character]));
}

// Общая функция запросов к FastAPI.
// Она ждёт JSON-ответ и превращает ошибки сервера в понятный Error.
async function request(path, options = {}) {
    const response = await fetch(path, {
        headers: { 'Content-Type': 'application/json' },
        ...options
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || 'Не удалось выполнить запрос');
    }

    return data;
}

// ------------------------- Новости -------------------------

async function loadNews(limit = 15) {
    const newsContainer = $('#news-list');
    if (!newsContainer) return;

    newsContainer.innerHTML = '<p class="meta">Загружаем публикации…</p>';

    try {
        const news = await request('/api/news');
        const visibleNews = news.slice(0, limit);

        newsContainer.innerHTML = visibleNews.map((item) => `
            <article
                class="card reveal news-card"
                tabindex="0"
                data-id="${item.id}"
            >
                <span class="tag">${escapeHtml(item.category)}</span>
                <h3>${escapeHtml(item.title)}</h3>
                <span class="meta">
                    ${escapeHtml(item.published_at)} · Читать статью
                </span>
                <p class="news-summary">${escapeHtml(item.summary)}</p>
            </article>
        `).join('');

        // Клик по карточке открывает полную статью в этой же вкладке.
        newsContainer.querySelectorAll('.news-card').forEach((card) => {
            const openArticle = () => {
                window.location.href = `/news-detail?id=${card.dataset.id}`;
            };

            card.addEventListener('click', openArticle);
            card.addEventListener('keydown', (event) => {
                if (event.key === 'Enter') openArticle();
            });
        });

        // Поиск работает без перезагрузки страницы.
        const filter = $('#news-filter');
        filter?.addEventListener('input', () => {
            const query = filter.value.toLowerCase();

            [...newsContainer.children].forEach((card) => {
                card.hidden = !card.innerText.toLowerCase().includes(query);
            });
        });
    } catch (error) {
        newsContainer.innerHTML = `
            <p role="status">
                ${escapeHtml(error.message)}. Обновите страницу позже.
            </p>
        `;
    }
}

// ---------------------- Преподаватели ----------------------

async function loadTeachers() {
    const teacherContainer = $('#teacher-list');
    if (!teacherContainer) return;

    try {
        const teachers = await request('/api/teachers');

        teacherContainer.innerHTML = teachers.map((teacher) => `
            <article class="card teacher-card">
                <h3>${escapeHtml(teacher.name)}</h3>
                <p class="teacher-role">${escapeHtml(teacher.role)}</p>
                <a class="meta teacher-email" href="mailto:${escapeHtml(teacher.email)}">
                    ${escapeHtml(teacher.email)}
                </a>
            </article>
        `).join('');
    } catch (error) {
        teacherContainer.textContent = error.message;
    }
}

// ------------------------ Расписание ------------------------

async function loadSchedule() {
    const scheduleContainer = $('#schedule-list');
    if (!scheduleContainer) return;

    const groupSelect = $('#schedule-group');
    const groupCount = $('#group-count');
    const daySelect = $('#schedule-day');
    let lessons = [];
    let selectedWeek = 'all';

    function renderSchedule() {
        const selectedDay = daySelect.value;
        const filteredLessons = lessons.filter((lesson) => {
            const matchesDay = selectedDay === 'all' || lesson.day === selectedDay;
            const matchesWeek = selectedWeek === 'all'
                || lesson.week_type === selectedWeek;
            return matchesDay && matchesWeek;
        });

        const days = [...new Set(filteredLessons.map((lesson) => lesson.day))];

        if (!filteredLessons.length) {
            scheduleContainer.innerHTML =
                '<p class="schedule-empty">Для выбранных условий занятий нет.</p>';
            return;
        }

        scheduleContainer.innerHTML = days.map((day) => {
            const dayLessons = filteredLessons.filter((lesson) => lesson.day === day);

            return `
                <section class="day-card">
                    <div class="day-heading">
                        <h3>${escapeHtml(day)}</h3>
                        <span>${dayLessons.length} пар</span>
                    </div>
                    <div class="lesson-list">
                        ${dayLessons.map((lesson) => `
                            <article class="lesson">
                                <time>${escapeHtml(lesson.time)}</time>
                                <div class="lesson-main">
                                    <h4>${escapeHtml(lesson.course)}</h4>
                                    <p>${escapeHtml(lesson.teacher || 'Преподаватель не указан')}</p>
                                </div>
                                <div class="lesson-side">
                                    <span class="lesson-type">
                                        ${lesson.week_type === 'Любая'
                                            ? 'Каждую неделю'
                                            : `${escapeHtml(lesson.week_type)} неделя`}
                                    </span>
                                    <span class="lesson-room">
                                        ${escapeHtml(lesson.room || 'Аудитория не указана')}
                                    </span>
                                </div>
                            </article>
                        `).join('')}
                    </div>
                </section>
            `;
        }).join('');
    }

    async function loadSelectedGroup() {
        scheduleContainer.innerHTML = '<p class="meta">Загружаем расписание…</p>';

        try {
            lessons = await request(
                `/api/schedule?group_id=${encodeURIComponent(groupSelect.value)}`
            );
            renderSchedule();
        } catch (error) {
            scheduleContainer.innerHTML =
                `<p class="schedule-empty">${escapeHtml(error.message)}</p>`;
        }
    }

    try {
        const groups = await request('/api/groups');

        groupSelect.innerHTML = groups.map((group) => `
            <option value="${escapeHtml(group.id)}">
                ${escapeHtml(group.name)}${group.lesson_count ? ` · ${group.lesson_count} пар` : ''}
            </option>
        `).join('');

        groupSelect.value = groups[0]?.id;
        groupCount.textContent = `${groups.length} групп кафедры Н2`;

        groupSelect.addEventListener('change', loadSelectedGroup);
        daySelect.addEventListener('change', renderSchedule);

        document.querySelectorAll('.week-button').forEach((button) => {
            button.addEventListener('click', () => {
                selectedWeek = button.dataset.week;
                document.querySelectorAll('.week-button').forEach((item) => {
                    item.classList.toggle('is-active', item === button);
                });
                renderSchedule();
            });
        });

        await loadSelectedGroup();
    } catch (error) {
        groupCount.textContent = 'Источник данных недоступен';
        scheduleContainer.innerHTML =
            `<p class="schedule-empty">${escapeHtml(error.message)}</p>`;
    }
}

// -------------------------- Погода --------------------------

async function loadWeather() {
    const weatherBox = $('#weather');
    if (!weatherBox) return;

    weatherBox.textContent = 'Погода: загружаем…';

    try {
        // Координаты Санкт-Петербурга.
        const url = 'https://api.open-meteo.com/v1/forecast'
            + '?latitude=59.905&longitude=30.318'
            + '&current=temperature_2m,weather_code'
            + '&timezone=Europe%2FMoscow';
        const response = await fetch(url);

        if (!response.ok) throw new Error('Ошибка внешнего сервиса');

        const data = await response.json();
        weatherBox.textContent =
            `Санкт-Петербург · ${Math.round(data.current.temperature_2m)}°C сейчас`;
    } catch {
        weatherBox.textContent = 'Погода сейчас недоступна';
    }
}

// --------------------------- Формы ---------------------------

function setupForm(formSelector, apiPath) {
    const form = $(formSelector);
    if (!form) return;

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        let isValid = true;

        form.querySelectorAll('[data-error]').forEach((error) => {
            error.textContent = '';
        });

        form.querySelectorAll('[required]').forEach((input) => {
            let message = '';

            if (!input.value.trim()) {
                message = 'Заполните это поле';
            } else if (
                input.type === 'email'
                && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.value)
            ) {
                message = 'Введите корректный email';
            } else if (
                input.name === 'message'
                && input.value.trim().length < 10
            ) {
                message = 'Напишите не менее 10 символов';
            }

            if (message) {
                $(`[data-error="${input.name}"]`, form).textContent = message;
                isValid = false;
            }
        });

        if (!isValid) return;

        const submitButton = $('button[type="submit"]', form);
        const notice = $('.notice', form);
        submitButton.disabled = true;

        try {
            const body = Object.fromEntries(new FormData(form));
            const result = await request(apiPath, {
                method: 'POST',
                body: JSON.stringify(body)
            });

            notice.textContent = result.message;
            notice.style.display = 'block';
            form.reset();
        } catch (error) {
            notice.textContent = error.message;
            notice.style.display = 'block';
        } finally {
            submitButton.disabled = false;
        }
    });
}

// --------------------- Статьи и авторизация ---------------------

async function loadArticle() {
    const article = $('#article');
    if (!article) return;

    const articleId = new URLSearchParams(location.search).get('id');
    if (!articleId) {
        article.innerHTML = '<h1>Новость не найдена</h1>';
        return;
    }

    try {
        const news = await request(`/api/news/${encodeURIComponent(articleId)}`);
        document.title = `${news.title} — Кафедра Н2`;
        article.innerHTML = `
            <a class="article-back" href="/news">← Все новости</a>
            <p class="eyebrow">${escapeHtml(news.category)} · ${escapeHtml(news.published_at)}</p>
            <h1>${escapeHtml(news.title)}</h1>
            <div class="article-body">${escapeHtml(news.body)}</div>
        `;
    } catch (error) {
        article.innerHTML = `<h1>Новость не найдена</h1><p>${escapeHtml(error.message)}</p>`;
    }
}

async function setupAuth() {
    const loginForm = $('#login-form');
    const registerForm = $('#register-form');
    const profile = $('#profile-card');

    async function connectForm(form, path) {
        if (!form) return;

        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            const notice = $('.notice', form);

            try {
                await request(path, {
                    method: 'POST',
                    body: JSON.stringify(Object.fromEntries(new FormData(form)))
                });
                notice.textContent = path.includes('register')
                    ? 'Регистрация успешна. Теперь войдите.'
                    : 'Вход выполнен.';
                notice.style.display = 'block';

                if (path.includes('login')) location.href = '/profile';
            } catch (error) {
                notice.textContent = error.message;
                notice.style.display = 'block';
            }
        });
    }

    await connectForm(loginForm, '/api/login');
    await connectForm(registerForm, '/api/register');

    if (profile) {
        try {
            const user = await request('/api/me');
            profile.innerHTML = `
                <h2>${escapeHtml(user.name)}</h2>
                <p>${escapeHtml(user.email)}</p>
                <p class="meta">Профиль доступен авторизованному пользователю.</p>
            `;
        } catch {
            profile.innerHTML = '<p>Сессия не найдена. <a href="/login">Войти</a></p>';
        }
    }

    $('#logout-button')?.addEventListener('click', async () => {
        await request('/api/logout', { method: 'POST' });
        location.href = '/login';
    });
}

// Запускаем только те модули, элементы которых есть на текущей странице.
loadNews(6);
loadTeachers();
loadSchedule();
loadWeather();
loadArticle();
setupAuth();
setupForm('#application-form', '/api/applications');
setupForm('#contact-form', '/api/contacts');
