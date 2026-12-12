from django.conf import settings
from django.db import models


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    investment = models.ForeignKey("portfolio.Investment", on_delete=models.CASCADE, null=True, blank=True)
    kind = models.CharField(max_length=20)  # price | maturity | performance | milestone
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    key = models.CharField(max_length=120)  # the same event is only ever announced once
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="one_notification_per_event")]
