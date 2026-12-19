from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _


class AdminAuthenticationForm(AuthenticationForm):
    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].label = "Email atau nama pengguna"
        self.fields["username"].widget.attrs.update({
            "autocomplete": "username",
            "placeholder": "nama@perusahaan.com",
        })
        self.fields["password"].widget.attrs.update({
            "autocomplete": "current-password",
            "placeholder": "Masukkan kata sandi",
        })

    def clean(self):
        username = self.cleaned_data.get("username", "").strip()
        if "@" in username:
            matches = list(
                get_user_model()._default_manager.filter(email__iexact=username)[:2]
            )
            if len(matches) == 1:
                self.cleaned_data["username"] = matches[0].get_username()
        return super().clean()

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise ValidationError(
                _("Akun ini tidak memiliki akses administrator."),
                code="not_staff",
            )


class AdminLoginView(LoginView):
    authentication_form = AdminAuthenticationForm
    template_name = "partners/admin_login.html"
    next_page = reverse_lazy("partner_ui:admin-dashboard")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_staff:
            return redirect("partner_ui:admin-dashboard")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.POST.get("remember_me") != "on":
            self.request.session.set_expiry(0)
        return response


admin_staff_required = user_passes_test(
    lambda user: user.is_active and user.is_staff,
    login_url="partner_ui:admin-login",
)
