"""Holiday model populated by the Nager.Date ETL pipeline."""
from django.db import models


class Holiday(models.Model):
    date = models.DateField(db_index=True)
    local_name = models.CharField(max_length=200)
    name = models.CharField(max_length=200)
    country_code = models.CharField(max_length=2, default="IN")
    global_flag = models.BooleanField(default=True)
    counties = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["date", "name", "country_code"],
                name="uniq_holiday_date_name_country",
            )
        ]
        indexes = [models.Index(fields=["date"], name="idx_holiday_date")]

    def __str__(self):
        return f"{self.date} - {self.name}"
