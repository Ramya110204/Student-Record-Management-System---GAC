from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User


@receiver(post_save, sender=User)
def sync_user_role_group(sender, instance: User, raw: bool, **kwargs):
    """Automatically keep Django Group membership aligned with User.role."""
    if raw:
        return
    if instance.is_superuser and instance.role != User.Role.SUPER_ADMIN:
        User.objects.filter(pk=instance.pk).update(role=User.Role.SUPER_ADMIN)
        instance.role = User.Role.SUPER_ADMIN
    instance.sync_role_group()
