"""Idempotent synthetic data generation for MediQuick (Pune)."""
import os
import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from batches.models import Batch, Supplier
from customers.models import Customer
from medicines.models import Category, Medicine
from orders.models import Order, OrderDelivery, OrderItem
from prescriptions.models import Prescription

CATEGORIES = [
    "Analgesic", "Antibiotic", "Antacid", "Antihypertensive", "Antidiabetic",
    "Antiseptic", "Cardiovascular", "Digestive", "Respiratory", "Vitamin",
    "Dermatology", "Neurological", "Pediatric", "Ophthalmic", "Supplement",
]
GENERIC_BASES = [
    "Paracetamol", "Ibuprofen", "Amoxicillin", "Cetirizine", "Omeprazole",
    "Metformin", "Atorvastatin", "Losartan", "Azithromycin", "Diclofenac",
    "Pantoprazole", "Levothyroxine", "Amlodipine", "Montelukast",
    "Doxycycline", "Metronidazole", "Salbutamol", "Cefixime", "Ofloxacin",
    "Hydroxyzine", "Gabapentin", "Prednisolone", "Fexofenadine",
    "Rabeprazole", "Clopidogrel", "Metoprolol", "Enalapril", "Glimepiride",
    "Sitagliptin", "Aspirin", "Ciprofloxacin", "Tramadol", "Doloxene",
    "Vitamin D3", "Vitamin C", "Omega 3", "Calcium", "Iron Fumarate",
    "Multivitamin", "Probiotic", "ORS Electrolyte", "Antacid Gel",
    "Betadine", "Soframycin", "Becosules", "Zincovit", "Livonorm",
    "Digene", "Eno", "Moov", "Volini",
]
BRAND_PREFIXES = [
    "Medi", "Pharma", "Life", "Care", "Health", "Nova", "Prime", "Ever",
    "Sun", "Cipla", "Mankind", "Lupin", "DrReddy", "Abbott", "GSK",
]
STRENGTHS = ["250mg", "500mg", "650mg", "10mg", "20mg", "40mg", "100mg",
             "200mg", "5mg", "50mg", "125mg", "15mg", "75mg", "300mg"]
FORMS = ["Tablet", "Capsule", "Syrup", "Injection", "Cream", "Drops",
         "Sachet", "Spray"]
MANUFACTURERS = [
    "Cipla Ltd", "Sun Pharma", "Lupin Ltd", "Dr Reddy's", "Mankind Pharma",
    "Abbott India", "GSK Pharma", "Torrent Pharma", "Zydus Lifesciences",
    "Intas Pharma", "Alkem Labs", "Cadila Pharma",
]
PUNE_AREAS = [
    "Kothrud", "Hinjewadi", "Baner", "Wakad", "Aundh", "Viman Nagar",
    "Koregaon Park", "Hadapsar", "Kharadi", "Pimpri", "Chinchwad",
    "Camp", "Swargate", "Deccan Gymkhana", "Kalyani Nagar", "Magarpatta",
    "Wagholi", "Baner Road", "Karve Nagar", "Warje", "Undri", "NIBM",
]
DOCTORS = [
    "Dr. Priya Sharma", "Dr. Rahul Deshpande", "Dr. Sneha Kulkarni",
    "Dr. Amit Patil", "Dr. Kavita Joshi", "Dr. Vikram Mehta",
    "Dr. Anjali Rao", "Dr. Sameer Khan", "Dr. Neha Verma",
    "Dr. Rohit Pawar",
]
ORDER_STATUSES_WEIGHTED = [
    ("Delivered", 55), ("Shipped", 8), ("Packed", 6), ("Processing", 8),
    ("Confirmed", 8), ("Pending", 10), ("Cancelled", 5),
]


def _weighted_status(rng):
    total = sum(w for _, w in ORDER_STATUSES_WEIGHTED)
    pick = rng.uniform(0, total)
    acc = 0
    for name, w in ORDER_STATUSES_WEIGHTED:
        acc += w
        if pick <= acc:
            return name
    return "Pending"


