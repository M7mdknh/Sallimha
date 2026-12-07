"""The car catalogue behind the make and model lists (ADR-0015). Loaded from ops/data by a data migration; the
ticket stores the chosen names as text, so a later catalogue change never rewrites a ticket."""

from django.db import models


class VehicleMake(models.Model):
    name_en = models.CharField(max_length=60, unique=True)
    name_ar = models.CharField(max_length=60, blank=True, help_text="Only where a verified Arabic name exists")
    aliases = models.JSONField(default=list, blank=True, help_text="Search-only spellings, never displayed")

    class Meta:
        ordering = ["name_en"]

    def label(self, lang: str) -> str:
        return self.name_ar if lang == "ar" and self.name_ar else self.name_en


class VehicleModel(models.Model):
    make = models.ForeignKey(VehicleMake, on_delete=models.CASCADE, related_name="models")
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["make", "name"], name="uniq_vehicle_model_per_make")]
