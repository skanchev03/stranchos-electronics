const menuToggle = document.getElementById('mobile-menu-toggle');
const navContent = document.getElementById('nav-content');

if (menuToggle && navContent) {
    menuToggle.addEventListener('click', () => {
        const isExpanded = menuToggle.getAttribute('aria-expanded') === 'true';

        menuToggle.setAttribute('aria-expanded', !isExpanded);
        navContent.classList.toggle('active');
    });
}
