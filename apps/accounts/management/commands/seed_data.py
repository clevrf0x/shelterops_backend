from django.core.management.base import BaseCommand
from django.db import transaction
from apps.accounts.models import User
from apps.squads.models import Squad, SquadMembership
from apps.clients.models import Client
from apps.projects.models import Project, ProjectScope
from apps.activity.models import ActivityLog, Comment, Notification


class Command(BaseCommand):
    help = "Seed CyberShelter team (users + squads only)"

    def handle(self, *args, **kwargs):
        self.stdout.write("Wiping existing data...")
        ActivityLog.objects.all().delete()
        Comment.objects.all().delete()
        Notification.objects.all().delete()
        ProjectScope.objects.all().delete()
        Project.objects.all().delete()
        SquadMembership.objects.all().delete()
        Squad.objects.all().delete()
        Client.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()

        self.stdout.write("Seeding CyberShelter team...")

        with transaction.atomic():
            self.create_users()
            self.create_squads()

        self.stdout.write(self.style.SUCCESS("CyberShelter team seeded successfully!"))
        self.stdout.write(f"  Users: {User.objects.filter(is_superuser=False).count()}")
        self.stdout.write(f"  Squads: {Squad.objects.count()}")

    def create_users(self):
        self.stdout.write("Creating 17 CyberShelter users...")

        users_data = [
            # C-Suite
            {"email": "ik@cybershelter.com", "first_name": "Illyas", "last_name": "Kooliyankal", "role": User.Role.C_SUITE, "job_position": "CEO", "location": "Kerala"},
            {"email": "mk@cybershelter.com", "first_name": "Mohammed Sheefar", "last_name": "Kalluveettil", "role": User.Role.C_SUITE, "job_position": "CTO", "location": "Kerala"},
            # Department Head
            {"email": "pramod@cybershelter.com", "first_name": "Pramod", "last_name": "Nair", "role": User.Role.DEPARTMENT_HEAD, "job_position": "Department Head", "location": "Kerala"},
            # Project Managers
            {"email": "asim@cybershelter.com", "first_name": "Asim", "last_name": "Jowhar", "role": User.Role.PROJECT_MANAGER, "job_position": "Project Manager", "location": "Kerala"},
            {"email": "shariq@cybershelter.com", "first_name": "Shariq", "last_name": "Shajir", "role": User.Role.PROJECT_MANAGER, "job_position": "Project Manager", "location": "Kerala"},
            {"email": "kenz@cybershelter.com", "first_name": "Kenz", "last_name": "", "role": User.Role.PROJECT_MANAGER, "job_position": "Project Manager", "location": "Kerala"},
            # Senior Penetration Testers
            {"email": "gokul@cybershelter.com", "first_name": "Gokul", "last_name": "VG", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "jerrin@cybershelter.com", "first_name": "Jerrin", "last_name": "Manoj", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "hamza@cybershelter.com", "first_name": "Hamza", "last_name": "", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "ajmal@cybershelter.com", "first_name": "Ajmal", "last_name": "Aboobacker", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "abhiram@cybershelter.com", "first_name": "Abhiram", "last_name": "V", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Redteam Operator", "location": "Kerala"},
            {"email": "vishnu@cybershelter.com", "first_name": "Vishnu", "last_name": "", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Redteam Operator", "location": "Kerala"},
            {"email": "atul@cybershelter.com", "first_name": "Atul", "last_name": "Nagaraj", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "ansan@cybershelter.com", "first_name": "Ansan", "last_name": "Binoy", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            {"email": "favas@cybershelter.com", "first_name": "Favas", "last_name": "M", "role": User.Role.PENTESTER_SENIOR, "job_position": "Senior Penetration Tester", "location": "Kerala"},
            # Junior Penetration Testers
            {"email": "shahbaz@cybershelter.com", "first_name": "Shahbaz", "last_name": "", "role": User.Role.PENTESTER_JUNIOR, "job_position": "Penetration Tester", "location": "Kerala"},
            {"email": "farzeen@cybershelter.com", "first_name": "Farzeen", "last_name": "", "role": User.Role.PENTESTER_JUNIOR, "job_position": "Penetration Tester", "location": "Kerala"},
        ]

        for data in users_data:
            user, created = User.objects.get_or_create(
                email=data["email"],
                defaults={
                    **data,
                    "is_active": True,
                    "is_staff": data["role"] in [User.Role.C_SUITE, User.Role.DEPARTMENT_HEAD],
                }
            )
            if created:
                user.set_password("Cyber$helter")
                user.save()

        self.users = list(User.objects.filter(is_superuser=False))
        self.pentesters = [u for u in self.users if u.is_pentester]
        self.pms = [u for u in self.users if u.is_project_manager]
        self.heads = [u for u in self.users if u.role == User.Role.DEPARTMENT_HEAD]
        self.csuite = [u for u in self.users if u.role == User.Role.C_SUITE]

    def create_squads(self):
        self.stdout.write("Creating 5 CyberShelter squads...")

        squad_configs = [
            {
                "name": "Onsite Team",
                "description": "They handle our onsite engagements",
                "members": ["ajmal", "hamza"],
                "lead": "ajmal",
            },
            {
                "name": "Redteam Ops",
                "description": "They handle our redteam engagements",
                "members": ["abhiram", "vishnu"],
                "lead": "abhiram",
            },
            {
                "name": "Kannada Warriors",
                "description": "Application Security specialization",
                "members": ["atul", "farzeen", "shahbaz"],
                "lead": "atul",
            },
            {
                "name": "Mooppan Gang",
                "description": "Application Security Specialization",
                "members": ["gokul", "jerrin"],
                "lead": "gokul",
            },
            {
                "name": "Kappakkattil Team",
                "description": "Application Security Specialization",
                "members": ["ansan", "favas"],
                "lead": "ansan",
            },
        ]

        for config in squad_configs:
            squad, created = Squad.objects.get_or_create(
                name=config["name"],
                defaults={"description": config["description"]}
            )
            if created:
                for email_prefix in config["members"]:
                    try:
                        user = User.objects.get(email=f"{email_prefix}@cybershelter.com")
                        SquadMembership.objects.create(squad=squad, user=user, is_lead=False)
                    except User.DoesNotExist:
                        self.stdout.write(self.style.WARNING(f"  User not found: {email_prefix}@cybershelter.com"))

        self.squads = list(Squad.objects.all())
