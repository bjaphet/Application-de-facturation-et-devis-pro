from django import forms
from django.utils import timezone
from .models import Invoice, InvoiceItem, Quote, QuoteItem, Client, Company, Payment
import datetime


def _daisy(widget_class, extra=''):
    """Return the right DaisyUI class string for a widget."""
    base = {
        forms.TextInput: f'input input-bordered w-full {extra}',
        forms.NumberInput: f'input input-bordered w-full {extra}',
        forms.EmailInput: f'input input-bordered w-full {extra}',
        forms.URLInput: f'input input-bordered w-full {extra}',
        forms.PasswordInput: f'input input-bordered w-full {extra}',
        forms.DateInput: f'input input-bordered w-full {extra}',
        forms.Textarea: f'textarea textarea-bordered w-full {extra}',
        forms.Select: f'select select-bordered w-full {extra}',
        forms.FileInput: f'file-input file-input-bordered w-full {extra}',
        forms.CheckboxInput: 'checkbox checkbox-primary',
    }
    return base.get(widget_class, f'input input-bordered w-full {extra}').strip()


def apply_daisy_classes(form, size=''):
    """Apply DaisyUI classes to all form fields."""
    for field in form.fields.values():
        w = field.widget
        cls = _daisy(type(w), f'input-{size}' if size and not isinstance(w, (forms.Textarea, forms.Select, forms.FileInput)) else '')
        w.attrs.setdefault('class', cls)
        if isinstance(w, forms.DateInput):
            w.attrs['type'] = 'date'
        if isinstance(w, forms.Textarea):
            w.attrs.setdefault('rows', 3)


class InvoiceForm(forms.ModelForm):
    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        if company:
            self.fields['client'].queryset = Client.objects.filter(
                company=company, is_active=True
            ).order_by('name')
        apply_daisy_classes(self)

    class Meta:
        model = Invoice
        fields = ['client', 'issue_date', 'due_date', 'discount_percent', 'currency', 'notes']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'client': 'Client',
            'issue_date': 'Date d\'émission',
            'due_date': 'Date d\'échéance',
            'discount_percent': 'Remise globale (%)',
            'currency': 'Devise',
            'notes': 'Notes / Conditions de paiement',
        }


class InvoiceItemForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_daisy_classes(self, size='sm')

    class Meta:
        model = InvoiceItem
        fields = ['description', 'quantity', 'unit', 'unit_price', 'tax_rate']
        labels = {
            'description': 'Description',
            'quantity': 'Qté',
            'unit': 'Unité',
            'unit_price': 'PU HT (€)',
            'tax_rate': 'TVA (%)',
        }


class QuoteForm(forms.ModelForm):
    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        if company:
            self.fields['client'].queryset = Client.objects.filter(
                company=company, is_active=True
            ).order_by('name')
        apply_daisy_classes(self)

    class Meta:
        model = Quote
        fields = ['client', 'issue_date', 'valid_until', 'discount_percent', 'notes']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'valid_until': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'client': 'Client',
            'issue_date': 'Date d\'émission',
            'valid_until': 'Valable jusqu\'au',
            'discount_percent': 'Remise globale (%)',
            'notes': 'Notes / Conditions',
        }


class QuoteItemForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_daisy_classes(self, size='sm')

    class Meta:
        model = QuoteItem
        fields = ['description', 'quantity', 'unit', 'unit_price', 'tax_rate']
        labels = {
            'description': 'Description',
            'quantity': 'Qté',
            'unit': 'Unité',
            'unit_price': 'PU HT (€)',
            'tax_rate': 'TVA (%)',
        }


class ClientForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_daisy_classes(self)

    class Meta:
        model = Client
        fields = [
            'client_type', 'name', 'email', 'phone',
            'address', 'city', 'postal_code', 'country',
            'siret', 'vat_number', 'notes',
        ]
        labels = {
            'client_type': 'Type de client',
            'name': 'Nom / Raison sociale',
            'email': 'Email',
            'phone': 'Téléphone',
            'address': 'Adresse',
            'city': 'Ville',
            'postal_code': 'Code postal',
            'country': 'Pays',
            'siret': 'SIRET',
            'vat_number': 'N° TVA intracommunautaire',
            'notes': 'Notes internes',
        }


class CompanyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_daisy_classes(self)

    class Meta:
        model = Company
        exclude = ['user', 'created_at', 'updated_at']


class PaymentForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_daisy_classes(self)
        self.fields['payment_date'].initial = timezone.now().date()

    class Meta:
        model = Payment
        fields = ['amount', 'payment_date', 'method', 'reference', 'notes']
        widgets = {
            'payment_date': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'amount': 'Montant (€)',
            'payment_date': 'Date de paiement',
            'method': 'Moyen de paiement',
            'reference': 'Référence',
            'notes': 'Notes',
        }


class InvoiceStatusForm(forms.Form):
    STATUS_CHOICES = Invoice.STATUS_CHOICES
    status = forms.ChoiceField(choices=STATUS_CHOICES, widget=forms.Select(attrs={'class': 'select select-bordered select-sm'}))
