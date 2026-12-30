import re
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.validators import FileExtensionValidator, validate_email
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers

from . import m2_client
from .models import Partner
from .passwords import encrypt_password, password_rule_error
from .validators import (
    MSG_EMAIL_TIDAK_VALID,
    email_format_message,
    validate_image_document,
    validate_nik,
    validate_phone,
    validate_strong_password,
    validate_usia_minimal,
)

User = get_user_model()


class EmailField(serializers.EmailField):
    """EmailField dengan pesan khusus kalau tanda @ tidak ada."""

    default_error_messages = {'invalid': MSG_EMAIL_TIDAK_VALID}

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if '@' not in value:
            raise serializers.ValidationError(email_format_message(value), code='invalid')
        return value


def _copy_upload(file):
    """Salinan berkas unggahan. Satu berkas tidak bisa disimpan ke dua kolom,
    karena berkas sementara dipindahkan saat disimpan pertama kali."""
    file.seek(0)
    copy = SimpleUploadedFile(file.name, file.read(), content_type=file.content_type)
    file.seek(0)
    return copy


def _validate_identity_file(file, label):
    """Berkas identitas: maksimal 5 MB, dan kalau bukan PDF harus benar-benar gambar."""
    if not file:
        return file
    if file.size > 5 * 1024 * 1024:
        raise serializers.ValidationError('Ukuran dokumen melebihi 5 MB.')
    if not file.name.lower().endswith('.pdf'):
        try:
            serializers.ImageField().to_internal_value(file)
        except (serializers.ValidationError, DjangoValidationError) as exc:
            raise serializers.ValidationError(
                f'Format berkas {label} harus berupa gambar JPG atau PNG.') from exc
        file.seek(0)
    return file


def partner_email_registered(email, exclude_pk=None):
    """Email sudah dipakai partner lain, sebagai email usaha atau email akun."""
    return (
        Partner.objects.filter(Q(email_usaha__iexact=email) | Q(email_akun__iexact=email))
        .exclude(pk=exclude_pk)
        .exists()
    )


def account_email_registered(email):
    """Email akun tidak boleh sama dengan email usaha atau akun partner lain."""
    if partner_email_registered(email):
        return True
    try:
        from django.db import connection
        return (
            'auth_user' in connection.introspection.table_names()
            and User.objects.filter(email__iexact=email).exists()
        )
    except Exception:
        return False


class PartnerRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        allow_null=True,
        trim_whitespace=False,
    )
    email_usaha = EmailField(
        validators=[],
        error_messages={
            'blank': 'Email usaha wajib diisi.',
            'required': 'Email usaha wajib diisi.',
        },
    )
    confirm_password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    account_email = EmailField(required=False, allow_blank=True, write_only=True)
    complete_registration = serializers.BooleanField(required=False, default=False, write_only=True)
    nama_lengkap = serializers.CharField(required=False, allow_blank=True, max_length=255)
    nik = serializers.CharField(required=False, allow_blank=True, max_length=16)
    ktp = serializers.FileField(
        required=False,
        allow_null=True,
        validators=[FileExtensionValidator(['png', 'jpg', 'jpeg', 'pdf'])],
    )
    foto_pemegang_ktp = serializers.FileField(
        required=False,
        allow_null=True,
        validators=[FileExtensionValidator(['png', 'jpg', 'jpeg', 'pdf'])],
    )
    penanggung_jawab_nik = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    foto_ktp = serializers.ImageField(
        required=False,
        allow_null=True,
        error_messages={'invalid_image': 'Format berkas foto KTP harus berupa gambar JPG atau PNG.'},
    )
    foto_memegang_ktp = serializers.ImageField(
        required=False,
        allow_null=True,
        error_messages={'invalid_image': 'Format berkas foto selfie KTP harus berupa gambar JPG atau PNG.'},
    )
    profil_usaha = serializers.ImageField(
        required=False,
        allow_null=True,
        error_messages={'invalid_image': 'Format berkas profil usaha harus berupa gambar JPG atau PNG.'},
    )
    rejection_reason = serializers.CharField(
        source='alasan_penolakan',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Partner
        fields = [
            'id',
            'unit_usaha_id',
            'nama_usaha',
            'kategori_usaha',
            'deskripsi_usaha',
            'alamat_usaha',
            'nomor_telepon_usaha',
            'email_usaha',
            'profil_usaha',
            'penanggung_jawab_nama',
            'penanggung_jawab_nik',
            'nama_lengkap',
            'nik',
            'tempat_lahir',
            'tanggal_lahir',
            'foto_ktp',
            'foto_memegang_ktp',
            'ktp',
            'foto_pemegang_ktp',
            'complete_registration',
            'account_email',
            'password',
            'confirm_password',
            'status',
            'alasan_penolakan',
            'rejection_reason',
            'alasan_penangguhan',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'status',
            'alasan_penolakan',
            'rejection_reason',
            'alasan_penangguhan',
            'created_at',
            'updated_at',
        ]

    # Berkas identitas tidak pernah dikirim balik dalam respons. Hanya admin M3
    # yang boleh melihatnya, lewat signed URL di API admin.
    IDENTITY_FILE_FIELDS = ('ktp', 'foto_pemegang_ktp', 'foto_ktp', 'foto_memegang_ktp')

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field in self.IDENTITY_FILE_FIELDS:
            data.pop(field, None)
        if instance.status == Partner.StatusPendaftaran.DITOLAK:
            reason = instance.alasan_penolakan or 'Pendaftaran ditolak oleh administrator.'
            data['alasan_penolakan'] = reason
            data['rejection_reason'] = reason
        else:
            data['alasan_penolakan'] = None
            data['rejection_reason'] = None
        return data

    def validate_email_usaha(self, value):
        try:
            validate_email(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(email_format_message(value)) from exc

        normalized_email = value.lower()
        if partner_email_registered(normalized_email, self.instance.pk if self.instance else None):
            raise serializers.ValidationError('Email sudah terdaftar.')
        return normalized_email

    def validate_nomor_telepon_usaha(self, value):
        return validate_phone(value)

    def validate_penanggung_jawab_nik(self, value):
        if value is None or not str(value).strip():
            return value
        return validate_nik(value)

    def validate_nik(self, value):
        if not value:
            return value
        cleaned = validate_nik(value)
        duplicate_qs = Partner.objects.filter(nik=cleaned)
        if self.instance:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise serializers.ValidationError('NIK sudah terdaftar.')
        return cleaned

    def validate_foto_ktp(self, value):
        if value:
            return validate_image_document(value, field_label='foto KTP', max_size_mb=5)
        return value

    def validate_foto_memegang_ktp(self, value):
        if value:
            return validate_image_document(value, field_label='foto selfie KTP', max_size_mb=5)
        return value

    def validate_profil_usaha(self, value):
        if value:
            return validate_image_document(value, field_label='profil usaha', max_size_mb=5)
        return value

    def validate_ktp(self, value):
        return _validate_identity_file(value, 'foto KTP')

    def validate_foto_pemegang_ktp(self, value):
        return _validate_identity_file(value, 'foto selfie KTP')

    def validate_password(self, value):
        if value:
            return validate_strong_password(value)
        return value

    def validate_tanggal_lahir(self, value):
        return validate_usia_minimal(value)

    def validate_unit_usaha_id(self, value):
        """K-02: unit usaha harus ada dan aktif di M2. Boleh kosong.

        Kalau M2 tidak bisa dihubungi, nilai tetap diterima supaya pendaftaran
        tidak terhenti karena modul lain.
        """
        if value is None:
            return value
        try:
            unit = m2_client.get_unit_usaha(value)
        except m2_client.M2Unavailable:
            return value
        if unit is None:
            raise serializers.ValidationError('Unit usaha tidak ditemukan atau tidak aktif.')
        return value

    def validate(self, attrs):
        if attrs.get('complete_registration'):
            required_fields = (
                'nama_lengkap',
                'nik',
                'tempat_lahir',
                'tanggal_lahir',
                'ktp',
                'foto_pemegang_ktp',
                'account_email',
                'password',
                'confirm_password',
            )
            errors = {
                field: ['Bagian ini wajib diisi.']
                for field in required_fields
                if not attrs.get(field)
            }
            if errors:
                raise serializers.ValidationError(errors)

        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')
        if password and confirm_password is not None and confirm_password != password:
            raise serializers.ValidationError({
                'confirm_password': ['Konfirmasi password tidak sesuai.'],
            })

        # Aturan password M1 (T22): maks 72 byte dan tidak sama dengan email akun.
        if password:
            rule_error = password_rule_error(
                password, emails=(attrs.get('account_email'), attrs.get('email_usaha'))
            )
            if rule_error:
                raise serializers.ValidationError({'password': [rule_error]})

        email = attrs.get('account_email')
        if email:
            if account_email_registered(email):
                raise serializers.ValidationError({
                    'account_email': ['Email sudah terdaftar.'],
                })

        if attrs.get('nama_lengkap'):
            attrs.setdefault('penanggung_jawab_nama', attrs['nama_lengkap'])
        if attrs.get('nik'):
            attrs.setdefault('penanggung_jawab_nik', attrs['nik'])
        if attrs.get('ktp') and not attrs.get('foto_ktp'):
            attrs['foto_ktp'] = _copy_upload(attrs['ktp'])
        if attrs.get('foto_pemegang_ktp') and not attrs.get('foto_memegang_ktp'):
            attrs['foto_memegang_ktp'] = _copy_upload(attrs['foto_pemegang_ktp'])
        if attrs.get('penanggung_jawab_nama'):
            attrs.setdefault('nama_lengkap', attrs['penanggung_jawab_nama'])
        if attrs.get('penanggung_jawab_nik'):
            attrs.setdefault('nik', attrs['penanggung_jawab_nik'])

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('complete_registration', None)
        account_email = validated_data.pop('account_email', '').lower()
        validated_data['email_akun'] = account_email or None
        password = validated_data.pop('password', None)
        validated_data.pop('confirm_password', None)
        validated_data['status'] = Partner.StatusPendaftaran.PENDING

        if password:
            # Disimpan terenkripsi sampai akun M1 dibuat saat approve (T22).
            validated_data['password_encrypted'] = encrypt_password(password)

        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            validated_data['user'] = request.user
        elif account_email and password:
            try:
                from django.db import connection
                if 'auth_user' in connection.introspection.table_names():
                    validated_data['user'] = User.objects.create_user(
                        username=f'partner_{uuid4().hex}',
                        email=account_email,
                        first_name=validated_data.get('nama_lengkap', ''),
                        password=password,
                    )
            except Exception:
                pass

        return super().create(validated_data)
