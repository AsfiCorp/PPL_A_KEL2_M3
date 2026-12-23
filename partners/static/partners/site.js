(() => {
    // =========================================================================
    // Microservices Client-Side API Consumer - Modul 3 (Araya Business Hub)
    // Langsung memanggil REST API backend:
    // - POST /api/m3/v1/partners/ (Pendaftaran Partner M3-US1)
    // Halaman status dirender server, dicari lewat email usaha (M3-US3).
    // =========================================================================

    // API dipanggil dengan path absolut /api/m3/v1/..., karena M1 punya rewrite sendiri untuk /api/m3.
    // Alamat halaman M3 diambil dari atribut data-* di form, supaya awalan /m3 ikut terbawa.

    const getCsrfToken = () => {
        const input = document.querySelector('[name=csrfmiddlewaretoken]');
        if (input) return input.value;
        const cookie = document.cookie.split('; ').find(row => row.startsWith('csrftoken='));
        return cookie ? cookie.split('=')[1] : '';
    };

    // Helper untuk menampilkan error pada field
    const setFieldError = (fieldElement, errorContainer, message) => {
        if (fieldElement) {
            fieldElement.classList.add('is-invalid');
        }
        if (errorContainer) {
            errorContainer.textContent = message;
        }
    };

    const clearFieldErrors = (form) => {
        form.querySelectorAll('.is-invalid').forEach(el => el.classList.remove('is-invalid'));
        form.querySelectorAll('.field-errors').forEach(el => el.textContent = '');
        const summary = form.querySelector('.form-summary');
        if (summary) summary.hidden = true;
    };

    // -------------------------------------------------------------------------
    // SISTEM NOTIFIKASI (TOAST / BANNER) SUKSES & GAGAL
    // - Tanpa titik hijau
    // - Tombol silang di ujung kanan untuk menutup manual
    // - Otomatis hilang sendiri setelah 5 detik
    // -------------------------------------------------------------------------
    const dismissBanner = (banner) => {
        if (!banner || banner.classList.contains('is-hiding')) return;
        banner.classList.add('is-hiding');
        setTimeout(() => {
            banner.remove();
        }, 400);
    };

    const setupBannerDismiss = (banner) => {
        if (!banner || banner.dataset.dismissSetup) return;
        banner.dataset.dismissSetup = 'true';

        // Tombol silang tutup manual
        const closeBtn = banner.querySelector('.message-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                dismissBanner(banner);
            });
        }

        // Auto dismiss setelah 5 detik
        const duration = parseInt(banner.dataset.autoDismiss || '5000', 10);
        if (duration > 0) {
            setTimeout(() => {
                dismissBanner(banner);
            }, duration);
        }
    };

    window.showNotification = (message, type = 'success', duration = 5000) => {
        let stack = document.getElementById('message-stack');
        if (!stack) {
            stack = document.querySelector('.message-stack');
        }
        if (!stack) {
            stack = document.createElement('div');
            stack.className = 'message-stack';
            stack.id = 'message-stack';
            stack.setAttribute('aria-live', 'polite');
            const main = document.querySelector('.main-content') || document.body;
            main.insertBefore(stack, main.firstChild);
        }

        const banner = document.createElement('div');
        banner.className = `message-banner message-${type}`;
        banner.setAttribute('role', 'status');
        banner.dataset.autoDismiss = String(duration);

        const textSpan = document.createElement('span');
        textSpan.className = 'message-text';
        textSpan.textContent = message;

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'message-close';
        closeBtn.setAttribute('aria-label', 'Tutup notifikasi');
        closeBtn.innerHTML = `
            <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round">
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
            </svg>
        `;

        banner.appendChild(textSpan);
        banner.appendChild(closeBtn);
        stack.appendChild(banner);

        setupBannerDismiss(banner);
    };

    // Inisialisasi notifikasi yang sudah dirender server di base.html
    document.querySelectorAll('.message-banner').forEach(setupBannerDismiss);

    // Cek notifikasi dari sessionStorage jika baru dialihkan setelah submit
    try {
        const storedNotif = sessionStorage.getItem('flash_notification');
        if (storedNotif) {
            sessionStorage.removeItem('flash_notification');
            const parsed = JSON.parse(storedNotif);
            if (parsed && parsed.message) {
                window.showNotification(parsed.message, parsed.type || 'success', 5000);
            }
        }
    } catch (e) {
        // Abaikan parse error
    }

    // -------------------------------------------------------------------------
    // Logika Stepper & Form Pendaftaran
    // -------------------------------------------------------------------------
    const registrationForm = document.querySelector('.registration-form');
    if (registrationForm) {
        const steps = Array.from(registrationForm.querySelectorAll('.registration-step'));
        const indicators = Array.from(registrationForm.querySelectorAll('.registration-steps li'));
        const nextButtons = Array.from(registrationForm.querySelectorAll('[data-step-next]'));
        const backButtons = Array.from(registrationForm.querySelectorAll('[data-step-back]'));
        const submitButton = registrationForm.querySelector('[data-step-submit]');
        let currentStep = 1;

        const showStep = (step) => {
            currentStep = step;
            steps.forEach((section) => {
                const isCurrent = Number(section.dataset.step) === step;
                section.hidden = !isCurrent;
                if (isCurrent) {
                    section.removeAttribute('hidden');
                } else {
                    section.setAttribute('hidden', '');
                }
            });
            indicators.forEach((indicator, index) => {
                const indicatorStep = index + 1;
                indicator.classList.toggle('is-active', indicatorStep === step);
                indicator.classList.toggle('is-complete', indicatorStep < step);
                if (indicatorStep === step) {
                    indicator.setAttribute('aria-current', 'step');
                } else {
                    indicator.removeAttribute('aria-current');
                }
            });
            window.scrollTo({ top: 0, behavior: 'smooth' });
        };

        // Aturan dan pesan di bawah sama dengan backend (validators.py, passwords.py, serializers.py).
        const MAX_FILE_BYTES = 5 * 1024 * 1024;

        const failField = (name, message) => {
            const field = registrationForm.elements.namedItem(name);
            const target = field?.type === 'file' ? field.closest('.upload-control') : field;
            setFieldError(target, registrationForm.querySelector(`[data-field-errors="${name}"]`), message);
            return false;
        };

        // Sorot isian pertama yang salah di langkah ini dan gulir layar ke sana.
        const focusFirstError = () => {
            const errorBox = Array.from(registrationForm.querySelectorAll(
                '.registration-step:not([hidden]) [data-field-errors]'
            )).find((box) => box.textContent.trim());
            if (!errorBox) return;
            const field = registrationForm.elements.namedItem(errorBox.dataset.fieldErrors);
            const target = field?.type === 'file' ? field.closest('.upload-control') : field;
            target?.focus({ preventScroll: true });
            const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            (errorBox.closest('.form-field') || errorBox).scrollIntoView({
                behavior: reduceMotion ? 'auto' : 'smooth',
                block: 'center',
            });
        };

        const emailFormatMessage = (email) => (email.includes('@')
            ? 'Format email tidak valid.'
            : 'Format email tidak valid, harus ada tanda @. Contoh: nama@email.com');

        const passwordError = (password, email) => {
            if (!password) return 'Password wajib diisi.';
            if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
                return 'Password minimal 8 karakter dan mengandung kombinasi huruf serta angka.';
            }
            if (new TextEncoder().encode(password).length > 72) return 'Password terlalu panjang, maksimal 72 karakter.';
            if (password.toLowerCase() === email.trim().toLowerCase()) return 'Password tidak boleh sama dengan email.';
            return null;
        };

        const fileError = (name, label) => {
            const file = registrationForm.elements.namedItem(name)?.files?.[0];
            if (!file) return null;
            if (file.size > MAX_FILE_BYTES) return `Ukuran berkas ${label} maksimal 5 MB.`;
            if (!/\.(jpe?g|png)$/i.test(file.name)) return `Format berkas ${label} harus berupa gambar JPG atau PNG.`;
            return null;
        };

        const birthDateError = (value) => {
            const [year, month, day] = value.split('-').map(Number);
            const now = new Date();
            const birth = new Date(year, month - 1, day);
            if (birth > now) return 'Tanggal lahir tidak boleh melewati hari ini.';
            const hadBirthday = now.getMonth() + 1 > month || (now.getMonth() + 1 === month && now.getDate() >= day);
            return now.getFullYear() - year - (hadBirthday ? 0 : 1) < 17 ? 'Usia minimal 17 tahun sesuai syarat KTP.' : null;
        };

        // Berkas dibuka di browser, supaya gambar rusak atau berkas lain yang diganti
        // namanya jadi .jpg ketahuan di langkah ini.
        const filesAreImages = async (stepNumber) => {
            const labels = {
                2: { profil_usaha: 'profil usaha' },
                3: { ktp: 'foto KTP', foto_pemegang_ktp: 'foto selfie KTP' },
            }[stepNumber] || {};
            let isValid = true;
            for (const [name, label] of Object.entries(labels)) {
                const file = registrationForm.elements.namedItem(name).files[0];
                if (!file) continue;
                try {
                    (await createImageBitmap(file)).close();
                } catch {
                    isValid = failField(name, `Format berkas ${label} harus berupa gambar JPG atau PNG.`);
                }
            }
            return isValid;
        };

        // Tampilkan pesan di bawah kolomnya. Kembalikan langkah paling awal yang bermasalah.
        const showFieldErrors = (errors) => {
            let firstStep = null;
            Object.entries(errors).forEach(([name, message]) => {
                failField(name, message);
                const step = Number(registrationForm.querySelector(`[data-field-errors="${name}"]`)
                    ?.closest('.registration-step')?.dataset.step);
                if (step && (!firstStep || step < firstStep)) firstStep = step;
            });
            return firstStep;
        };

        // Cek isian sampai langkah ini ke server dengan aturan yang sama seperti saat dikirim.
        // Kalau server tidak terjangkau, pendaftar boleh lanjut karena semua dicek lagi saat dikirim.
        const serverAccepts = async (stepNumber) => {
            const data = new FormData();
            steps.filter((section) => Number(section.dataset.step) <= stepNumber).forEach((section) => {
                section.querySelectorAll('input[name]:not([type="file"]), select[name], textarea[name]')
                    .forEach((field) => data.append(field.name, field.value));
            });
            let errors;
            try {
                const response = await fetch(registrationForm.dataset.checkStepUrl, {
                    method: 'POST',
                    headers: { 'X-CSRFToken': getCsrfToken() },
                    body: data,
                });
                if (!response.ok) return true;
                errors = (await response.json()).errors;
            } catch (err) {
                console.debug('Cek langkah gagal:', err);
                return true;
            }
            if (!Object.keys(errors).length) return true;
            const firstStep = showFieldErrors(errors);
            if (firstStep && firstStep !== stepNumber) showStep(firstStep);
            return false;
        };

        // Vercel menolak kiriman di atas 4,5 MB. Kalau total foto terlalu besar,
        // fotonya dikecilkan dulu supaya pendaftaran tidak gagal di langkah terakhir.
        const MAX_UPLOAD_BYTES = 4 * 1024 * 1024;
        const shrinkImage = async (file, maxSide, quality) => {
            const bitmap = await createImageBitmap(file);
            const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
            const canvas = document.createElement('canvas');
            canvas.width = Math.max(1, Math.round(bitmap.width * scale));
            canvas.height = Math.max(1, Math.round(bitmap.height * scale));
            const context = canvas.getContext('2d');
            context.fillStyle = '#fff';
            context.fillRect(0, 0, canvas.width, canvas.height);
            context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
            bitmap.close();
            const blob = await new Promise((resolve) => { canvas.toBlob(resolve, 'image/jpeg', quality); });
            return blob && blob.size < file.size
                ? new File([blob], file.name.replace(/\.[^.]+$/, '.jpg'), { type: 'image/jpeg' })
                : file;
        };

        const fitUploads = async (formData) => {
            const names = ['profil_usaha', 'ktp', 'foto_pemegang_ktp'].filter((name) => formData.get(name)?.size);
            const total = () => names.reduce((sum, name) => sum + formData.get(name).size, 0);
            for (const [maxSide, quality] of [[2000, 0.85], [1600, 0.7]]) {
                if (total() <= MAX_UPLOAD_BYTES) return;
                for (const name of names) {
                    formData.set(name, await shrinkImage(formData.get(name), maxSide, quality));
                }
            }
        };

        const validateStep = (stepNumber) => {
            let isValid = true;
            clearFieldErrors(registrationForm);

            if (stepNumber === 2) {
                const requiredFields = [
                    ['nama_usaha', 'Masukan Nama Usaha'],
                    ['kategori_usaha', 'Pilih Kategori Usaha'],
                    ['deskripsi_usaha', 'Deskripsi usaha wajib diisi'],
                    ['alamat_usaha', 'Alamat usaha wajib diisi'],
                    ['nomor_telepon_usaha', 'Nomor telepon usaha wajib diisi'],
                    ['email_usaha', 'Email usaha wajib diisi']
                ];
                requiredFields.forEach(([name, errMsg]) => {
                    const field = registrationForm.elements.namedItem(name);
                    const errorBox = registrationForm.querySelector(`[data-field-errors="${name}"]`);
                    if (!field || !field.value.trim()) {
                        setFieldError(field, errorBox, errMsg);
                        isValid = false;
                    }
                });

                const phone = registrationForm.elements.namedItem('nomor_telepon_usaha').value.trim();
                if (phone && !/^\+?\d{9,15}$/.test(phone.replace(/[\s-]/g, ''))) {
                    isValid = failField('nomor_telepon_usaha', 'Nomor telepon harus 9–15 digit angka, contoh: 081234567890.');
                }
                const businessEmail = registrationForm.elements.namedItem('email_usaha');
                if (businessEmail.value.trim() && !businessEmail.validity.valid) {
                    isValid = failField('email_usaha', emailFormatMessage(businessEmail.value));
                }
                const profileError = fileError('profil_usaha', 'profil usaha');
                if (profileError) isValid = failField('profil_usaha', profileError);
            } else if (stepNumber === 3) {
                const requiredFields = [
                    ['nama_lengkap', 'Nama lengkap penanggung jawab wajib diisi'],
                    ['nik', 'NIK wajib diisi (16 digit angka)'],
                    ['tempat_lahir', 'Tempat lahir wajib diisi'],
                    ['tanggal_lahir', 'Tanggal lahir wajib diisi']
                ];
                requiredFields.forEach(([name, errMsg]) => {
                    const field = registrationForm.elements.namedItem(name);
                    const errorBox = registrationForm.querySelector(`[data-field-errors="${name}"]`);
                    if (!field || !field.value.trim()) {
                        setFieldError(field, errorBox, errMsg);
                        isValid = false;
                    }
                });

                const nikField = registrationForm.elements.namedItem('nik');
                if (nikField && nikField.value.trim() && !/^\d{16}$/.test(nikField.value.trim())) {
                    setFieldError(nikField, registrationForm.querySelector('[data-field-errors="nik"]'), 'NIK harus tepat 16 digit angka.');
                    isValid = false;
                }

                const birthDate = registrationForm.elements.namedItem('tanggal_lahir').value;
                const ageError = birthDate && birthDateError(birthDate);
                if (ageError) isValid = failField('tanggal_lahir', ageError);

                [['ktp', 'foto KTP'], ['foto_pemegang_ktp', 'foto selfie KTP']].forEach(([name, label]) => {
                    const message = fileError(name, label);
                    if (message) isValid = failField(name, message);
                });

                // Cek unggah dokumen KTP & Foto memegang KTP
                const ktpInput = registrationForm.elements.namedItem('ktp');
                const fotoPemegangInput = registrationForm.elements.namedItem('foto_pemegang_ktp');
                if (ktpInput && (!ktpInput.files || ktpInput.files.length === 0)) {
                    isValid = failField('ktp', 'Unggah foto KTP wajib disertakan.');
                }
                if (fotoPemegangInput && (!fotoPemegangInput.files || fotoPemegangInput.files.length === 0)) {
                    isValid = failField('foto_pemegang_ktp', 'Unggah swafoto memegang KTP wajib disertakan.');
                }
            } else if (stepNumber === 1) {
                const emailField = registrationForm.elements.namedItem('account_email');
                const passField = registrationForm.elements.namedItem('password');
                const confirmField = registrationForm.elements.namedItem('confirm_password');

                if (!emailField || !emailField.value.trim()) {
                    setFieldError(emailField, registrationForm.querySelector('[data-field-errors="account_email"]'), 'Email akun wajib diisi');
                    isValid = false;
                } else if (!emailField.validity.valid) {
                    isValid = failField('account_email', emailFormatMessage(emailField.value));
                }
                const passwordMessage = passwordError(passField.value, emailField.value);
                if (passwordMessage) isValid = failField('password', passwordMessage);
                if (!confirmField || confirmField.value !== (passField ? passField.value : '')) {
                    setFieldError(confirmField, registrationForm.querySelector('[data-field-errors="confirm_password"]'), 'Konfirmasi password tidak sesuai.');
                    isValid = false;
                }
            }

            return isValid;
        };

        const populateConfirmation = () => {
            const groups = {
                business: [
                    ['Nama Usaha', 'nama_usaha'],
                    ['Kategori', 'kategori_usaha', true],
                    ['Unit Usaha', 'unit_usaha_id', true],
                    ['Nomor Telepon Usaha', 'nomor_telepon_usaha'],
                    ['Email Usaha', 'email_usaha'],
                    ['Alamat Usaha', 'alamat_usaha'],
                    ['Deskripsi Usaha', 'deskripsi_usaha'],
                    ['Profil Usaha', 'profil_usaha', false, true],
                ],
                responsible: [
                    ['Nama Lengkap', 'nama_lengkap'],
                    ['Nomor Induk Penduduk (NIK)', 'nik'],
                    ['Tempat Lahir', 'tempat_lahir'],
                    ['Tanggal Lahir', 'tanggal_lahir'],
                    ['Kartu Tanda Penduduk', 'ktp', false, true],
                    ['Foto Orang Memegang KTP', 'foto_pemegang_ktp', false, true],
                ],
                account: [['Email', 'account_email']],
            };

            Object.entries(groups).forEach(([group, entries]) => {
                const list = registrationForm.querySelector(`[data-confirmation="${group}"]`);
                if (!list) return;
                list.replaceChildren();
                entries.forEach(([label, name, useSelectedLabel, isFile]) => {
                    const field = registrationForm.elements.namedItem(name);
                    let value = '—';
                    if (field) {
                        if (isFile) {
                            value = field.files?.[0]?.name || 'Berkas terpilih';
                        } else if (useSelectedLabel) {
                            value = field.options[field.selectedIndex]?.text || field.value;
                        } else {
                            value = field.value.trim() || '—';
                        }
                    }
                    const term = document.createElement('dt');
                    const description = document.createElement('dd');
                    term.textContent = label;
                    description.textContent = value;
                    list.append(term, description);
                });
            });
        };

        nextButtons.forEach((btn) => {
            btn.addEventListener('click', async () => {
                if (btn.disabled) return;
                if (!validateStep(currentStep)) {
                    focusFirstError();
                    return;
                }
                const checkedStep = currentStep;
                btn.disabled = true;
                btn.textContent = 'Memeriksa...';
                const isValid = await filesAreImages(checkedStep) && await serverAccepts(checkedStep);
                btn.disabled = false;
                btn.textContent = 'Lanjutkan';
                // Pendaftar bisa saja menekan Kembali selama pengecekan.
                if (!isValid) {
                    focusFirstError();
                    return;
                }
                if (currentStep !== checkedStep) return;
                const nextStep = currentStep + 1;
                if (nextStep === steps.length) {
                    populateConfirmation();
                }
                showStep(nextStep);
            });
        });

        backButtons.forEach((btn) => {
            btn.addEventListener('click', () => {
                clearFieldErrors(registrationForm);
                showStep(currentStep - 1);
            });
        });

        // ---------------------------------------------------------------------
        // HIT BACKEND REST API LANGSUNG (POST /api/m3/v1/partners/)
        // ---------------------------------------------------------------------
        registrationForm.addEventListener('submit', async (event) => {
            event.preventDefault();

            // Tombol Enter di langkah 1–3 sama dengan klik Lanjutkan, bukan mengirim form.
            if (currentStep < steps.length) {
                registrationForm.querySelector(`[data-step="${currentStep}"] [data-step-next]`)?.click();
                return;
            }

            // Kumpulkan data multipart form
            const formData = new FormData(registrationForm);
            formData.set('complete_registration', 'true');

            // Handle file inputs secara eksplisit
            const profilInput = registrationForm.elements.namedItem('profil_usaha');
            if (!profilInput?.files?.[0]?.size) formData.delete('profil_usaha');

            // UI loading state
            if (submitButton) {
                submitButton.disabled = true;
                submitButton.textContent = 'Mengirim pendaftaran...';
            }

            try {
                await fitUploads(formData);
                const response = await fetch('/api/m3/v1/partners/', {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': getCsrfToken(),
                        'Accept': 'application/json'
                    },
                    body: formData
                });

                const json = response.status === 413
                    ? { message: 'Ukuran foto terlalu besar untuk dikirim. Pilih foto yang lebih kecil.' }
                    : await response.json();

                if (response.ok && json.success) {
                    sessionStorage.setItem('flash_notification', JSON.stringify({
                        message: 'Pendaftaran partner berhasil dikirim.',
                        type: 'success'
                    }));
                    // Nomor pendaftaran disimpan di session server, jadi tidak perlu ada di URL.
                    window.location.href = registrationForm.dataset.statusUrl;
                } else {
                    // Penanganan galat validasi dari REST API (422 / 409)
                    if (submitButton) {
                        submitButton.disabled = false;
                        submitButton.textContent = 'Kirim Pendaftaran';
                    }

                    const errors = json.error?.fields || json.errors || {};
                    const errorMsg = json.error?.message || json.message || 'Pendaftaran partner gagal dikirim. Silakan periksa kembali data Anda.';
                    window.showNotification(errorMsg, 'error', 5000);
                    const firstErrorStep = showFieldErrors(errors);

                    const summary = registrationForm.querySelector('.form-summary');
                    if (summary) {
                        summary.hidden = !Object.keys(errors).length;
                        const errorList = summary.querySelector('.form-summary-errors');
                        if (errorList) {
                            errorList.replaceChildren();
                            Object.entries(errors).forEach(([f, m]) => {
                                const li = document.createElement('li');
                                const label = registrationForm.querySelector(`label[for="id_${f}"]`)?.firstChild?.textContent.trim();
                                li.textContent = label ? `${label}: ${m}` : m;
                                errorList.appendChild(li);
                            });
                        }
                    }

                    if (firstErrorStep) {
                        showStep(firstErrorStep);
                        focusFirstError();
                    }
                }
            } catch (err) {
                console.error('Fetch error:', err);
                if (submitButton) {
                    submitButton.disabled = false;
                    submitButton.textContent = 'Kirim Pendaftaran';
                }
                // Tetap di halaman ini supaya isian dan foto tidak hilang.
                window.showNotification('Pendaftaran gagal dikirim karena koneksi bermasalah. Silakan coba lagi.', 'error', 8000);
            }
        });

        // Tampilkan langkah awal
        showStep(1);
    }

    // Tombol mata: tampilkan atau sembunyikan isi password.
    document.querySelectorAll('[data-password-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.getAttribute('aria-controls'));
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            button.setAttribute('aria-pressed', String(show));
            button.setAttribute('aria-label', button.getAttribute('aria-label')
                .replace(/^\S+/, show ? 'Sembunyikan' : 'Tampilkan'));
        });
    });

    // -------------------------------------------------------------------------
    // Interactive Upload Controls (Drag & Drop, Visual Preview, Accessible Click)
    // -------------------------------------------------------------------------
    const uploadControls = document.querySelectorAll('.upload-control');

    uploadControls.forEach((control) => {
        const input = control.querySelector('input[type="file"]');
        if (!input) return;

        const fieldName = input.name;
        const labelEl = control.querySelector('strong');
        const hintEl = control.querySelector('span:not(.upload-icon)');
        const previewEl = control.querySelector('.upload-preview');

        const updateDisplay = (file) => {
            if (file) {
                control.classList.add('has-file');
                if (labelEl) {
                    labelEl.textContent = file.name;
                }
                const sizeKB = (file.size / 1024).toFixed(1);
                const sizeStr = file.size > 1024 * 1024
                    ? `${(file.size / (1024 * 1024)).toFixed(2)} MB`
                    : `${sizeKB} KB`;
                if (hintEl) {
                    hintEl.textContent = `Berkas dipilih (${sizeStr}). Klik untuk mengganti.`;
                }

                if (previewEl && file.type && file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = (e) => {
                        previewEl.innerHTML = `<img src="${e.target.result}" alt="Preview ${file.name}" class="preview-thumbnail">`;
                        previewEl.hidden = false;
                        previewEl.removeAttribute('hidden');
                    };
                    reader.readAsDataURL(file);
                } else if (previewEl) {
                    previewEl.innerHTML = `<span class="preview-badge">Berkas: ${file.name}</span>`;
                    previewEl.hidden = false;
                    previewEl.removeAttribute('hidden');
                }

                // Bersihkan pesan error jika ada
                const errBox = control.parentElement?.querySelector(`[data-field-errors="${fieldName}"]`);
                if (errBox) errBox.textContent = '';
                control.classList.remove('is-invalid');
            } else {
                control.classList.remove('has-file');
                if (labelEl) {
                    labelEl.textContent = fieldName === 'profil_usaha' ? 'Pilih gambar' : 'Unggah File';
                }
                if (hintEl) {
                    hintEl.textContent = 'Klik untuk memilih file PNG atau JPG, maksimal 5 MB';
                }
                if (previewEl) {
                    previewEl.innerHTML = '';
                    previewEl.hidden = true;
                    previewEl.setAttribute('hidden', '');
                }
            }
        };

        // Buka dialog pemilihan file saat kotak diklik
        control.addEventListener('click', (e) => {
            if (e.target !== input) {
                e.preventDefault();
                input.click();
            }
        });

        // Dukungan aksesibilitas keyboard (Enter atau Spasi)
        control.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                input.click();
            }
        });

        // Event change dari native input
        input.addEventListener('change', () => {
            const file = input.files?.[0];
            updateDisplay(file);
        });

        // Drag & drop support
        ['dragenter', 'dragover'].forEach((eventName) => {
            control.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                control.classList.add('is-dragover');
            });
        });

        ['dragleave', 'drop'].forEach((eventName) => {
            control.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                control.classList.remove('is-dragover');
            });
        });

        control.addEventListener('drop', (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files && files.length > 0) {
                input.files = files;
                updateDisplay(files[0]);
            }
        });
    });
})();
