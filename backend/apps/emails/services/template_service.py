"""Service layer for Phase 13 Reusable Email Template Library."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count, F, Q, TextField
from django.db.models.functions import Cast
from rest_framework.exceptions import ValidationError

from apps.emails.constants import (
    MAX_BODY_HTML_BYTES,
    MAX_TEMPLATE_NAME_LENGTH,
    TEMPLATE_CATEGORY_GROUPS,
)
from apps.emails.models import EmailTemplate, EmailTemplateVariable
from apps.emails.sanitizer import sanitize_email_html
from apps.emails.services.phase13_helpers import (
    get_category_group,
    get_category_info,
    normalize_tags,
    normalize_template_variables_meta,
    render_template_with_variables,
    tokenize_search_query,
)


def _sync_template_variables(template: EmailTemplate, variables_meta: list[dict]) -> None:
    """Replace template variable definitions atomically in display order."""
    EmailTemplateVariable.objects.filter(template=template).delete()
    if variables_meta:
        EmailTemplateVariable.objects.bulk_create(
            [
                EmailTemplateVariable(
                    template=template,
                    variable_name=item["variable_name"],
                    display_label=item["display_label"],
                    required=bool(item.get("required", False)),
                    default_value=item.get("default_value", ""),
                    sort_order=int(item.get("sort_order", idx)),
                )
                for idx, item in enumerate(variables_meta)
            ]
        )


def _validate_category(category: str) -> tuple[str, str]:
    info = get_category_info(category or "custom")
    if not info:
        raise ValidationError({"category": "Select a valid template category."})
    return info["id"], info["group"]


def get_user_templates_queryset(
    user,
    *,
    q: str | None = None,
    category: str | None = None,
    category_group: str | None = None,
    tag: str | None = None,
    is_favorite: bool | None = None,
    is_archived: bool | None = None,
    include_archived: bool = False,
    sort_by: str = "recently_modified",
):
    """Build a strictly user-scoped, filtered, and sorted queryset for EmailTemplate."""
    qs = EmailTemplate.objects.filter(user=user).prefetch_related("variables")

    if is_archived is not None:
        qs = qs.filter(is_archived=is_archived)
    elif not include_archived:
        qs = qs.filter(is_archived=False)

    if is_favorite is not None:
        qs = qs.filter(is_favorite=is_favorite)

    if category:
        cat_clean = category.strip().lower()
        if get_category_info(cat_clean):
            qs = qs.filter(category=cat_clean)
        else:
            qs = qs.none()

    if category_group:
        qs = qs.filter(category_group=category_group.strip().lower())

    if tag:
        tag_clean = tag.strip()
        if tag_clean:
            qs = qs.annotate(_tags_text=Cast("tags", output_field=TextField())).filter(
                _tags_text__icontains=tag_clean
            )

    terms = tokenize_search_query(q)
    if terms:
        qs = qs.annotate(_tags_search=Cast("tags", output_field=TextField()))
        for term in terms:
            qs = qs.filter(
                Q(name__icontains=term)
                | Q(description__icontains=term)
                | Q(subject__icontains=term)
                | Q(body_text__icontains=term)
                | Q(_tags_search__icontains=term)
                | Q(category__icontains=term)
                | Q(category_group__icontains=term)
            )

    sort_map = {
        "newest": ("-created_at", "-updated_at"),
        "oldest": ("created_at", "updated_at"),
        "recently_modified": ("-updated_at", "-created_at"),
        "alphabetical": ("name", "-updated_at"),
        "most_used": ("-usage_count", "-updated_at"),
    }
    order_fields = sort_map.get(sort_by or "recently_modified", ("-updated_at", "-created_at"))
    return qs.order_by(*order_fields)


def get_template_categories_summary(user) -> list[dict]:
    """Return configured category groups enriched with the current user's template counts."""
    counts_qs = (
        EmailTemplate.objects.filter(user=user, is_archived=False)
        .values("category")
        .annotate(total=Count("id"))
    )
    count_by_cat = {row["category"]: row["total"] for row in counts_qs}

    groups_payload = []
    for group in TEMPLATE_CATEGORY_GROUPS:
        categories = []
        group_total = 0
        for cat in group["categories"]:
            c_count = int(count_by_cat.get(cat["id"], 0))
            group_total += c_count
            categories.append(
                {
                    "id": cat["id"],
                    "label": cat["label"],
                    "description": cat["description"],
                    "group": group["id"],
                    "group_label": group["label"],
                    "template_count": c_count,
                }
            )
        groups_payload.append(
            {
                "id": group["id"],
                "label": group["label"],
                "description": group["description"],
                "template_count": group_total,
                "categories": categories,
            }
        )
    return groups_payload


