from django.db import models
from django.utils.text import slugify


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "name")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Agent(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        DISABLED = "disabled", "Disabled"

    class ModelPolicy(models.TextChoices):
        SMART = "smart", "Smart routing"
        FIXED = "fixed", "Fixed model"

    class AutonomyLevel(models.TextChoices):
        RESTRICTED = "restricted", "Restricted"
        STANDARD = "standard", "Standard"
        APPROVAL_REQUIRED = "approval_required", "Approval required"

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="agents"
    )
    role = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    responsibilities = models.JSONField(default=list, blank=True)
    allowed_tools = models.JSONField(default=list, blank=True)
    model_policy = models.CharField(
        max_length=12, choices=ModelPolicy.choices, default=ModelPolicy.SMART
    )
    preferred_model = models.CharField(max_length=120, blank=True)
    autonomy_level = models.CharField(
        max_length=20,
        choices=AutonomyLevel.choices,
        default=AutonomyLevel.RESTRICTED,
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("department__sort_order", "name")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.department.name})"
