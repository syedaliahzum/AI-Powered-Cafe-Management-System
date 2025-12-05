from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model with role-based access control.
    Extends Django's AbstractUser to add role field.
    """

    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        MANAGER = 'MANAGER', 'Manager'
        EMPLOYEE = 'EMPLOYEE', 'Employee'

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.EMPLOYEE,
        help_text='User role determines access permissions'
    )

    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        """Check if user has admin role"""
        return self.role == self.Role.ADMIN

    @property
    def is_manager(self):
        """Check if user has manager role"""
        return self.role == self.Role.MANAGER

    @property
    def is_employee(self):
        """Check if user has employee role"""
        return self.role == self.Role.EMPLOYEE
