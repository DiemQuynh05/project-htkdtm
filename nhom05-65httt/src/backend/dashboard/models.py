from django.conf import settings
from django.db import models


class TrainingProgramReview(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Chưa thẩm định"
        IN_REVIEW = "in_review", "Đang thẩm định"
        APPROVED = "approved", "Đã thẩm định"
        NEEDS_REVISION = "needs_revision", "Cần chỉnh sửa"

    program_key = models.SlugField(max_length=80, unique=True)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING,
    )
    review_note = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="training_program_reviews",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["program_key"]

    def __str__(self):
        return f"{self.program_key}: {self.get_status_display()}"
