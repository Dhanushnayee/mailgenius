# Generated for MailGenius AI Phase 10 (AIEmailGenerationRecord)

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ai_engine", "0001_initial"),
        ("emails", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AIEmailGenerationRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("general", "General Email"),
                            ("business_inquiry", "Business Inquiry"),
                            ("meeting_request", "Meeting Request"),
                            ("client_communication", "Client Communication"),
                            ("project_update", "Project Update"),
                            ("business_proposal", "Business Proposal"),
                            ("partnership_request", "Partnership Request"),
                            ("professor_communication", "Professor Communication"),
                            ("assignment_clarification", "Assignment Clarification"),
                            ("leave_request", "Leave Request"),
                            ("internship_request", "Internship Request"),
                            ("recommendation_request", "Recommendation Request"),
                            (
                                "college_admin_communication",
                                "College Administration Communication",
                            ),
                            ("job_application", "Job Application"),
                            ("internship_application", "Internship Application"),
                            ("recruiter_outreach", "Recruiter Outreach"),
                            ("interview_follow_up", "Interview Follow-Up"),
                            ("referral_request", "Referral Request"),
                            ("resume_submission", "Resume Submission Email"),
                            ("invitation", "Invitation"),
                            ("thank_you", "Thank-You Email"),
                            ("apology", "Apology"),
                            ("general_request", "General Request"),
                            ("personal_update", "Personal Update"),
                            ("customer_inquiry", "Customer Inquiry"),
                            ("service_request", "Service Request"),
                            ("complaint_response", "Complaint Response"),
                            ("support_communication", "Support Communication"),
                            ("feedback_request", "Feedback Request"),
                        ],
                        db_index=True,
                        default="general",
                        max_length=64,
                    ),
                ),
                (
                    "category_group",
                    models.CharField(
                        choices=[
                            ("general", "General"),
                            ("professional", "Professional"),
                            ("academic", "Academic"),
                            ("career", "Career"),
                            ("personal", "Personal"),
                            ("customer_communication", "Customer Communication"),
                        ],
                        db_index=True,
                        default="general",
                        max_length=32,
                    ),
                ),
                (
                    "communication_style",
                    models.CharField(
                        choices=[
                            ("professional", "Professional"),
                            ("formal", "Formal"),
                            ("informal", "Informal"),
                        ],
                        default="professional",
                        max_length=24,
                    ),
                ),
                ("variation_count", models.PositiveSmallIntegerField(default=1)),
                ("is_regeneration", models.BooleanField(db_index=True, default=False)),
                ("prompt_name", models.CharField(blank=True, default="", max_length=120)),
                ("prompt_version", models.CharField(blank=True, default="", max_length=32)),
                ("model", models.CharField(blank=True, default="", max_length=120)),
                ("purpose_summary", models.CharField(blank=True, default="", max_length=200)),
                (
                    "personalization_fields_used",
                    models.JSONField(blank=True, default=list),
                ),
                ("missing_information_count", models.PositiveSmallIntegerField(default=0)),
                (
                    "idempotency_key",
                    models.CharField(blank=True, db_index=True, default="", max_length=128),
                ),
                (
                    "ai_request",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="email_generations",
                        to="ai_engine.airequest",
                    ),
                ),
                (
                    "draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="ai_email_generations",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "parent_record",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="regenerations",
                        to="ai_engine.aiemailgenerationrecord",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_email_generations",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "ai_engine_email_generation",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="aiemailgenerationrecord",
            index=models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_egen_user_created",
            ),
        ),
        migrations.AddIndex(
            model_name="aiemailgenerationrecord",
            index=models.Index(
                fields=["user", "category", "-created_at"],
                name="idx_ai_egen_user_cat_cr",
            ),
        ),
        migrations.AddIndex(
            model_name="aiemailgenerationrecord",
            index=models.Index(
                fields=["user", "category_group", "-created_at"],
                name="idx_ai_egen_user_grp_cr",
            ),
        ),
        migrations.AddConstraint(
            model_name="aiemailgenerationrecord",
            constraint=models.CheckConstraint(
                condition=models.Q(variation_count__gte=1, variation_count__lte=3),
                name="ck_ai_egen_variation_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="aiemailgenerationrecord",
            constraint=models.UniqueConstraint(
                condition=models.Q(("idempotency_key", ""), _negated=True),
                fields=("user", "idempotency_key"),
                name="uq_ai_egen_user_idempotency",
            ),
        ),
    ]
