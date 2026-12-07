const menuToggle = document.getElementById('mobile-menu-toggle');
const navContent = document.getElementById('nav-content');

if (menuToggle && navContent) {
    menuToggle.addEventListener('click', () => {
        const isExpanded = menuToggle.getAttribute('aria-expanded') === 'true';

        menuToggle.setAttribute('aria-expanded', !isExpanded);
        navContent.classList.toggle('active');
    });
}

const languageSwitcher = document.getElementById('language-switcher');

if (languageSwitcher) {
    const languageSelect = languageSwitcher.querySelector('select');

    languageSelect.addEventListener('change', () => {
        languageSwitcher.submit();
    });
}
