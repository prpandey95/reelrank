(function () {
    const toggle = document.getElementById('dark-mode-toggle');
    const body = document.body;

    // Check saved preference
    const savedTheme = localStorage.getItem('theme');

    // Default to dark mode if no saved preference (ignoring system preference)
    if (savedTheme === 'dark' || savedTheme === null) {
        body.classList.add('dark-mode');
        toggle.textContent = '☀️';   // sun icon because dark mode is active
    } else {
        // savedTheme is 'light' – start in light mode
        toggle.textContent = '🌙';   // moon icon for light mode
    }

    // Toggle on click
    toggle.addEventListener('click', () => {
        body.classList.toggle('dark-mode');
        const isDark = body.classList.contains('dark-mode');
        toggle.textContent = isDark ? '☀️' : '🌙';
        localStorage.setItem('theme', isDark ? 'dark' : 'light');
    });
})();