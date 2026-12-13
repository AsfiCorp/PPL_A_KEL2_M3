"""T22: kolom yang dibutuhkan pembuatan akun partner di M1.

- `m1_user_id`: id akun partner di M1 (null = menunggu akun M1).
- `password_hash` diganti `password_encrypted`. Hash PBKDF2 lama tidak bisa
  dikirim ke M1 (M1 meminta password asli), jadi isinya dikosongkan.
"""
from django.db import migrations, models


def clear_old_hashes(apps, schema_editor):
    Partner = apps.get_model("partners", "Partner")
    Partner.objects.exclude(password_hash__isnull=True).update(password_hash=None)


class Migration(migrations.Migration):

    dependencies = [
        ("partners", "0005_alter_partner_status_alter_partner_user_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="partner",
            name="m1_user_id",
            field=models.IntegerField(blank=True, db_index=True, null=True),
        ),
        migrations.RunPython(clear_old_hashes, migrations.RunPython.noop),
        migrations.RenameField(
            model_name="partner",
            old_name="password_hash",
            new_name="password_encrypted",
        ),
        migrations.AlterField(
            model_name="partner",
            name="password_encrypted",
            field=models.TextField(blank=True, null=True),
        ),
    ]
