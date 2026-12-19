from django import forms

from .models import Partner


class AdminPartnerEditForm(forms.ModelForm):
    class Meta:
        model = Partner
        fields = (
            "nama_usaha",
            "kategori_usaha",
            "deskripsi_usaha",
            "alamat_usaha",
            "nomor_telepon_usaha",
            "email_usaha",
            "penanggung_jawab_nama",
            "penanggung_jawab_nik",
            "tempat_lahir",
            "tanggal_lahir",
            "profil_usaha",
        )
        labels = {
            "nama_usaha": "Nama usaha",
            "kategori_usaha": "Kategori usaha",
            "deskripsi_usaha": "Deskripsi usaha",
            "alamat_usaha": "Alamat usaha",
            "nomor_telepon_usaha": "Nomor telepon usaha",
            "email_usaha": "Email usaha",
            "penanggung_jawab_nama": "Nama penanggung jawab",
            "penanggung_jawab_nik": "NIK",
            "tempat_lahir": "Tempat lahir",
            "tanggal_lahir": "Tanggal lahir",
            "profil_usaha": "Profil usaha",
        }
        widgets = {
            "deskripsi_usaha": forms.Textarea(attrs={"rows": 4}),
            "tanggal_lahir": forms.DateInput(attrs={"type": "date"}),
            "profil_usaha": forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "admin-form-control"
        self.fields["penanggung_jawab_nama"].initial = (
            self.instance.penanggung_jawab_nama or self.instance.nama_lengkap
        )
        self.fields["penanggung_jawab_nik"].initial = (
            self.instance.penanggung_jawab_nik or self.instance.nik
        )
        self.fields["profil_usaha"].required = False
