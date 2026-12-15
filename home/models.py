from django.conf import settings
from django.db import models


class Basket(models.Model):
    """Stores a user's dataset selections for processing."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="basket")
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "baskets"

    def __str__(self):
        return f"Basket for {self.user.email}"


class BasketItem(models.Model):
    """An individual dataset added to a user's basket."""

    basket = models.ForeignKey(Basket, on_delete=models.CASCADE, related_name="items")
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
        unique_together = ("basket", "dataset_urn")
        ordering = ["-added_at"]

    def __str__(self):
        return f"{self.dataset_name} (in {self.basket.user.email}'s basket)"