@transaction.atomic
def create_template(user, validated_data: dict) -> EmailTemplate:
    """Create a user-owned EmailTemplate with sanitized HTML and extracted variables."""
    name = (validated_data.get("name") or "").strip()
    if not name:
        raise ValidationError({"name": "Template name is required."})

    category_id, category_group = _validate_category(validated_data.get("category", "custom"))
    raw_html = validated_data.get("body_html", "") or ""
    if len(raw_html.encode("utf-8")) > MAX_BODY_HTML_BYTES:
        raise ValidationError({"body_html": "Template body exceeds the maximum allowed size."})

    clean_html, plain_text, word_count, char_count = sanitize_email_html(raw_html)
    subject = (validated_data.get("subject", "") or "").strip()
    description = (validated_data.get("description", "") or "").strip()

    try:
        tags = normalize_tags(validated_data.get("tags", []))
        variables_meta = normalize_template_variables_meta(
            subject, clean_html, validated_data.get("variables")
        )
    except ValueError as exc:
        raise ValidationError({"detail": str(exc)}) from exc

    template = EmailTemplate.objects.create(
        user=user,
        name=name[:MAX_TEMPLATE_NAME_LENGTH],
        description=description,
        category=category_id,
        category_group=category_group,
        subject=subject,
        body_html=clean_html,
        body_text=plain_text,
        tags=tags,
        is_favorite=bool(validated_data.get("is_favorite", False)),
        is_archived=bool(validated_data.get("is_archived", False)),
        word_count=word_count,
        character_count=char_count,
    )
    _sync_template_variables(template, variables_meta)
    return EmailTemplate.objects.prefetch_related("variables").get(pk=template.pk)


@transaction.atomic
def update_template(template: EmailTemplate, validated_data: dict) -> EmailTemplate:
    """Partially update an EmailTemplate and keep its variable definitions synchronized."""
    update_fields: list[str] = ["updated_at"]

    if "name" in validated_data:
        name = (validated_data["name"] or "").strip()
        if not name:
            raise ValidationError({"name": "Template name cannot be blank."})
        template.name = name[:MAX_TEMPLATE_NAME_LENGTH]
        update_fields.append("name")

    if "description" in validated_data:
        template.description = (validated_data["description"] or "").strip()
        update_fields.append("description")

    if "category" in validated_data:
        cat_id, cat_group = _validate_category(validated_data["category"])
        template.category = cat_id
        template.category_group = cat_group
        update_fields.extend(["category", "category_group"])

    if "subject" in validated_data:
        template.subject = (validated_data["subject"] or "").strip()
        update_fields.append("subject")

    if "body_html" in validated_data:
        raw_html = validated_data["body_html"] or ""
        if len(raw_html.encode("utf-8")) > MAX_BODY_HTML_BYTES:
            raise ValidationError({"body_html": "Template body exceeds the maximum allowed size."})
        clean_html, plain_text, word_count, char_count = sanitize_email_html(raw_html)
        template.body_html = clean_html
        template.body_text = plain_text
        template.word_count = word_count
        template.character_count = char_count
        update_fields.extend(["body_html", "body_text", "word_count", "character_count"])

    if "tags" in validated_data:
        try:
            template.tags = normalize_tags(validated_data["tags"])
        except ValueError as exc:
            raise ValidationError({"tags": str(exc)}) from exc
        update_fields.append("tags")

    if "is_favorite" in validated_data:
        template.is_favorite = bool(validated_data["is_favorite"])
        update_fields.append("is_favorite")

    if "is_archived" in validated_data:
        template.is_archived = bool(validated_data["is_archived"])
        update_fields.append("is_archived")

    template.save(update_fields=list(dict.fromkeys(update_fields)))

    # Re-sync variables if subject, body_html, or explicit variables changed
    if any(k in validated_data for k in ("subject", "body_html", "variables")):
        existing_meta = (
            validated_data["variables"]
            if "variables" in validated_data
            else [
                {
                    "variable_name": v.variable_name,
                    "display_label": v.display_label,
                    "required": v.required,
                    "default_value": v.default_value,
                }
                for v in template.variables.all()
            ]
        )
        try:
            merged_vars = normalize_template_variables_meta(
                template.subject, template.body_html, existing_meta
            )
        except ValueError as exc:
            raise ValidationError({"variables": str(exc)}) from exc
        _sync_template_variables(template, merged_vars)

    return EmailTemplate.objects.prefetch_related("variables").get(pk=template.pk)


