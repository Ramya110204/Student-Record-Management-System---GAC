from django.core.cache import cache
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import SystemSetting, User


@receiver(post_save, sender=User)
def sync_user_role_group(sender, instance: User, created: bool, raw: bool, update_fields=None, **kwargs):
    """Keep Django Group membership aligned with User.role without running on login last_login updates."""
    if raw:
        return
    if not created and update_fields is not None:
        fields = set(update_fields)
        if not fields.intersection({"role", "is_superuser"}):
            return
    if instance.is_superuser and instance.role != User.Role.SUPER_ADMIN:
        User.objects.filter(pk=instance.pk).update(role=User.Role.SUPER_ADMIN)
        instance.role = User.Role.SUPER_ADMIN
    instance.sync_role_group()


@receiver(post_save, sender=SystemSetting)
def invalidate_system_setting_cache(sender, **kwargs):
    """Clear cached institution settings whenever SystemSetting is updated."""
    cache.delete("srms_system_setting")
