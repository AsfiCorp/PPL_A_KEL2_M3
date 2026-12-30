// Masuk otomatis memakai sesi portal M1. Hanya berjalan di domain portal (/m3/...),
// karena `auth_session` tidak terbaca dari domain lain.
(() => {
    const form = document.querySelector('[data-m1-login]');
    if (!form || form.dataset.m1Login !== 'true') return;
    try {
        const raw = window.localStorage.getItem('auth_session') || window.sessionStorage.getItem('auth_session');
        const token = raw && JSON.parse(raw)?.state?.token;
        if (!token) return;
        form.elements.token.value = token;
        form.submit();
    } catch {
        // Sesi M1 tidak terbaca: admin tetap bisa masuk lewat form biasa.
    }
})();