class Command(BaseCommand):
    help = "Seed MediQuick with realistic synthetic Pune data (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **options):
        seed = options["seed"]
        rng = random.Random(seed)
        self.stdout.write(f"Seeding MediQuick (seed={seed}) ...")

        self._ensure_admin()
        categories = self._ensure_categories()
        suppliers = self._ensure_suppliers(rng)
        medicines = self._ensure_medicines(rng, categories)
        batches = self._ensure_batches(rng, medicines, suppliers)
        customers = self._ensure_customers(rng)
        prescriptions = self._ensure_prescriptions(rng, customers)
        self._ensure_orders(rng, medicines, batches, customers, prescriptions)

        self.stdout.write(self.style.SUCCESS(
            f"Done. Medicines={Medicine.objects.count()} "
            f"Batches={Batch.objects.count()} "
            f"Customers={Customer.objects.count()} "
            f"Prescriptions={Prescription.objects.count()} "
            f"Orders={Order.objects.count()} "
            f"Items={OrderItem.objects.count()}"))

    def _ensure_admin(self):
        User = get_user_model()
        username = os.getenv("MEDIQUICK_ADMIN_USER", "admin")
        password = os.getenv("MEDIQUICK_ADMIN_PASSWORD", "admin123")
        email = os.getenv("MEDIQUICK_ADMIN_EMAIL", "admin@mediquick.local")
        user, created = User.objects.get_or_create(
            username=username, defaults={"email": email})
        if created:
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save()
            self.stdout.write(f"Created admin user '{username}' "
                              "(password from MEDIQUICK_ADMIN_PASSWORD).")

    def _ensure_categories(self):
        objs = []
        for name in CATEGORIES:
            obj, _ = Category.objects.get_or_create(name=name)
            objs.append(obj)
        return objs

    def _ensure_suppliers(self, rng):
        objs = []
        for i in range(40):
            name = f"PunePharma Supply {i + 1:02d}"
            obj, _ = Supplier.objects.get_or_create(
                name=name,
                defaults={
                    "email": f"sales{i+1}@punepharma.example",
                    "phone": f"98{rng.randint(10000000, 99999999)}",
                    "city": "Pune",
                    "address": f"Industrial Estate Phase {i % 8 + 1}, Pune",
                },
            )
            objs.append(obj)
        return objs

    def _ensure_medicines(self, rng, categories):
        existing = list(Medicine.objects.all())
        if len(existing) >= 1500:
            return existing
        to_create = []
        used = {(m.name, m.brand, m.generic_name) for m in existing}
        idx = 0
        attempts = 0
        while len(to_create) + len(existing) < 1500 and attempts < 30000:
            attempts += 1
            idx += 1
            generic = rng.choice(GENERIC_BASES)
            strength = rng.choice(STRENGTHS)
            form = rng.choice(FORMS)
            brand = rng.choice(BRAND_PREFIXES)
            variant = rng.choice(["", " Plus", " Forte", " SR", " XR",
                                  " Kids", " Advance"])
            name = f"{generic} {strength} {form}{variant}"
            key = (name, f"{brand}{idx % 97}", generic)
            if key in used:
                continue
            used.add(key)
            price = Decimal(str(round(rng.uniform(12, 950), 2)))
            to_create.append(Medicine(
                name=name, generic_name=generic,
                brand=f"{brand}{rng.randint(1, 99)}",
                category=rng.choice(categories),
                description=f"{generic} {strength} {form.lower()} - "
                            "synthetic catalogue entry for Pune pharmacy.",
                manufacturer=rng.choice(MANUFACTURERS),
                prescription_required=rng.random() < 0.38,
                unit_price=price,
                min_stock_level=rng.randint(5, 60),
                status="Active" if rng.random() < 0.94 else "Inactive",
                sku=f"MED-{idx:05d}",
            ))
        Medicine.objects.bulk_create(to_create, ignore_conflicts=True)
        return list(Medicine.objects.all())

    def _ensure_batches(self, rng, medicines, suppliers):
        if Batch.objects.count() >= 1500:
            return list(Batch.objects.all())
        to_create = []
        target = 3000
        today = date.today()
        # Round-robin over a shuffled medicine list guarantees every
        # medicine has sellable batches (no medicine is left batch-less).
        shuffled = medicines[:]
        rng.shuffle(shuffled)
        batch_medicines = [shuffled[i % len(shuffled)] for i in range(target)]
        for i, med in enumerate(batch_medicines):
            mfg = today - timedelta(days=rng.randint(30, 700))
            # ~6% expired historically, ~3% missing expiry (quarantined raw)
            roll = rng.random()
            if roll < 0.03:
                expiry = None
            elif roll < 0.09:
                expiry = today - timedelta(days=rng.randint(1, 180))
            else:
                expiry = today + timedelta(days=rng.randint(15, 900))
            selling = med.unit_price
            to_create.append(Batch(
                medicine=med, supplier=rng.choice(suppliers),
                batch_number=f"B-{med.id:04d}-{i:05d}",
                manufacturing_date=mfg, expiry_date=expiry,
                quantity=rng.randint(20, 400),
                purchase_price=(selling * Decimal("0.62")).quantize(
                    Decimal("0.01")),
                selling_price=selling,
            ))
        Batch.objects.bulk_create(to_create, ignore_conflicts=True)
        return list(Batch.objects.all())

    def _ensure_customers(self, rng):
        if Customer.objects.count() >= 500:
            return list(Customer.objects.all())
        first = ["Aarav", "Vihaan", "Ananya", "Diya", "Kabir", "Ishita",
                 "Aditya", "Sana", "Rohan", "Meera", "Nikhil", "Pooja",
                 "Sahil", "Ritu", "Varun", "Kavya", "Manish", "Sneha",
                 "Pranav", "Shruti", "Omkar", "Neha", "Akash", "Divya",
                 "Rahul", "Priya", "Vikram", "Ashwini", "Sachin", "Mansi"]
        last = ["Sharma", "Patil", "Deshpande", "Kulkarni", "Joshi",
                "Mehta", "Khan", "Verma", "Pawar", "Rao", "Gupta",
                "Shinde", "More", "Chavan", "Jadhav", "Kale", "Nair",
                "Iyer", "Pandit", "Bhosale"]
        to_create = []
        for i in range(550):
            name = f"{rng.choice(first)} {rng.choice(last)}"
            to_create.append(Customer(
                name=name,
                email=f"customer{i+1}@example.in",
                phone=f"97{rng.randint(10000000, 99999999)}",
                address=f"{rng.randint(1, 900)}, {rng.choice(PUNE_AREAS)}, Pune",
                city="Pune",
                postal_code=f"411{rng.randint(10, 99):02d}",
            ))
        Customer.objects.bulk_create(to_create, ignore_conflicts=True)
        return list(Customer.objects.all())

    def _ensure_prescriptions(self, rng, customers):
        if Prescription.objects.count() >= 1000:
            return list(Prescription.objects.all())
        to_create = []
        today = date.today()
        for i in range(1100):
            issue = today - timedelta(days=rng.randint(0, 320))
            expiry = issue + timedelta(days=rng.randint(30, 365))
            roll = rng.random()
            status = "Verified" if roll < 0.78 else (
                "Pending" if roll < 0.90 else "Rejected")
            to_create.append(Prescription(
                customer=rng.choice(customers),
                prescription_number=f"RX-PUN-{issue.year}-{100000 + i:06d}"[:17]
                if False else f"RX-PUN-{issue.year}-{i+1:06d}",
                doctor_name=rng.choice(DOCTORS),
                issue_date=issue, expiry_date=expiry, status=status,
                notes="Synthetic prescription for academic project.",
            ))
        # Numbers must be unique per year+seq; bulk ignore conflicts is safe
        # because seq is unique within generation.
        Prescription.objects.bulk_create(to_create, ignore_conflicts=True)
        return list(Prescription.objects.all())

    def _ensure_orders(self, rng, medicines, batches, customers, prescriptions):
        if Order.objects.count() >= 6500:
            return
        today = date.today()
        rx_medicines = [m for m in medicines if m.prescription_required
                        and m.status == "Active"]
        otc_medicines = [m for m in medicines if not m.prescription_required
                         and m.status == "Active"]
        # Verified prescriptions by customer for compliant order generation
        verified_by_customer = {}
        for rx in prescriptions:
            if rx.status == "Verified":
                verified_by_customer.setdefault(rx.customer_id, []).append(rx)

        # Batch pool per medicine, FEFO-sorted, mutable quantities in memory
        batch_pool = {}
        for b in batches:
            batch_pool.setdefault(b.medicine_id, []).append(b)
        for lst in batch_pool.values():
            lst.sort(key=lambda b: (b.expiry_date is None,
                                    b.expiry_date or date.max, b.id))
        simulated_qty = {b.id: b.quantity for b in batches}

        def allocate(med, qty_needed, order_day):
            """Return list[(batch, take)] FEFO excluding expired at order_day."""
            allocs, remaining = [], qty_needed
            for b in batch_pool.get(med.id, []):
                if remaining <= 0:
                    break
                if b.expiry_date is None or b.expiry_date < order_day:
                    continue
                avail = simulated_qty[b.id]
                if avail <= 0:
                    continue
                take = min(avail, remaining)
                allocs.append((b, take))
                simulated_qty[b.id] -= take
                remaining -= take
            return allocs, remaining

        orders_to_create, items_to_create, deliveries = [], [], []
        violation_scenarios_left = 60  # controlled synthetic test scenarios

        for n in range(1, 200001):
            if len(orders_to_create) >= 6500:
                break
            customer = rng.choice(customers)
            placed_day = today - timedelta(days=rng.randint(0, 364))
            placed_at = timezone.make_aware(
                __import__("datetime").datetime.combine(
                    placed_day,
                    __import__("datetime").time(
                        rng.randint(8, 20), rng.randint(0, 59))))
            is_violation_scenario = (
                violation_scenarios_left > 0 and n % 89 == 0)
            use_rx_medicine = rng.random() < 0.42
            med = (rng.choice(rx_medicines) if use_rx_medicine
                   else rng.choice(otc_medicines))
            qty = rng.randint(1, 6)
            allocs, remaining = allocate(med, qty, placed_day)
            if remaining > 0 or not allocs:
                continue

            prescription = None
            notes = ""
            if med.prescription_required:
                candidates = [
                    r for r in verified_by_customer.get(customer.id, [])
                    if r.issue_date <= placed_day <= r.expiry_date
                ]
                if candidates and not is_violation_scenario:
                    prescription = rng.choice(candidates)
                elif is_violation_scenario:
                    notes = ("[SYNTHETIC TEST SCENARIO] Historically recorded "
                             "without valid prescription - for compliance "
                             "detection testing only.")
                    violation_scenarios_left -= 1
                else:
                    # Fall back to an OTC medicine to keep order compliant
                    med2 = rng.choice(otc_medicines)
                    allocs2, rem2 = allocate(med2, qty, placed_day)
                    if rem2 > 0 or not allocs2:
                        continue
                    med, allocs = med2, allocs2

            status = _weighted_status(rng)
            if placed_day > today - timedelta(days=7) and status == "Delivered":
                status = "Pending"
            total = sum(med.unit_price * take for _, take in allocs)
            order = Order(
                customer=customer, prescription=prescription,
                order_number=f"MQ-{placed_day:%Y%m%d}-{n:06d}",
                status=status, subtotal=total, total=total,
                notes=notes, placed_at=placed_at,
                delivered_at=(placed_at + timedelta(days=rng.randint(1, 4)))
                if status == "Delivered" else None,
            )
            orders_to_create.append(order)
            # Items/deliveries attached after bulk_create assigns ids below
            order._pending_allocs = allocs
            order._pending_med = med

        Order.objects.bulk_create(orders_to_create, ignore_conflicts=True)
        # Re-fetch created orders (bulk_create may not return ids on SQLite
        # in older Django; Django 5 does, but be safe by order_number map)
        created = {o.order_number: o for o in Order.objects.filter(
            order_number__in=[o.order_number for o in orders_to_create])}
        for order in orders_to_create:
            real = created.get(order.order_number)
            if real is None:
                continue
            med = order._pending_med
            for batch, take in order._pending_allocs:
                items_to_create.append(OrderItem(
                    order=real, medicine=med, batch=batch, quantity=take,
                    unit_price=med.unit_price,
                    total_price=med.unit_price * take))
            if order.status in ("Delivered", "Shipped", "Packed"):
                placed_day = order.placed_at.date()
                actual = (placed_day + timedelta(days=rng.randint(1, 5))
                          if order.status == "Delivered" else None)
                deliveries.append(OrderDelivery(
                    order=real, courier=rng.choice(
                        ["Delhivery", "BlueDart", "Ecom Express",
                         "Shadowfax"]),
                    tracking_number=f"TRK{real.id:08d}",
                    planned_delivery_date=placed_day + timedelta(days=3),
                    actual_delivery_date=actual,
                    status="Delivered" if actual else "In transit"))
            del order._pending_allocs, order._pending_med
        OrderItem.objects.bulk_create(items_to_create, ignore_conflicts=True)
        OrderDelivery.objects.bulk_create(deliveries, ignore_conflicts=True)

        # Persist simulated stock deductions
        batch_updates = [Batch(id=bid, quantity=q)
                         for bid, q in simulated_qty.items()]
        Batch.objects.bulk_update(batch_updates, ["quantity"])
