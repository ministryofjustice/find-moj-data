import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("home", "0004_basketitem_project_name"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Basket",
            new_name="Selection",
        ),
        migrations.RenameModel(
            old_name="BasketItem",
            new_name="SelectionItem",
        ),
        migrations.RenameField(
            model_name="selectionitem",
            old_name="basket",
            new_name="selection",
        ),
        migrations.AlterField(
            model_name="selection",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="selection",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterModelOptions(
            name="selection",
            options={"verbose_name_plural": "selections"},
        ),
    ]
