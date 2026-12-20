// Login admin memakai sesi portal M1 (`auth_session`). Sesi itu hanya terbaca di domain
// portal (/m3/...). Di domain lain, admin selalu diarahkan ke halaman login M1.
(() => {
    const form = document.querySelector('[data-m1-session]');
    if (!form || form.dataset.m1Session === 'error') return;
    const stores = ['localStorage', 'sessionStorage'];
    const toLogin = () => window.location.replace(form.dataset.m1LoginUrl);

    if (form.dataset.m1Session === 'keluar') {
        stores.forEach((name) => {
            try { window[name].removeItem('auth_session'); } catch { /* penyimpanan diblokir browser */ }
        });
        toLogin();
        return;
    }

    let token;
    for (const name of stores) {
        try {
            token = JSON.parse(window[name].getItem('auth_session'))?.state?.token;
        } catch { /* sesi rusak dianggap belum login */ }
        if (token) break;
    }
    if (!token) {
        toLogin();
        return;
    }
    form.elements.token.value = token;
    form.submit();
})();
