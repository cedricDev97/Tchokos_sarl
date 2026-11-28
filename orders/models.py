from django.db import models
from catalog.models import Variant
from django.conf import settings
from django.utils import timezone

class Order(models.Model):
    ORDER_STEPS = [
        ("received", "Commande reçue"),
        ("preparing", "Préparation"),
        ("shipped", "Expédiée"),
        ("delivered", "Livrée"),
        ("cancelled", "Annulée"),
        ("failed", "Échouée"),
    ]
    PAYMENT_STATES = [
        ("unpaid", "Non payé"),
        ("pending", "En attente"),
        ("paid", "Payé"),
        ("failed", "Échoué"),
    ]


    order_no = models.CharField(max_length=20, unique=True)
    status = models.CharField(max_length=20, choices=ORDER_STEPS, default="received")

    customer_name = models.CharField(max_length=120)
    customer_phone = models.CharField(max_length=30)
    city = models.CharField(max_length=80)
    quarter = models.CharField(max_length=120)
    address = models.CharField(max_length=255)

    pay_method = models.CharField(max_length=80, default="MTN Mobile Money")

    checkout_channel = models.CharField(max_length=20, choices=[("web", "Site"), ("whatsapp", "WhatsApp")], default="web", db_index=True)
    reservation_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    payment_state = models.CharField(max_length=20, choices=PAYMENT_STATES, default="unpaid")
    payment_reference = models.CharField(max_length=120, blank=True, default="")
    paid_at = models.DateTimeField(null=True, blank=True)

    shipping_fee = models.PositiveIntegerField(default=0)
    subtotal = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    mode = models.CharField(max_length=20, default="retail")

    user = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    null=True,
    blank=True,
    on_delete=models.SET_NULL,
    related_name="orders"
    )


    def __str__(self):
        return self.order_no


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT)

    sku = models.CharField(max_length=40)
    product_name = models.CharField(max_length=200)
    size_value = models.CharField(max_length=50)
    # EKAKO_ORDER_COLORS_V1 : instantané de la couleur au moment de la commande
    color_name = models.CharField(max_length=50, blank=True, default="")

    unit_price = models.PositiveIntegerField(default=0)  # IMPORTANT
    qty = models.PositiveIntegerField(default=1)
    line_total = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.order.order_no} - {self.sku} T{self.size_value} x{self.qty}"
    


class CODCollection(models.Model):
    """Déclaration MANUELLE d'espèces reçues par le livreur ; aucun transfert financier."""
    order = models.OneToOneField(
        "orders.Order", related_name="cod_collection", on_delete=models.PROTECT,
    )
    amount = models.PositiveIntegerField("Montant perçu (FCFA)")
    reference = models.CharField("Référence d'encaissement", max_length=80, unique=True)
    courier_name = models.CharField("Livreur collecteur", max_length=120)
    note = models.CharField(max_length=255, blank=True)
    collected_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="cod_collections_recorded",
        on_delete=models.SET_NULL, null=True,
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="cod_collections_verified",
        on_delete=models.SET_NULL, null=True, blank=True,
    )

    class Meta:
        ordering = ["-collected_at"]
        verbose_name = "Encaissement à la livraison"
        verbose_name_plural = "Encaissements à la livraison"

    def __str__(self):
        return f"{self.order.order_no} · {self.amount} FCFA · {self.reference}"

