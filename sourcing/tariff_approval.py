"""Services internes d'approbation des tarifs eKAKO.

Ne pas exposer directement via une API publique.
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.utils import timezone

from sourcing.models import CourierTariffVersion, CourierTariffAuditEvent




def record_tariff_event(*, tariff, actor, action):
    """Enregistre la décision et les montants de cette version."""
    snapshot = {
        "courier_name": tariff.courier_name,
        "version": tariff.version,
        "status": tariff.status,
        "tier_3km_fcfa": tariff.tier_3km_fcfa,
        "tier_6km_fcfa": tariff.tier_6km_fcfa,
        "tier_10km_fcfa": tariff.tier_10km_fcfa,
        "tier_15km_fcfa": tariff.tier_15km_fcfa,
        "extra_kg_fcfa": tariff.extra_kg_fcfa,
        "collection_included": tariff.collection_included,
        "valid_from": (
            tariff.valid_from.isoformat()
            if tariff.valid_from else None
        ),
    }
    return CourierTariffAuditEvent.objects.create(
        tariff=tariff,
        actor=actor,
        action=action,
        snapshot=snapshot,
    )

def require_director(user):
    if (
        user is None
        or not user.is_authenticated
        or not user.is_active
        or not user.is_superuser
    ):
        raise PermissionDenied(
            "Approbation réservée au superadministrateur."
        )


@transaction.atomic
def approve_courier_tariff(*, tariff_id, user):
    require_director(user)

    tariff = CourierTariffVersion.objects.select_for_update().get(
        pk=tariff_id
    )

    if tariff.status != "draft":
        raise ValidationError(
            "Seule une grille en brouillon peut être approuvée."
        )

    tariff.full_clean()

    other_approved = (
        CourierTariffVersion.objects.select_for_update()
        .filter(
            courier_name=tariff.courier_name,
            status="approved",
        )
        .exclude(pk=tariff.pk)
        .exists()
    )

    if other_approved:
        raise ValidationError(
            "Une grille est déjà approuvée pour ce livreur."
        )

    if tariff.valid_from is None:
        tariff.valid_from = timezone.localdate()

    tariff.status = "approved"
    tariff.approved_by = user
    tariff.approved_at = timezone.now()

    tariff.save(update_fields=[
        "status",
        "valid_from",
        "approved_by",
        "approved_at",
    ])

    record_tariff_event(tariff=tariff, actor=user, action="approved")
    return tariff


@transaction.atomic
def archive_courier_tariff(*, tariff_id, user):
    require_director(user)

    tariff = CourierTariffVersion.objects.select_for_update().get(
        pk=tariff_id
    )

    if tariff.status != "approved":
        raise ValidationError(
            "Seule une grille approuvée peut être archivée."
        )

    tariff.status = "archived"
    tariff.save(update_fields=["status"])

    record_tariff_event(tariff=tariff, actor=user, action="archived")
    return tariff


@transaction.atomic
def create_courier_tariff_draft(
    *,
    user,
    courier_name,
    tier_3km_fcfa,
    tier_6km_fcfa,
    tier_10km_fcfa,
    tier_15km_fcfa,
    extra_kg_fcfa=300,
    collection_included=False,
):
    """Crée une nouvelle version en brouillon, jamais approuvée."""

    from django.db.models import Max

    require_director(user)

    if not isinstance(courier_name, str):
        raise ValidationError("Nom du livreur invalide.")

    courier_name = courier_name.strip()

    if not courier_name or len(courier_name) > 120:
        raise ValidationError("Nom du livreur obligatoire.")

    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                ["ekako:tariff:" + courier_name.casefold()],
            )

    current_version = (
        CourierTariffVersion.objects.filter(
            courier_name=courier_name
        ).aggregate(max_version=Max("version"))["max_version"]
        or 0
    )

    draft = CourierTariffVersion(
        courier_name=courier_name,
        version=current_version + 1,
        status="draft",
        tier_3km_fcfa=tier_3km_fcfa,
        tier_6km_fcfa=tier_6km_fcfa,
        tier_10km_fcfa=tier_10km_fcfa,
        tier_15km_fcfa=tier_15km_fcfa,
        extra_kg_fcfa=extra_kg_fcfa,
        collection_included=collection_included,
    )

    draft.full_clean()
    draft.save()

    record_tariff_event(tariff=draft, actor=user, action="created")
    return draft
