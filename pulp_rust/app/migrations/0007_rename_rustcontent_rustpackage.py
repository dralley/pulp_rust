from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("rust", "0006_rustdistribution_cargo_auth_required"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="RustContent",
            new_name="RustPackage",
        ),
        migrations.AlterField(
            model_name="rustdependency",
            name="content",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="dependencies",
                to="rust.rustpackage",
            ),
        ),
    ]
