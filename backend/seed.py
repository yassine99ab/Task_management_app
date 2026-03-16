"""Seed script to create admin user and sample data."""
from datetime import date, timedelta

from app import create_app
from app.extensions import db
from app.models import Project, ProjectUpdate, Task, TaskAssignee, User

app = create_app()

with app.app_context():
    db.create_all()

    if User.query.filter_by(email="admin@sfakstar.com").first():
        print("Admin already exists, skipping seed.")
    else:
        # Admin user
        admin = User(
            email="admin@sfakstar.com",
            full_name="Administrateur SFAKSTAR",
            role="admin",
            department="commercial",
        )
        admin.set_password("admin123")
        db.session.add(admin)

        # Sample collaborators
        collab1 = User(
            email="ahmed@sfakstar.com",
            full_name="Ahmed Benali",
            role="collaborator",
            department="commercial",
        )
        collab1.set_password("pass123")
        db.session.add(collab1)

        collab2 = User(
            email="fatima@sfakstar.com",
            full_name="Fatima Zahra",
            role="collaborator",
            department="comptable",
        )
        collab2.set_password("pass123")
        db.session.add(collab2)

        collab3 = User(
            email="youssef@sfakstar.com",
            full_name="Youssef Alami",
            role="collaborator",
            department="magasinier",
        )
        collab3.set_password("pass123")
        db.session.add(collab3)

        db.session.flush()

        # Sample project
        project = Project(
            name="Rénovation Showroom Casablanca",
            description="Réaménagement complet du showroom principal avec nouveaux présentoirs.",
            status="active",
            created_by=admin.id,
        )
        db.session.add(project)
        db.session.flush()

        # Sample tasks
        today = date.today()
        t1 = Task(
            title="Préparer catalogue portes 2026",
            description="Mettre à jour le catalogue avec les nouveaux modèles de portes.",
            status="in_progress",
            priority="high",
            start_date=today,
            due_date=today + timedelta(days=7),
            created_by=admin.id,
            project_id=project.id,
        )
        db.session.add(t1)

        t2 = Task(
            title="Inventaire stock cuisines",
            description="Faire le comptage complet du stock cuisines au magasin.",
            status="pending",
            priority="medium",
            start_date=today + timedelta(days=1),
            due_date=today + timedelta(days=3),
            created_by=admin.id,
        )
        db.session.add(t2)

        t3 = Task(
            title="Relance clients impayés",
            description="Contacter les clients avec factures impayées de plus de 30 jours.",
            status="pending",
            priority="high",
            start_date=today,
            due_date=today + timedelta(days=5),
            created_by=admin.id,
        )
        db.session.add(t3)

        db.session.flush()

        # Assign tasks
        db.session.add(TaskAssignee(task_id=t1.id, user_id=collab1.id))
        db.session.add(TaskAssignee(task_id=t2.id, user_id=collab3.id))
        db.session.add(TaskAssignee(task_id=t3.id, user_id=collab2.id))

        # Project update
        db.session.add(
            ProjectUpdate(
                project_id=project.id,
                user_id=admin.id,
                content="Projet lancé. Première phase: démontage des anciens présentoirs.",
            )
        )

        db.session.commit()
        print("Seed data created successfully!")
        print("Admin: admin@sfakstar.com / admin123")
        print("Collaborators: ahmed/fatima/youssef @sfakstar.com / pass123")
