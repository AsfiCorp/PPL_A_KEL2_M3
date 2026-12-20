(() => {
    const sidebar = document.getElementById('admin-sidebar');
    const sidebarToggle = document.querySelector('[data-sidebar-toggle]');
    const sidebarBackdrop = document.querySelector('[data-sidebar-close]');
    const sidebarCollapse = document.querySelector('[data-sidebar-collapse]');
    const setSidebarOpen = (isOpen) => {
        if (!sidebar || !sidebarToggle) return;
        sidebar.classList.toggle('is-open', isOpen);
        sidebarBackdrop?.classList.toggle('is-visible', isOpen);
        sidebarToggle.setAttribute('aria-expanded', String(isOpen));
    };
    if (sidebar && sidebarToggle) {
        sidebarToggle.addEventListener('click', () => {
            setSidebarOpen(!sidebar.classList.contains('is-open'));
        });
    }
    sidebarBackdrop?.addEventListener('click', () => setSidebarOpen(false));
    document.querySelectorAll('[data-sidebar-dismiss]').forEach((button) => {
        button.addEventListener('click', () => setSidebarOpen(false));
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') setSidebarOpen(false);
    });

    if (sidebarCollapse) {
        sidebarCollapse.addEventListener('click', () => {
            const isCollapsed = document.body.classList.toggle('is-sidebar-collapsed');
            sidebarCollapse.setAttribute('aria-expanded', String(!isCollapsed));
            sidebarCollapse.setAttribute('aria-label', isCollapsed ? 'Lebarkan sidebar' : 'Ciutkan sidebar');
            sidebarCollapse.title = isCollapsed ? 'Lebarkan sidebar' : 'Ciutkan sidebar';
        });
    }

    const themeToggle = document.querySelector('[data-theme-toggle]');
    const storedTheme = window.localStorage.getItem('admin-theme');
    const initialTheme = storedTheme === 'light' || storedTheme === 'dark'
        ? storedTheme
        : (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    document.documentElement.dataset.theme = initialTheme;
    if (themeToggle) {
        const updateThemeLabel = () => {
            const isDark = document.documentElement.dataset.theme === 'dark';
            themeToggle.setAttribute('aria-label', isDark ? 'Ganti ke tema terang' : 'Ganti ke tema gelap');
            themeToggle.title = isDark ? 'Ganti ke tema terang' : 'Ganti ke tema gelap';
        };
        updateThemeLabel();
        themeToggle.addEventListener('click', () => {
            const nextTheme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
            document.documentElement.dataset.theme = nextTheme;
            window.localStorage.setItem('admin-theme', nextTheme);
            updateThemeLabel();
        });
    }

    document.querySelectorAll('[data-nik-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const reveal = button.getAttribute('aria-pressed') !== 'true';
            const label = reveal ? 'Sembunyikan NIK' : 'Tampilkan NIK';
            button.parentElement.querySelector('[data-nik-value]').textContent = reveal ? button.dataset.full : button.dataset.masked;
            button.setAttribute('aria-pressed', String(reveal));
            button.setAttribute('aria-label', label);
            button.title = label;
        });
    });

    document.querySelectorAll('[data-password-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = button.closest('.admin-login-input-wrap')?.querySelector('input');
            if (!input) return;
            const reveal = input.type === 'password';
            input.type = reveal ? 'text' : 'password';
            button.setAttribute('aria-pressed', String(reveal));
            button.setAttribute('aria-label', reveal ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi');
        });
    });

    document.querySelectorAll('[data-open-modal]').forEach((button) => {
        button.addEventListener('click', () => {
            const dialog = document.querySelector(button.dataset.openModal);
            if (!dialog) return;
            const form = dialog.querySelector('form');
            if (form && button.dataset.actionUrl) {
                form.action = button.dataset.actionUrl;
            }
            const partnerName = dialog.querySelector('[data-dialog-partner-name]');
            if (partnerName && button.dataset.partnerName) {
                partnerName.textContent = button.dataset.partnerName;
            }
            dialog.showModal();
            dialog.querySelector('textarea')?.focus();
        });
    });

    document.querySelectorAll('[data-close-modal]').forEach((button) => {
        button.addEventListener('click', () => button.closest('dialog')?.close());
    });

    document.querySelectorAll('dialog[data-open-on-load="true"]').forEach((dialog) => {
        dialog.showModal();
        dialog.querySelector('textarea')?.focus();
    });

    const confirmDialog = document.getElementById('confirm-modal');
    if (confirmDialog) {
        let pendingForm = null;
        document.querySelectorAll('form[data-confirm]').forEach((form) => {
            form.addEventListener('submit', (event) => {
                event.preventDefault();
                pendingForm = form;
                confirmDialog.querySelector('h2').textContent = form.dataset.confirm;
                confirmDialog.querySelector('header p').textContent = form.dataset.confirmText;
                confirmDialog.querySelector('[data-confirm-submit]').textContent = form.dataset.confirmLabel;
                confirmDialog.returnValue = '';
                confirmDialog.showModal();
            });
        });
        // Batal dan Escape menutup dialog tanpa nilai, jadi formulir tidak dikirim.
        confirmDialog.addEventListener('close', () => {
            if (confirmDialog.returnValue === 'ya') pendingForm?.submit();
            pendingForm = null;
        });
    }

    document.querySelectorAll('[data-close-notification]').forEach((button) => {
        button.addEventListener('click', () => button.closest('[data-notification]')?.remove());
    });

    document.querySelectorAll('[data-notification="temporary"]').forEach((notification) => {
        window.setTimeout(() => notification.remove(), 5000);
    });
})();
