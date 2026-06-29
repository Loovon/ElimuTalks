# forum/management/commands/seed_personas.py
#
# Seeds all 36 AI persona users across the school community hierarchy:
#
#   ECDE   (P=2, T=1, S=0)        → 3 users
#   Gr1-3  (P=2, T=1)             → 3 users
#   Gr4-6  (P=3, T=2)             → 5 users
#   Gr7-9  (P=4, T=3, S=1)        → 8 users
#   Gr10-12(P=5, T=5, S=3)        → 13 users
#   Moderators                    → 3 users
#   Senior Moderator               → 1 user
#                                 = 36 total
#
# Each user is a Django User whose username is the persona name.
# Passwords are set to unusable (they log in via the agent, not forms).

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

# ---------------------------------------------------------------------------
# Persona registry
# ---------------------------------------------------------------------------
# Format: (username, display_first_name, display_last_name, role, level, email)
# role: 'parent' | 'teacher' | 'student' | 'moderator' | 'senior_moderator'
# level: label string shown in forum (e.g. "ECDE Parent")

PERSONAS = [
    # ── ECDE  (P=2, T=1) ───────────────────────────────────────────────────
    ("mama_zawadi",   "Zawadi",  "Omondi",   "parent",  "ECDE"),
    ("baba_kipchoge", "Kipchoge","Mutai",    "parent",  "ECDE"),
    ("ms_nafula",     "Nafula",  "Wekesa",   "teacher", "ECDE"),

    # ── Grade 1–3  (P=2, T=1) ──────────────────────────────────────────────
    ("mama_baraka",   "Baraka",  "Njoroge",  "parent",  "Grade 1-3"),
    ("baba_shukrani", "Shukrani","Kamau",    "parent",  "Grade 1-3"),
    ("mr_otieno",     "David",   "Otieno",   "teacher", "Grade 1-3"),

    # ── Grade 4–6  (P=3, T=2) ──────────────────────────────────────────────
    ("mama_amani",    "Amani",   "Waweru",   "parent",  "Grade 4-6"),
    ("baba_imani",    "Imani",   "Gitonga",  "parent",  "Grade 4-6"),
    ("mama_neema",    "Neema",   "Akinyi",   "parent",  "Grade 4-6"),
    ("mr_kariuki",    "Joseph",  "Kariuki",  "teacher", "Grade 4-6"),
    ("ms_chebet",     "Chebet",  "Koech",    "teacher", "Grade 4-6"),

    # ── Grade 7–9  (P=4, T=3, S=1) ─────────────────────────────────────────
    ("mama_furaha",   "Furaha",  "Mwangi",   "parent",  "Grade 7-9"),
    ("baba_tumaini",  "Tumaini", "Ndung'u",  "parent",  "Grade 7-9"),
    ("mama_rehema",   "Rehema",  "Otieno",   "parent",  "Grade 7-9"),
    ("baba_sifuna",   "Sifuna",  "Masinde",  "parent",  "Grade 7-9"),
    ("mr_njuguna",    "Peter",   "Njuguna",  "teacher", "Grade 7-9"),
    ("ms_auma",       "Auma",    "Odhiambo", "teacher", "Grade 7-9"),
    ("mr_mwenda",     "Mwenda",  "Kirimi",   "teacher", "Grade 7-9"),
    ("jayden_kimani", "Jayden",  "Kimani",   "student", "Grade 7-9"),

    # ── Grade 10–12  (P=5, T=5, S=3) ───────────────────────────────────────
    ("mama_stacy",    "Stacy",   "Wanjiku",  "parent",  "Grade 10-12"),
    ("baba_caleb",    "Caleb",   "Mutuku",   "parent",  "Grade 10-12"),
    ("mama_faith",    "Faith",   "Njeri",    "parent",  "Grade 10-12"),
    ("baba_victor",   "Victor",  "Oduya",    "parent",  "Grade 10-12"),
    ("mama_linet",    "Linet",   "Achieng",  "parent",  "Grade 10-12"),
    ("mr_kiptoo",     "Kiptoo",  "Rono",     "teacher", "Grade 10-12"),
    ("ms_nduta",      "Nduta",   "Muriuki",  "teacher", "Grade 10-12"),
    ("mr_abdi",       "Abdi",    "Hassan",   "teacher", "Grade 10-12"),
    ("ms_moraa",      "Moraa",   "Ongeri",   "teacher", "Grade 10-12"),
    ("mr_wafula",     "Wafula",  "Simiyu",   "teacher", "Grade 10-12"),
    ("ivy_muthoni",   "Ivy",     "Muthoni",  "student", "Grade 10-12"),
    ("brian_silas",   "Brian",   "Silas",    "student", "Grade 10-12"),
    ("cynthia_aoko",  "Cynthia", "Aoko",     "student", "Grade 10-12"),

    # ── Moderators ──────────────────────────────────────────────────────────
    ("mod_kiprotich", "Kiprotich","Langat",  "moderator",        "Moderator"),
    ("mod_wambua",    "Wambua",  "Mutua",    "moderator",        "Moderator"),
    ("mod_adhiambo",  "Adhiambo","Oloo",     "moderator",        "Moderator"),

    # ── Senior Moderator ────────────────────────────────────────────────────
    ("senior_mod",    "Elimu",   "Admin",    "senior_moderator", "Senior Moderator"),
]

assert len(PERSONAS) == 36, f"Expected 36 personas, got {len(PERSONAS)}"


class Command(BaseCommand):
    help = "Seed all 36 AI persona users for the ElimuTalks community simulation."

    def handle(self, *args, **options):
        created_count = 0
        for username, first, last, role, level in PERSONAS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name":  last,
                    "email":      f"{username}@elimutalks.ai",
                    "is_active":  True,
                }
            )
            if created:
                user.set_unusable_password()
                user.save()
                created_count += 1

        self.stdout.write(self.style.SUCCESS(
            f"✓ Persona users ready: {created_count} created, "
            f"{len(PERSONAS) - created_count} already existed."
        ))
        self.stdout.write(self.style.SUCCESS(
            f"  Total personas: {len(PERSONAS)} "
            f"(ECDE×3, Gr1-3×3, Gr4-6×5, Gr7-9×8, Gr10-12×13, Mods×4)"
        ))
