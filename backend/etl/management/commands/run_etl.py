"""Management command: python manage.py run_etl [--fallback]"""
from django.core.management.base import BaseCommand

from etl.pipeline import run_pipeline


class Command(BaseCommand):
    help = ("Run the Nager.Date holiday ETL pipeline (idempotent). "
            "Use --fallback to load data/raw/holidays_fallback.csv.")

    def add_arguments(self, parser):
        parser.add_argument("--fallback", action="store_true",
                            help="Force the documented CSV fallback")

    def handle(self, *args, **options):
        result = run_pipeline(use_fallback=options["fallback"])
        self.stdout.write(self.style.SUCCESS(
            f"ETL complete via {result['source']}: "
            f"rows={result['rows']} created={result['created']} "
            f"updated={result['updated']}"))
