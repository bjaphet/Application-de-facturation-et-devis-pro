from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal
import datetime


class Company(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='company')
    name = models.CharField('Nom de l\'entreprise', max_length=255)
    logo = models.ImageField('Logo', upload_to='logos/', blank=True, null=True)
    address = models.TextField('Adresse', blank=True)
    city = models.CharField('Ville', max_length=100, blank=True)
    postal_code = models.CharField('Code postal', max_length=20, blank=True)
    country = models.CharField('Pays', max_length=100, default='France')
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    email = models.EmailField('Email', blank=True)
    website = models.URLField('Site web', blank=True)
    siret = models.CharField('SIRET', max_length=20, blank=True)
    vat_number = models.CharField('N° TVA intracommunautaire', max_length=30, blank=True)
    invoice_prefix = models.CharField('Préfixe facture', max_length=10, default='FAC')
    quote_prefix = models.CharField('Préfixe devis', max_length=10, default='DEV')
    payment_terms = models.PositiveIntegerField('Délai de paiement (jours)', default=30)
    bank_name = models.CharField('Banque', max_length=100, blank=True)
    bank_iban = models.CharField('IBAN', max_length=50, blank=True)
    bank_bic = models.CharField('BIC/SWIFT', max_length=20, blank=True)
    invoice_footer = models.TextField('Pied de page facture', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Entreprise'
        verbose_name_plural = 'Entreprises'


class Client(models.Model):
    CLIENT_TYPE_CHOICES = [
        ('individual', 'Particulier'),
        ('company', 'Entreprise'),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='clients')
    client_type = models.CharField('Type', max_length=20, choices=CLIENT_TYPE_CHOICES, default='company')
    name = models.CharField('Nom', max_length=255)
    email = models.EmailField('Email', blank=True)
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    address = models.TextField('Adresse', blank=True)
    city = models.CharField('Ville', max_length=100, blank=True)
    postal_code = models.CharField('Code postal', max_length=20, blank=True)
    country = models.CharField('Pays', max_length=100, default='France')
    siret = models.CharField('SIRET', max_length=20, blank=True)
    vat_number = models.CharField('N° TVA', max_length=30, blank=True)
    notes = models.TextField('Notes', blank=True)
    is_active = models.BooleanField('Actif', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    @property
    def total_invoiced(self):
        return self.invoices.filter(
            status__in=['sent', 'paid', 'overdue']
        ).aggregate(total=models.Sum('total_ttc'))['total'] or Decimal('0.00')

    @property
    def total_paid(self):
        return self.invoices.filter(
            status='paid'
        ).aggregate(total=models.Sum('total_ttc'))['total'] or Decimal('0.00')

    @property
    def outstanding_balance(self):
        return self.total_invoiced - self.total_paid

    @property
    def invoice_count(self):
        return self.invoices.count()

    @property
    def quote_count(self):
        return self.quotes.count()

    class Meta:
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'
        ordering = ['name']


class Invoice(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('sent', 'Envoyée'),
        ('paid', 'Payée'),
        ('overdue', 'En retard'),
        ('cancelled', 'Annulée'),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='invoices')
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='invoices', verbose_name='Client')
    number = models.CharField('Numéro', max_length=50, unique=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    issue_date = models.DateField('Date d\'émission', default=timezone.now)
    due_date = models.DateField('Date d\'échéance')

    # Totals stored server-side — never calculated in templates
    subtotal_ht = models.DecimalField('Sous-total HT', max_digits=12, decimal_places=2, default=Decimal('0'))
    total_tax = models.DecimalField('Total TVA', max_digits=12, decimal_places=2, default=Decimal('0'))
    total_ttc = models.DecimalField('Total TTC', max_digits=12, decimal_places=2, default=Decimal('0'))
    discount_percent = models.DecimalField('Remise (%)', max_digits=5, decimal_places=2, default=Decimal('0'))
    discount_amount = models.DecimalField('Montant remise', max_digits=12, decimal_places=2, default=Decimal('0'))

    notes = models.TextField('Notes / Conditions', blank=True)
    payment_terms = models.PositiveIntegerField('Délai de paiement (jours)', default=30)
    paid_date = models.DateField('Date de paiement', null=True, blank=True)
    currency = models.CharField('Devise', max_length=3, default='EUR')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Facture'
        verbose_name_plural = 'Factures'
        ordering = ['-issue_date', '-created_at']

    def __str__(self):
        return f"{self.number} — {self.client.name}"

    def recalculate_totals(self):
        """All monetary calculations performed server-side."""
        items = self.items.all()
        subtotal = sum(item.line_total_ht for item in items)
        tax = sum(item.line_tax for item in items)

        if self.discount_percent and self.discount_percent > 0:
            discount = subtotal * (self.discount_percent / Decimal('100'))
        else:
            discount = Decimal('0')

        self.subtotal_ht = subtotal
        self.total_tax = tax
        self.discount_amount = discount
        self.total_ttc = subtotal - discount + tax

    def check_overdue(self):
        if self.status == 'sent' and self.due_date < timezone.now().date():
            self.status = 'overdue'
            self.save(update_fields=['status'])

    @property
    def is_overdue(self):
        return self.status in ('sent', 'overdue') and self.due_date < timezone.now().date()

    @property
    def days_overdue(self):
        if self.is_overdue:
            return (timezone.now().date() - self.due_date).days
        return 0

    @property
    def total_paid(self):
        return self.payments.aggregate(total=models.Sum('amount'))['total'] or Decimal('0')

    @property
    def balance_due(self):
        return max(self.total_ttc - self.total_paid, Decimal('0'))

    @property
    def status_badge_class(self):
        return {
            'draft': 'badge-neutral',
            'sent': 'badge-info',
            'paid': 'badge-success',
            'overdue': 'badge-error',
            'cancelled': 'badge-ghost',
        }.get(self.status, 'badge-neutral')

    @property
    def status_icon(self):
        return {
            'draft': '📝',
            'sent': '📤',
            'paid': '✅',
            'overdue': '⚠️',
            'cancelled': '❌',
        }.get(self.status, '📄')


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    description = models.CharField('Description', max_length=500)
    quantity = models.DecimalField('Quantité', max_digits=10, decimal_places=2, default=Decimal('1'))
    unit_price = models.DecimalField('Prix unitaire HT', max_digits=12, decimal_places=2)
    tax_rate = models.DecimalField('TVA (%)', max_digits=5, decimal_places=2, default=Decimal('20'))
    unit = models.CharField('Unité', max_length=30, default='unité')
    order = models.PositiveIntegerField('Ordre', default=0)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Ligne de facture'
        verbose_name_plural = 'Lignes de facture'

    # All line calculations as properties — never in templates
    @property
    def line_total_ht(self):
        return self.quantity * self.unit_price

    @property
    def line_tax(self):
        return self.line_total_ht * (self.tax_rate / Decimal('100'))

    @property
    def line_total_ttc(self):
        return self.line_total_ht + self.line_tax


class Quote(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('sent', 'Envoyé'),
        ('accepted', 'Accepté'),
        ('rejected', 'Refusé'),
        ('expired', 'Expiré'),
        ('invoiced', 'Facturé'),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='quotes')
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name='quotes', verbose_name='Client')
    number = models.CharField('Numéro', max_length=50, unique=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    issue_date = models.DateField('Date d\'émission', default=timezone.now)
    valid_until = models.DateField('Valable jusqu\'au')

    subtotal_ht = models.DecimalField('Sous-total HT', max_digits=12, decimal_places=2, default=Decimal('0'))
    total_tax = models.DecimalField('Total TVA', max_digits=12, decimal_places=2, default=Decimal('0'))
    total_ttc = models.DecimalField('Total TTC', max_digits=12, decimal_places=2, default=Decimal('0'))
    discount_percent = models.DecimalField('Remise (%)', max_digits=5, decimal_places=2, default=Decimal('0'))
    discount_amount = models.DecimalField('Montant remise', max_digits=12, decimal_places=2, default=Decimal('0'))

    notes = models.TextField('Notes / Conditions', blank=True)
    invoice = models.OneToOneField(
        Invoice, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='from_quote'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Devis'
        verbose_name_plural = 'Devis'
        ordering = ['-issue_date', '-created_at']

    def __str__(self):
        return f"{self.number} — {self.client.name}"

    def recalculate_totals(self):
        items = self.items.all()
        subtotal = sum(item.line_total_ht for item in items)
        tax = sum(item.line_tax for item in items)
        discount = subtotal * (self.discount_percent / Decimal('100')) if self.discount_percent > 0 else Decimal('0')
        self.subtotal_ht = subtotal
        self.total_tax = tax
        self.discount_amount = discount
        self.total_ttc = subtotal - discount + tax

    @property
    def is_expired(self):
        return self.status == 'sent' and self.valid_until < timezone.now().date()

    @property
    def status_badge_class(self):
        return {
            'draft': 'badge-neutral',
            'sent': 'badge-info',
            'accepted': 'badge-success',
            'rejected': 'badge-error',
            'expired': 'badge-warning',
            'invoiced': 'badge-secondary',
        }.get(self.status, 'badge-neutral')


class QuoteItem(models.Model):
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name='items')
    description = models.CharField('Description', max_length=500)
    quantity = models.DecimalField('Quantité', max_digits=10, decimal_places=2, default=Decimal('1'))
    unit_price = models.DecimalField('Prix unitaire HT', max_digits=12, decimal_places=2)
    tax_rate = models.DecimalField('TVA (%)', max_digits=5, decimal_places=2, default=Decimal('20'))
    unit = models.CharField('Unité', max_length=30, default='unité')
    order = models.PositiveIntegerField('Ordre', default=0)

    class Meta:
        ordering = ['order', 'id']

    @property
    def line_total_ht(self):
        return self.quantity * self.unit_price

    @property
    def line_tax(self):
        return self.line_total_ht * (self.tax_rate / Decimal('100'))

    @property
    def line_total_ttc(self):
        return self.line_total_ht + self.line_tax


class Payment(models.Model):
    METHOD_CHOICES = [
        ('bank_transfer', 'Virement bancaire'),
        ('check', 'Chèque'),
        ('cash', 'Espèces'),
        ('card', 'Carte bancaire'),
        ('paypal', 'PayPal'),
        ('other', 'Autre'),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField('Montant', max_digits=12, decimal_places=2)
    payment_date = models.DateField('Date de paiement')
    method = models.CharField('Moyen de paiement', max_length=30, choices=METHOD_CHOICES)
    reference = models.CharField('Référence', max_length=100, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'
        ordering = ['-payment_date']

    def __str__(self):
        return f"Paiement {self.amount}€ — {self.invoice.number}"
