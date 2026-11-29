/*
 * Общие функции интерфейса для кабинетов администратора, преподавателя и студента:
 *  - переключение светлой/тёмной темы (выбор запоминается в localStorage);
 *  - выпадающее окно уведомлений с красной точкой для непрочитанных.
 *
 * Подключается на странице перед основным скриптом:
 *     <script src="/static/js/ui.js"></script>
 * Страница сама наполняет уведомления вызовом setNotifications([...]).
 */
(function () {
    // ---------- вспомогательное ----------
    function escapeHtml(value) {
        return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
        });
    }

    function currentUserKey() {
        try {
            var u = JSON.parse(sessionStorage.getItem('user'));
            return u ? 'notifSeen_' + u.role + '_' + u.id : 'notifSeen_guest';
        } catch (e) {
            return 'notifSeen_guest';
        }
    }

    // ---------- тема ----------
    function syncCharts(isDark) {
        if (typeof Chart === 'undefined') return;
        try {
            Chart.defaults.color = isDark ? '#94a3b8' : '#666666';
            Chart.defaults.borderColor = isDark ? '#334155' : 'rgba(0, 0, 0, 0.1)';
            if (Chart.instances) {
                Object.values(Chart.instances).forEach(function (chart) { chart.update(); });
            }
        } catch (e) { /* графики не критичны */ }
    }

    function applyTheme(isDark) {
        document.body.classList.toggle('dark-theme', isDark);
        var icon = document.getElementById('themeIcon');
        if (icon) icon.className = isDark ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
        syncCharts(isDark);
    }

    function toggleTheme() {
        var isDark = !document.body.classList.contains('dark-theme');
        try { localStorage.setItem('theme', isDark ? 'dark' : 'light'); } catch (e) { /* ignore */ }
        applyTheme(isDark);
    }

    // ---------- уведомления ----------
    var currentSignature = '';

    function toggleNotifications(event) {
        if (event) event.stopPropagation();
        var dropdown = document.getElementById('notifDropdown');
        if (!dropdown) return;
        dropdown.classList.toggle('show');
        if (dropdown.classList.contains('show')) markAsRead();
    }

    function closeNotifications() {
        var dropdown = document.getElementById('notifDropdown');
        if (dropdown) dropdown.classList.remove('show');
    }

    function markAsRead() {
        var dot = document.getElementById('notifDot');
        if (dot) dot.style.display = 'none';
        if (currentSignature) {
            try { localStorage.setItem(currentUserKey(), currentSignature); } catch (e) { /* ignore */ }
        }
    }

    /*
     * items: массив объектов { title, text, date, color }
     * Красная точка показывается, пока пользователь не открыл окно
     * после появления нового (последнего по порядку) уведомления.
     */
    function setNotifications(items) {
        var list = document.getElementById('notifList');
        var dot = document.getElementById('notifDot');
        if (!list || !dot) return;

        if (!items || items.length === 0) {
            list.innerHTML = '<div class="notif-item" style="text-align: center; color: var(--text-muted);">' + eduT("Нет новых уведомлений") + '</div>';
            dot.style.display = 'none';
            currentSignature = '';
            return;
        }

        list.innerHTML = items.map(function (n) {
            var color = n.color || 'var(--text-main)';
            return '<div class="notif-item">' +
                '<div style="display: flex; justify-content: space-between; gap: 10px; margin-bottom: 4px;">' +
                '<strong style="color: ' + color + ';">' + escapeHtml(n.title) + '</strong>' +
                '<span style="font-size: 11px; color: var(--text-muted); white-space: nowrap;">' + escapeHtml(n.date) + '</span>' +
                '</div>' +
                '<div style="color: var(--text-muted);">' + escapeHtml(n.text) + '</div>' +
                '</div>';
        }).join('');

        var first = items[0];
        currentSignature = [first.title, first.text, first.date].join('|');
        var seen = null;
        try { seen = localStorage.getItem(currentUserKey()); } catch (e) { /* ignore */ }
        dot.style.display = (seen === currentSignature) ? 'none' : 'block';
    }

    // Клик вне окна уведомлений закрывает его
    document.addEventListener('click', function (e) {
        var dropdown = document.getElementById('notifDropdown');
        if (dropdown && dropdown.classList.contains('show') && !e.target.closest('.header-icons')) {
            dropdown.classList.remove('show');
        }
    });

    // Делаем функции доступными для onclick в разметке
    window.toggleTheme = toggleTheme;
    window.toggleNotifications = toggleNotifications;
    window.closeNotifications = closeNotifications;
    window.setNotifications = setNotifications;

    // Применяем сохранённую тему сразу при загрузке страницы
    var saved = null;
    try { saved = localStorage.getItem('theme'); } catch (e) { /* ignore */ }
    applyTheme(saved === 'dark');
})();
