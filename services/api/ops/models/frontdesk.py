"""WhatsApp front desk records (ADR-0020): booking requests, phone-died car help and customer-service conversations.
Phone numbers are encrypted at rest; a keyed hash finds them. Free text is length-limited and shown, never acted on."""

from django.db import models


class BookingRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "NEW"
        CONTACTED = "CONTACTED"
        CONVERTED = "CONVERTED"  # turned into a project
        DECLINED = "DECLINED"

    class Source(models.TextChoices):
        WHATSAPP = "WHATSAPP"  # the number wrote to us: it is the customer's
        WEB = "WEB"  # the customer page's form (ADR-0029): typed by whoever filled it in, not confirmed

    org = models.ForeignKey("ops.Organization", on_delete=models.PROTECT, related_name="booking_requests")
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.WHATSAPP)
    phone_enc = models.TextField()
    phone_hash = models.CharField(max_length=64, db_index=True)
    language = models.CharField(max_length=2, default="ar")
    contact_name = models.CharField(max_length=120)
    event_type = models.CharField(max_length=20)
    place_text = models.CharField(max_length=160)
    date_text = models.CharField(max_length=60)
    start_text = models.CharField(max_length=60)
    end_text = models.CharField(max_length=60)
    cars_range = models.CharField(max_length=20)
    notes = models.CharField(max_length=500, blank=True)
    # From the booking form (WhatsApp Flow): a real date and times. The *_text fields keep what was typed in the chat
    # questions, and a readable copy for form bookings.
    event_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    ends_next_day = models.BooleanField(default=False)
    # A shared WhatsApp pin (ADR-0020 amendment): coordinates, and the name and address when WhatsApp sends them.
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    location_name = models.CharField(max_length=160, blank=True)
    location_address = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    event = models.ForeignKey("ops.Event", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    handled_by = models.ForeignKey("ops.Staff", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def reference(self) -> str:
        """Told to the customer and shown to the team, so both can name the same request."""
        return f"B-{self.id}"


class CarHelpRequest(models.Model):
    """Someone whose phone died asks for their car from another phone. Never dispatched from the claim: a supervisor
    checks the person and moves the ticket to the new number (ADR-0020)."""

    class Status(models.TextChoices):
        NEW = "NEW"
        MOVED = "MOVED"  # the ticket now belongs to the new number
        REJECTED = "REJECTED"

    org = models.ForeignKey("ops.Organization", on_delete=models.PROTECT, related_name="car_help_requests")
    phone_enc = models.TextField()  # the number writing now
    phone_hash = models.CharField(max_length=64, db_index=True)
    language = models.CharField(max_length=2, default="ar")
    venue = models.ForeignKey("ops.Venue", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    place_text = models.CharField(max_length=160, blank=True)
    # A shared WhatsApp pin (ADR-0020 amendment): coordinates, and the name and address when WhatsApp sends them.
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    location_name = models.CharField(max_length=160, blank=True)
    location_address = models.CharField(max_length=300, blank=True)
    original_phone_enc = models.TextField()
    original_phone_hash = models.CharField(max_length=64)
    plate_text = models.CharField(max_length=40)
    ticket = models.ForeignKey("ops.Ticket", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    resolved_by = models.ForeignKey("ops.Staff", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def reference(self) -> str:
        return f"H-{self.id}"


class SupportThread(models.Model):
    """A customer-service conversation. While open, the bot stays quiet for that number (people answer)."""

    class Status(models.TextChoices):
        OPEN = "OPEN"
        CLOSED = "CLOSED"

    org = models.ForeignKey("ops.Organization", on_delete=models.PROTECT, related_name="support_threads")
    phone_enc = models.TextField()
    phone_hash = models.CharField(max_length=64, db_index=True)
    language = models.CharField(max_length=2, default="ar")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey("ops.Staff", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # The customer's optional rating after the conversation ends (2026-12-13): once per conversation.
    rating = models.CharField(max_length=10, blank=True, default="",
                              choices=[("EXCELLENT", "Excellent"), ("OKAY", "Okay"), ("POOR", "Poor")])
    rating_note = models.TextField(max_length=1000, blank=True, default="")
    rated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["phone_hash"], condition=models.Q(status="OPEN"),
                                               name="one_open_support_thread_per_number")]


class SupportMessage(models.Model):
    class Source(models.TextChoices):
        CUSTOMER = "CUSTOMER"
        APP = "APP"  # typed by staff in the Sallimhum app
        BUSINESS_APP = "BUSINESS_APP"  # sent from the WhatsApp Business app (coexistence echo)

    thread = models.ForeignKey(SupportThread, on_delete=models.PROTECT, related_name="messages")
    source = models.CharField(max_length=14, choices=Source.choices)
    text = models.TextField(max_length=2000)
    staff = models.ForeignKey("ops.Staff", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    provider_message_id = models.CharField(max_length=128, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