@transaction.atomic
def duplicate_template(template: EmailTemplate, user) -> EmailTemplate:
    """Create a fresh copy of a user's template along with its variable metadata."""
    suffix = " (Copy)"
    base_name = template.name[: max(1, MAX_TEMPLATE_NAME_LENGTH - len(suffix))]
    copy_name = f"{base_name}{suffix}"

    clone = EmailTemplate.objects.create(
        user=user,
        name=copy_name,
        description=template.description,
        category=template.category,
        category_group=get_category_group(template.category),
        subject=template.subject,
        body_html=template.body_html,
        body_text=template.body_text,
        tags=list(template.tags or []),
        is_favorite=False,
        is_archived=False,
        usage_count=0,
        word_count=template.word_count,
        character_count=template.character_count,
    )
    vars_meta = [
        {
            "variable_name": v.variable_name,
            "display_label": v.display_label,
            "required": v.required,
            "default_value": v.default_value,
            "sort_order": v.sort_order,
        }
        for v in template.variables.all()
    ]
    _sync_template_variables(clone, vars_meta)
    return EmailTemplate.objects.prefetch_related("variables").get(pk=clone.pk)


def preview_template(
    template: EmailTemplate,
    *,
    variable_values: dict | None = None,
    strict_required: bool = False,
    record_usage: bool = False,
) -> dict:
    """Safely render a template preview with supplied variable values."""
    vars_meta = [
        {
            "variable_name": v.variable_name,
            "display_label": v.display_label,
            "required": v.required,
            "default_value": v.default_value,
        }
        for v in template.variables.all()
    ]
    result = render_template_with_variables(
        template.subject,
        template.body_html,
        vars_meta,
        variable_values or {},
        strict_required=strict_required,
    )
    if record_usage and result["is_valid"]:
        EmailTemplate.objects.filter(pk=template.pk).update(usage_count=F("usage_count") + 1)
    return result


def toggle_template_favorite(template: EmailTemplate, is_favorite: bool | None = None) -> EmailTemplate:
    template.is_favorite = (not template.is_favorite) if is_favorite is None else bool(is_favorite)
    template.save(update_fields=["is_favorite", "updated_at"])
    return template


def toggle_template_archive(template: EmailTemplate, is_archived: bool | None = None) -> EmailTemplate:
    template.is_archived = (not template.is_archived) if is_archived is None else bool(is_archived)
    template.save(update_fields=["is_archived", "updated_at"])
    return template


def delete_template(template: EmailTemplate) -> None:
    template.delete()
