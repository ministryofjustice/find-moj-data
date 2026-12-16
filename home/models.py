from django.conf import settings
from django.db import models


class Selection(models.Model):
    """Stores a user's dataset selections for processing."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="selection")
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "selections"

    def __str__(self):
        return f"Selection for {self.user.email}"


class SelectionItem(models.Model):
    """An individual dataset added to a user's selection."""

    selection = models.ForeignKey(Selection, on_delete=models.CASCADE, related_name="items")
    dataset_urn = models.CharField(max_length=250, help_text="GraphQL URN identifier for the dataset")
    dataset_name = models.CharField(max_length=250, help_text="Display name of the dataset")
    dataset_type = models.CharField(
        max_length=50,
        default="table",
        help_text="Type of dataset (table, dashboard, database, etc.)",
    )
    added_at = models.DateTimeField(auto_now_add=True)
    project_name = models.CharField(
        max_length=250,
        blank=True,
        help_text="Project this dataset will be added to when the selection is processed",
    )

    class Meta:
        unique_together = ("selection", "dataset_urn")
        ordering = ["-added_at"]

    def __str__(self):
        return f"{self.dataset_name} (in {self.selection.user.email}'s selection)"
