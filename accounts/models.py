from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower

class UserManager(BaseUserManager):
    use_in_migrations = True

    @staticmethod
    def canonical_email(email):
        return email.strip().lower()

    def get_by_natural_key(self, username):
        return self.get(email=self.canonical_email(username))

    def create_user(self, email, password=None, **extra_fields):
        if not email or not email.strip():
            raise ValueError('Email is required.')
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        user = self.model(email=self.canonical_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields['is_staff'] is not True or extra_fields['is_superuser'] is not True:
            raise ValueError('Superuser requires staff and superuser flags.')
        return self.create_user(email, password, **extra_fields)

class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower('email'), name='accounts_email_lower_unique')]

    def save(self, *args, **kwargs):
        self.email = UserManager.canonical_email(self.email)
        super().save(*args, **kwargs)


class AuthThrottle(models.Model):
    """Fixed-window request counters; keyed by a salted digest, not raw email/IP."""
    key = models.CharField(max_length=64, primary_key=True)
    window = models.PositiveBigIntegerField()
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)
