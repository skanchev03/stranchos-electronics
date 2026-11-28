from django.db import migrations


def create_default_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')

    database = schema_editor.connection.alias

    group_names = ['Customer', 'Staff']

    for group_name in group_names:
        Group.objects.using(database).get_or_create(
            name=group_name
        )


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_alter_user_email_profile'),
    ]

    operations = [
        migrations.RunPython(
            create_default_groups,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
