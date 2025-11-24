// ================== CONFIGURAÇÃO GLOBAL ==================
const THEME_KEY = 'leodesk_theme';
const SIDEBAR_FIXED_KEY = 'leodesk_sidebar_fixed';

const body = document.body;
const toggleThemeBtn = document.getElementById('toggle-theme');
const sidebar = document.getElementById('sidebar');
const contentArea = document.getElementById('content-area');
const collapseBtn = document.getElementById('collapse-btn'); // Botão Hamburger (Mobile)
const pinBtn = document.getElementById('pin-btn'); // Botão PIN (Desktop)

// detecta mobile
function isSmall() {
    return window.matchMedia('(max-width:720px)').matches;
}


// ================== TEMA (LocalStorage) ==================

function applyTheme(t) {
    if (t === 'light') {
        body.classList.add('light-mode');
        body.classList.remove('dark-mode');
    } else {
        body.classList.add('dark-mode');
        body.classList.remove('light-mode');
    }
}

// aplicar tema salvo
let savedTheme = localStorage.getItem(THEME_KEY) || 'dark';
applyTheme(savedTheme);

// ============== TROCA AUTOMÁTICA DA LOGO ===========
function updateLogo() {
    const logo = document.getElementById("logo-theme");
    if (!logo) return;

    const tema = localStorage.getItem(THEME_KEY) || "dark";

    logo.src = tema === "dark"
        ? "/static/img/logo-dark.png"
        : "/static/img/logo-light.png";
}

document.addEventListener("DOMContentLoaded", updateLogo);

toggleThemeBtn && toggleThemeBtn.addEventListener("click", () => {
    savedTheme = (savedTheme === 'dark') ? 'light' : 'dark';
    localStorage.setItem(THEME_KEY, savedTheme);
    applyTheme(savedTheme);

    setTimeout(updateLogo, 20);
});


// ================== SIDEBAR (RECOLHIMENTO E PIN) ==================

function setSidebarState(isCollapsed) {
    if (isCollapsed) {
        sidebar.classList.add('collapsed');
        contentArea.classList.add('shifted');
    } else {
        sidebar.classList.remove('collapsed');
        contentArea.classList.remove('shifted');
    }
    localStorage.setItem(SIDEBAR_FIXED_KEY, !isCollapsed);
}

let isFixed = localStorage.getItem(SIDEBAR_FIXED_KEY) === 'true';

if (isFixed) {
    sidebar.classList.remove('collapsed'); 
    contentArea.classList.remove('shifted'); 
    if (pinBtn) pinBtn.innerHTML = '📍';
} else {
    sidebar.classList.add('collapsed'); 
    contentArea.classList.add('shifted');
    if (pinBtn) pinBtn.innerHTML = '📌';
}

sidebar && sidebar.addEventListener('mouseenter', () => {
    if (!isSmall() && !isFixed) {
        setSidebarState(false);
    }
});

sidebar && sidebar.addEventListener('mouseleave', () => {
    if (!isSmall() && !isFixed) {
        setSidebarState(true);
    }
});

pinBtn && pinBtn.addEventListener('click', () => {
    isFixed = !isFixed;
    if (isFixed) {
        setSidebarState(false);
        pinBtn.innerHTML = '📍';
    } else {
        setSidebarState(true);
        pinBtn.innerHTML = '📌';
    }
});

// ================== LÓGICA DE MOBILE ==================

collapseBtn && collapseBtn.addEventListener('click', () => {
    if (isSmall()) {
        if (sidebar.classList.contains('open')) {
            sidebar.classList.remove('open');
            contentArea.style.pointerEvents = 'auto'; 
        } else {
            sidebar.classList.add('open');
            contentArea.style.pointerEvents = 'none'; 
        }
    }
});

window.addEventListener('resize', () => {
    if (!isSmall()) {
        sidebar.classList.remove('open');
        contentArea.style.pointerEvents = 'auto';
        setSidebarState(!isFixed); 
    } 
});

// ================== DASHBOARD CHARTS ==================
document.addEventListener('DOMContentLoaded', () => {

    if (typeof datasChart !== 'undefined') {
        const ctxTimeline = document.getElementById('chartTimeline');
        if (ctxTimeline) {
            const labels = datasChart.map(item => item.data);
            const data = datasChart.map(item => item.total);

            new Chart(ctxTimeline, {
                type: 'line',
                data: {
                    labels: labels,
                    datasets: [{
                        label: 'Chamados',
                        data: data,
                        borderColor: '#00A651',
                        backgroundColor: 'rgba(0,166,81,0.12)',
                        tension: 0.1,
                        fill: true
                    }]
                },
                options: { responsive: true, plugins: { legend: { display: false } } }
            });
        }
    }

    const ctx = document.getElementById('chartStatus');
    if (ctx) {
        fetch('/api/charts/chamados') 
            .then(r => r.json())
            .then(payload => {
                const counts = payload.status_counts;
                const labels = counts.map(x => x.status || 'Outro');
                const data = counts.map(x => x.total);

                new Chart(ctx, {
                    type: 'doughnut',
                    data: {
                        labels: labels,
                        datasets: [{
                            data: data,
                            backgroundColor: ['#00A651', '#FFD166', '#F94144', '#8D99AE']
                        }]
                    },
                    options: { responsive: true, plugins: { legend: { position: 'bottom' } } }
                });
            })
            .catch(() => {});
    }
});
