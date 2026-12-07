"""Custom UserManager for email-based User creation and normalization."""

from django.contrib.auth.base_user import BaseUserManager

from core.validators import normalize_email_address


class UserManager(BaseUserManager):
    """Manager for accounts.User using normalized lowercase email as identifier."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        """Strip whitespace and lowercase the entire email consistently."""
        if email is None:
            return ""
        return str(email).strip().lower()

    def _create_user(self, email, password, **extra_fields):
        normalized_email = normalize_email_address(email)
        user = self.model(email=normalized_email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Create and save a standard non-staff, non-superuser account."""
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", "individual")

        if extra_fields.get("is_staff") is True:
            raise ValueError("Regular users must not be created with is_staff=True.")
        if extra_fields.get("is_superuser") is True:
            raise ValueError("Regular users must not be created with is_superuser=True.")
        if extra_fields.get("role") == "admin":
            raise ValueError("Regular users must not be created with role='admin'.")

        return self._create_user(email=email, password=password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """Create and save a superuser account requiring an explicit password."""
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_email_verified", True)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "admin")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        if not password or not str(password).strip():
            raise ValueError("Superuser must have a non-empty password.")

        return self._create_user(email=email, password=password, **extra_fields)
