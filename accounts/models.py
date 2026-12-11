from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Organization(models.Model):
    name = models.CharField(max_length=255, unique=True)
    industry = models.CharField(max_length=120, blank=True, default='Technology')
    contact_email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    ROLE_ADMIN = 'Admin'
    ROLE_AUDITOR = 'Auditor'
    ROLE_CLIENT = 'Client'

    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Admin'),
        (ROLE_AUDITOR, 'Auditor'),
        (ROLE_CLIENT, 'Client'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_CLIENT, db_index=True)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
        help_text="Associated client organization (mandatory for Client role)"
    )

    def __str__(self):
        org_name = self.organization.name if self.organization else 'Cross-Org'
        return f"{self.user.username} ({self.role} - {org_name})"

    @property
    def is_admin(self):
        return self.role == self.ROLE_ADMIN or self.user.is_superuser

    @property
    def is_auditor(self):
        return self.role == self.ROLE_AUDITOR

    @property
    def is_client(self):
        return self.role == self.ROLE_CLIENT


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        role = UserProfile.ROLE_ADMIN if instance.is_superuser else UserProfile.ROLE_AUDITOR
        UserProfile.objects.create(user=instance, role=role)
    elif hasattr(instance, 'profile'):
        instance.profile.save()