class CheckoutAttempt(models.Model):
    """Clé serveur unique : une tentative client = au plus une commande.
    Aucun nom, téléphone ou panier brut n'est conservé dans cette table.
    """
    key = models.CharField(max_length=64, unique=True)
    request_hash = models.CharField(max_length=64)
    order = models.OneToOneField(
        "orders.Order", on_delete=models.PROTECT, null=True, blank=True,
        related_name="checkout_attempt",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.key


class OrderStatusLog(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_logs")
    old_status = models.CharField(max_length=20)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]



class PaymentStatusLog(models.Model):
    """Journal immuable en pratique des modifications manuelles du statut de paiement."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payment_logs")
    old_state = models.CharField(max_length=20)
    new_state = models.CharField(max_length=20)
    reference = models.CharField(max_length=120, blank=True, default="")
    note = models.CharField(max_length=255, blank=True, default="")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

# Create your models here.

class OrderCostSheet(models.Model):
    """Coûts variables explicites d'une commande. None ne vaut jamais zéro."""
    order = models.OneToOneField("orders.Order", related_name="cost_sheet", on_delete=models.PROTECT)
    courier_cost = models.PositiveIntegerField("Coût livreur FCFA", null=True, blank=True)
    payment_fee = models.PositiveIntegerField("Frais encaissement FCFA", null=True, blank=True)
    other_cost = models.PositiveIntegerField("Autres coûts variables FCFA", null=True, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class OrderCostRevision(models.Model):
    """Historique non modifiable des corrections de frais par commande."""
    order = models.ForeignKey("orders.Order", related_name="cost_revisions", on_delete=models.PROTECT)
    previous_values = models.JSONField(default=dict)
    new_values = models.JSONField(default=dict)
    reason = models.CharField(max_length=255)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

class CourierPayout(models.Model):
    """Journal immuable de règlements manuels aux livreurs partenaires."""
    METHODS = [
        ("cash", "Espèces"), ("momo", "MTN MoMo"),
        ("om", "Orange Money"), ("bank", "Virement"),
    ]
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="courier_payouts")
    courier_name = models.CharField(max_length=120)
    amount = models.PositiveIntegerField("Montant versé FCFA")
    method = models.CharField(max_length=10, choices=METHODS)
    reference = models.CharField(max_length=120, unique=True)
    note = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at"]

    def __str__(self):
        return f"{self.order.order_no} · {self.amount} FCFA · {self.reference}"

class LogisticsQuote(models.Model):
    """Devis logistique versionné, brouillon uniquement en P8."""

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="logistics_quotes",
    )
    version = models.PositiveIntegerField()
    status = models.CharField(
        max_length=12,
        choices=[("draft", "Brouillon")],
        default="draft",
    )
    courier_name = models.CharField(max_length=120)
    distance_km = models.DecimalField(
        max_digits=8,
        decimal_places=2,
    )
    pickup_count = models.PositiveIntegerField()
    weight_grams = models.PositiveIntegerField()
    quoted_cost_fcfa = models.PositiveIntegerField()
    order_fingerprint = models.CharField(max_length=64)
    route_reference = models.CharField(max_length=160)
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="prepared_logistics_quotes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "version"],
                name="ekako_logquote_unique_version",
            ),
            models.CheckConstraint(
                condition=models.Q(status="draft"),
                name="ekako_logquote_draft_only",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(version__gte=1)
                    & models.Q(distance_km__gt=0)
                    & models.Q(pickup_count__gte=1)
                    & models.Q(weight_grams__gte=1)
                    & models.Q(quoted_cost_fcfa__gte=1)
                ),
                name="ekako_logquote_positive_values",
            ),
        ]

    def save(self, *args, **kwargs):
        # Devis logistique immuable après création.
        if self.pk is not None and not self._state.adding:
            from django.core.exceptions import ValidationError
            raise ValidationError(
                "Devis enregistré : créer une nouvelle version."
            )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError
        raise ValidationError(
            "Suppression du devis interdite."
        )

    def clean(self):
        super().clean()
        import re
        from django.core.exceptions import ValidationError

        errors = {}

        if not self.courier_name.strip():
            errors["courier_name"] = "Livreur obligatoire."

        if not self.route_reference.strip():
            errors["route_reference"] = "Référence de trajet obligatoire."

        if re.fullmatch(
            r"[0-9a-f]{64}",
            self.order_fingerprint or "",
        ) is None:
            errors["order_fingerprint"] = (
                "Empreinte SHA-256 invalide."
            )

        if errors:
            raise ValidationError(errors)


class LogisticsQuoteDecision(models.Model):
    """Décision humaine immuable sur un devis logistique."""

    DECISIONS = [
        ("approved", "Approuvé"),
        ("rejected", "Refusé"),
    ]

    quote = models.OneToOneField(
        "orders.LogisticsQuote",
        on_delete=models.PROTECT,
        related_name="review_decision",
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="logistics_quote_decisions",
    )
    decision = models.CharField(
        max_length=12,
        choices=DECISIONS,
    )
    reason = models.TextField(blank=True)
    order_fingerprint = models.CharField(max_length=64)
    snapshot = models.JSONField()
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reviewed_logistics_quotes",
    )
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reviewed_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    decision__in=["approved", "rejected"]
                ),
                name="ekako_logdecision_valid_action",
            ),
            models.UniqueConstraint(
                fields=["order"],
                condition=models.Q(decision="approved"),
                name="ekako_logdecision_one_approval",
            ),
        ]

    def clean(self):
        super().clean()

        import re
        from django.core.exceptions import ValidationError

        errors = {}

        if (
            self.quote_id
            and self.order_id
            and self.quote.order_id != self.order_id
        ):
            errors["order"] = (
                "La décision doit concerner la commande du devis."
            )

        if self.decision == "rejected" and not self.reason.strip():
            errors["reason"] = "Motif du refus obligatoire."

        if re.fullmatch(
            r"[0-9a-f]{64}",
            self.order_fingerprint or "",
        ) is None:
            errors["order_fingerprint"] = (
                "Empreinte SHA-256 invalide."
            )

        if not isinstance(self.snapshot, dict):
            errors["snapshot"] = (
                "Instantané économique invalide."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        if self.pk is not None and not self._state.adding:
            raise ValidationError(
                "Décision immuable : modification interdite."
            )
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        raise ValidationError(
            "Suppression d'une décision interdite."
        )
