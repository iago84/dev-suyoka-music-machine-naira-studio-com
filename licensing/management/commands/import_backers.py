"""Importa backers de Kickstarter desde CSV (idempotente, dry-run por defecto).

Columnas esperadas (cabecera obligatoria):
    email, name, backer_number, pledge_tier, pledge_amount

Uso:
    python manage.py import_backers backers.csv            # dry-run
    python manage.py import_backers backers.csv --apply     # escribe
    python manage.py import_backers backers.csv --apply --redeem  # ademas canjea
"""

from __future__ import annotations

import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Backer
from licensing.models import License


class Command(BaseCommand):
    help = "Importa backers desde un CSV (idempotente, dry-run por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str, help="Ruta al CSV de backers.")
        parser.add_argument("--apply", action="store_true", help="Escribe los cambios.")
        parser.add_argument("--redeem", action="store_true", help="Canjea tambien (crea licencias).")

    def handle(self, *args, **options):
        path = Path(options["csv_path"])
        if not path.exists():
            raise CommandError(f"No existe el fichero: {path}")
        apply = options["apply"]
        redeem = options["redeem"]

        created = updated = skipped = 0
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            required = {"email", "backer_number", "pledge_tier"}
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise CommandError(f"Faltan columnas obligatorias: {', '.join(sorted(missing))}")

            with transaction.atomic():
                for row in reader:
                    email = (row.get("email") or "").strip()
                    number = (row.get("backer_number") or "").strip()
                    tier = (row.get("pledge_tier") or "").strip()
                    if not (email and number and tier):
                        skipped += 1
                        continue
                    if tier not in dict(Backer.PLEDGE_TIERS):
                        self.stderr.write(f"[WARN] tier desconocido '{tier}' ({number}) — omitido.")
                        skipped += 1
                        continue

                    defaults = {
                        "email": email,
                        "name": (row.get("name") or "").strip(),
                        "pledge_tier": tier,
                        "pledge_amount_eur": self._amount(row.get("pledge_amount")),
                        "kickstarter_id": (row.get("kickstarter_id") or "").strip(),
                    }
                    obj = Backer.objects.filter(backer_number=number).first()
                    if obj is None:
                        created += 1
                        if apply:
                            obj = Backer.objects.create(backer_number=number, **defaults)
                    else:
                        updated += 1
                        if apply:
                            for field, value in defaults.items():
                                setattr(obj, field, value)
                            obj.save(update_fields=list(defaults))

                    if apply and redeem and obj is not None and obj.redeemed_at is None:
                        from licensing.views import grant_for_tier
                        from accounts.models import Customer

                        customer, _ = Customer.objects.get_or_create(
                            email=obj.email, defaults={"name": obj.name}
                        )
                        grant_for_tier(obj, customer)
                        from django.utils import timezone

                        obj.customer = customer
                        obj.redeemed_at = timezone.now()
                        obj.save(update_fields=["customer", "redeemed_at"])

                if not apply:
                    transaction.set_rollback(True)

        mode = "APPLY" if apply else "DRY-RUN"
        self.stdout.write(
            self.style.SUCCESS(
                f"[{mode}] backers: {created} nuevos, {updated} actualizados, {skipped} omitidos."
            )
        )
        if not apply:
            self.stdout.write("Nada escrito (usa --apply para persistir).")

    @staticmethod
    def _amount(value) -> str:
        try:
            return str(float(str(value).replace(",", ".")))
        except (TypeError, ValueError):
            return "0"
