from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, Q, F
from django.http import HttpResponse
from django.utils import timezone
from django.contrib import messages
from django.views.decorators.http import require_POST
from .models import Company, Client, Invoice, InvoiceItem, Quote, QuoteItem, Payment
from .forms import (
    InvoiceForm, InvoiceItemForm, QuoteForm, QuoteItemForm,
    ClientForm, CompanyForm, PaymentForm, InvoiceStatusForm
)
from decimal import Decimal
import datetime
import json


# ─── Helpers ──────────────────────────────────────────────────────────────────

def get_company(user):
    company, _ = Company.objects.get_or_create(
        user=user,
        defaults={'name': f"Entreprise de {user.first_name or user.username}"}
    )
    return company


def _next_number(queryset, prefix, field='number'):
    year = timezone.now().year
    last = queryset.order_by('-created_at').first()
    if last:
        try:
            n = int(getattr(last, field).split('-')[-1]) + 1
        except (ValueError, IndexError):
            n = 1
    else:
        n = 1
    return f"{prefix}-{year}-{n:04d}"


def _mark_overdue(company):
    """Update overdue invoices — called on list views."""
    Invoice.objects.filter(
        company=company, status='sent', due_date__lt=timezone.now().date()
    ).update(status='overdue')


# ─── Dashboard ────────────────────────────────────────────────────────────────

def _dashboard_context(company):
    now = timezone.now()
    today = now.date()
    month_start = today.replace(day=1)

    inv = Invoice.objects.filter(company=company)
    _mark_overdue(company)

    # KPIs — all computed in Python, not templates
    total_revenue = inv.filter(status='paid').aggregate(t=Sum('total_ttc'))['t'] or Decimal('0')
    pending_amount = inv.filter(status='sent').aggregate(t=Sum('total_ttc'))['t'] or Decimal('0')
    overdue_amount = inv.filter(status='overdue').aggregate(t=Sum('total_ttc'))['t'] or Decimal('0')
    month_revenue = inv.filter(status='paid', paid_date__gte=month_start).aggregate(t=Sum('total_ttc'))['t'] or Decimal('0')
    draft_amount = inv.filter(status='draft').aggregate(t=Sum('total_ttc'))['t'] or Decimal('0')

    counts = inv.values('status').annotate(n=Count('id'))
    count_map = {r['status']: r['n'] for r in counts}

    # 6-month revenue chart — computed server-side, sent as JSON
    monthly = []
    for i in range(5, -1, -1):
        d = (now - datetime.timedelta(days=30 * i))
        ms = d.replace(day=1).date()
        me = (ms + datetime.timedelta(days=32)).replace(day=1)
        amt = inv.filter(status='paid', paid_date__gte=ms, paid_date__lt=me).aggregate(t=Sum('total_ttc'))['t'] or 0
        monthly.append({'month': ms.strftime('%b %y'), 'amount': float(amt)})

    # Status distribution for pie chart
    status_data = [
        {'label': 'Payées', 'value': count_map.get('paid', 0), 'color': '#22c55e'},
        {'label': 'En attente', 'value': count_map.get('sent', 0), 'color': '#3b82f6'},
        {'label': 'En retard', 'value': count_map.get('overdue', 0), 'color': '#ef4444'},
        {'label': 'Brouillons', 'value': count_map.get('draft', 0), 'color': '#94a3b8'},
    ]

    recent_invoices = inv.select_related('client').order_by('-created_at')[:6]
    overdue_invoices = inv.filter(status='overdue').select_related('client').order_by('due_date')[:5]
    recent_clients = Client.objects.filter(company=company).order_by('-created_at')[:4]

    quotes = Quote.objects.filter(company=company)
    pending_quotes = quotes.filter(status='sent').count()

    return {
        'company': company,
        'total_revenue': total_revenue,
        'pending_amount': pending_amount,
        'overdue_amount': overdue_amount,
        'month_revenue': month_revenue,
        'draft_amount': draft_amount,
        'total_invoices': inv.count(),
        'paid_count': count_map.get('paid', 0),
        'pending_count': count_map.get('sent', 0),
        'overdue_count': count_map.get('overdue', 0),
        'draft_count': count_map.get('draft', 0),
        'recent_invoices': recent_invoices,
        'overdue_invoices': overdue_invoices,
        'recent_clients': recent_clients,
        'pending_quotes': pending_quotes,
        'monthly_data_json': json.dumps(monthly),
        'status_data_json': json.dumps(status_data),
        'last_updated': now,
    }


@login_required
def dashboard(request):
    company = get_company(request.user)
    return render(request, 'dashboard.html', _dashboard_context(company))


@login_required
def dashboard_stats(request):
    """HTMX polling endpoint — returns only the stats partial."""
    company = get_company(request.user)
    return render(request, 'partials/stats_cards.html', _dashboard_context(company))


# ─── Invoices ─────────────────────────────────────────────────────────────────

@login_required
def invoice_list(request):
    company = get_company(request.user)
    _mark_overdue(company)

    qs = Invoice.objects.filter(company=company).select_related('client').order_by('-issue_date', '-created_at')

    status_filter = request.GET.get('status', '').strip()
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if search:
        qs = qs.filter(Q(number__icontains=search) | Q(client__name__icontains=search))

    totals = qs.aggregate(
        sum_ttc=Sum('total_ttc'),
        sum_paid=Sum('total_ttc', filter=Q(status='paid')),
    )

    ctx = {
        'invoices': qs,
        'status_filter': status_filter,
        'search': search,
        'total_filtered': totals['sum_ttc'] or Decimal('0'),
        'total_paid_filtered': totals['sum_paid'] or Decimal('0'),
        'status_choices': Invoice.STATUS_CHOICES,
        'company': company,
    }

    if request.htmx:
        return render(request, 'partials/invoice_table.html', ctx)
    return render(request, 'invoices/list.html', ctx)


@login_required
def invoice_detail(request, pk):
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)
    invoice.check_overdue()

    ctx = {
        'invoice': invoice,
        'items': invoice.items.all(),
        'payments': invoice.payments.all(),
        'payment_form': PaymentForm(initial={'amount': invoice.balance_due}),
        'status_form': InvoiceStatusForm(initial={'status': invoice.status}),
        'company': company,
    }
    return render(request, 'invoices/detail.html', ctx)


@login_required
def invoice_create(request):
    company = get_company(request.user)

    if request.method == 'POST':
        form = InvoiceForm(request.POST, company=company)
        if form.is_valid():
            inv = form.save(commit=False)
            inv.company = company
            inv.number = _next_number(Invoice.objects.filter(company=company), company.invoice_prefix)
            inv.payment_terms = company.payment_terms
            inv.save()
            messages.success(request, f'Facture <strong>{inv.number}</strong> créée.')
            return redirect('invoice_detail', pk=inv.pk)
    else:
        due = timezone.now().date() + datetime.timedelta(days=company.payment_terms)
        form = InvoiceForm(company=company, initial={'due_date': due})

    return render(request, 'invoices/form.html', {
        'form': form, 'company': company, 'title': 'Nouvelle facture',
        'action': 'Créer la facture',
    })


@login_required
def invoice_edit(request, pk):
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)

    if request.method == 'POST':
        form = InvoiceForm(request.POST, instance=invoice, company=company)
        if form.is_valid():
            inv = form.save()
            inv.recalculate_totals()
            inv.save()
            messages.success(request, f'Facture <strong>{inv.number}</strong> mise à jour.')
            return redirect('invoice_detail', pk=inv.pk)
    else:
        form = InvoiceForm(instance=invoice, company=company)

    return render(request, 'invoices/form.html', {
        'form': form, 'invoice': invoice, 'company': company,
        'title': f'Modifier {invoice.number}', 'action': 'Enregistrer',
    })


@login_required
def invoice_delete(request, pk):
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)
    if request.method == 'POST':
        number = invoice.number
        invoice.delete()
        messages.success(request, f'Facture {number} supprimée.')
        return redirect('invoice_list')
    return render(request, 'invoices/confirm_delete.html', {'invoice': invoice})


@login_required
@require_POST
def invoice_update_status(request, pk):
    """HTMX: update status and return refreshed badge + row."""
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)
    new_status = request.POST.get('status')

    if new_status in dict(Invoice.STATUS_CHOICES):
        invoice.status = new_status
        if new_status == 'paid' and not invoice.paid_date:
            invoice.paid_date = timezone.now().date()
        invoice.save(update_fields=['status', 'paid_date', 'updated_at'])

    return render(request, 'partials/invoice_status_badge.html', {'invoice': invoice})


@login_required
def invoice_add_item(request, pk):
    """HTMX: add line item and return updated items section."""
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)

    if request.method == 'POST':
        form = InvoiceItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.invoice = invoice
            item.order = invoice.items.count()
            item.save()
            invoice.recalculate_totals()
            invoice.save(update_fields=['subtotal_ht', 'total_tax', 'total_ttc', 'discount_amount', 'updated_at'])
            form = InvoiceItemForm()  # reset form
        # render with errors if invalid
    else:
        form = InvoiceItemForm()

    return render(request, 'partials/invoice_items.html', {
        'invoice': invoice,
        'items': invoice.items.all(),
        'item_form': form,
    })


@login_required
@require_POST
def invoice_delete_item(request, pk, item_pk):
    """HTMX: remove line item and return updated items section."""
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)
    item = get_object_or_404(InvoiceItem, pk=item_pk, invoice=invoice)
    item.delete()
    invoice.recalculate_totals()
    invoice.save(update_fields=['subtotal_ht', 'total_tax', 'total_ttc', 'discount_amount', 'updated_at'])

    return render(request, 'partials/invoice_items.html', {
        'invoice': invoice,
        'items': invoice.items.all(),
        'item_form': InvoiceItemForm(),
    })


@login_required
@require_POST
def add_payment(request, pk):
    company = get_company(request.user)
    invoice = get_object_or_404(Invoice, pk=pk, company=company)
    form = PaymentForm(request.POST)

    if form.is_valid():
        payment = form.save(commit=False)
        payment.invoice = invoice
        payment.save()

        # Auto-close invoice when fully paid
        total_paid = invoice.payments.aggregate(t=Sum('amount'))['t'] or Decimal('0')
        if total_paid >= invoice.total_ttc:
            invoice.status = 'paid'
            invoice.paid_date = payment.payment_date
            invoice.save(update_fields=['status', 'paid_date', 'updated_at'])

        messages.success(request, f'Paiement de {payment.amount} € enregistré.')
    else:
        messages.error(request, 'Erreur lors de l\'enregistrement du paiement.')

    return redirect('invoice_detail', pk=pk)


# ─── Clients ──────────────────────────────────────────────────────────────────

@login_required
def client_list(request):
    company = get_company(request.user)
    clients = Client.objects.filter(company=company, is_active=True).order_by('name')
    search = request.GET.get('q', '').strip()

    if search:
        clients = clients.filter(Q(name__icontains=search) | Q(email__icontains=search) | Q(city__icontains=search))

    ctx = {'clients': clients, 'search': search, 'company': company}

    if request.htmx:
        return render(request, 'partials/client_table.html', ctx)
    return render(request, 'clients/list.html', ctx)


@login_required
def client_create(request):
    company = get_company(request.user)

    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save(commit=False)
            client.company = company
            client.save()
            messages.success(request, f'Client <strong>{client.name}</strong> créé.')
            if request.htmx:
                response = HttpResponse(status=204)
                response['HX-Trigger'] = 'clientCreated'
                return response
            return redirect('client_list')
    else:
        form = ClientForm()

    tpl = 'partials/client_form_modal.html' if request.htmx else 'clients/form.html'
    return render(request, tpl, {'form': form, 'company': company, 'title': 'Nouveau client'})


@login_required
def client_edit(request, pk):
    company = get_company(request.user)
    client = get_object_or_404(Client, pk=pk, company=company)

    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
        if form.is_valid():
            form.save()
            messages.success(request, 'Client mis à jour.')
            return redirect('client_list')
    else:
        form = ClientForm(instance=client)

    return render(request, 'clients/form.html', {
        'form': form, 'client': client, 'company': company, 'title': f'Modifier {client.name}',
    })


@login_required
def client_detail(request, pk):
    company = get_company(request.user)
    client = get_object_or_404(Client, pk=pk, company=company)
    invoices = client.invoices.order_by('-issue_date')
    quotes = client.quotes.order_by('-issue_date')

    return render(request, 'clients/detail.html', {
        'client': client, 'invoices': invoices, 'quotes': quotes, 'company': company,
    })


# ─── Quotes ───────────────────────────────────────────────────────────────────

@login_required
def quote_list(request):
    company = get_company(request.user)
    qs = Quote.objects.filter(company=company).select_related('client').order_by('-issue_date')

    status_filter = request.GET.get('status', '').strip()
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if search:
        qs = qs.filter(Q(number__icontains=search) | Q(client__name__icontains=search))

    ctx = {
        'quotes': qs, 'status_filter': status_filter, 'search': search,
        'status_choices': Quote.STATUS_CHOICES, 'company': company,
    }

    if request.htmx:
        return render(request, 'partials/quote_table.html', ctx)
    return render(request, 'quotes/list.html', ctx)


@login_required
def quote_create(request):
    company = get_company(request.user)

    if request.method == 'POST':
        form = QuoteForm(request.POST, company=company)
        if form.is_valid():
            q = form.save(commit=False)
            q.company = company
            q.number = _next_number(Quote.objects.filter(company=company), company.quote_prefix)
            q.save()
            messages.success(request, f'Devis <strong>{q.number}</strong> créé.')
            return redirect('quote_detail', pk=q.pk)
    else:
        valid_until = timezone.now().date() + datetime.timedelta(days=30)
        form = QuoteForm(company=company, initial={'valid_until': valid_until})

    return render(request, 'quotes/form.html', {
        'form': form, 'company': company, 'title': 'Nouveau devis', 'action': 'Créer le devis',
    })


@login_required
def quote_detail(request, pk):
    company = get_company(request.user)
    quote = get_object_or_404(Quote, pk=pk, company=company)

    return render(request, 'quotes/detail.html', {
        'quote': quote, 'items': quote.items.all(),
        'item_form': QuoteItemForm(), 'company': company,
    })


@login_required
def quote_add_item(request, pk):
    company = get_company(request.user)
    quote = get_object_or_404(Quote, pk=pk, company=company)

    if request.method == 'POST':
        form = QuoteItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.quote = quote
            item.order = quote.items.count()
            item.save()
            quote.recalculate_totals()
            quote.save(update_fields=['subtotal_ht', 'total_tax', 'total_ttc', 'discount_amount', 'updated_at'])
            form = QuoteItemForm()
    else:
        form = QuoteItemForm()

    return render(request, 'partials/quote_items.html', {
        'quote': quote, 'items': quote.items.all(), 'item_form': form,
    })


@login_required
@require_POST
def quote_delete_item(request, pk, item_pk):
    company = get_company(request.user)
    quote = get_object_or_404(Quote, pk=pk, company=company)
    item = get_object_or_404(QuoteItem, pk=item_pk, quote=quote)
    item.delete()
    quote.recalculate_totals()
    quote.save(update_fields=['subtotal_ht', 'total_tax', 'total_ttc', 'discount_amount', 'updated_at'])

    return render(request, 'partials/quote_items.html', {
        'quote': quote, 'items': quote.items.all(), 'item_form': QuoteItemForm(),
    })


@login_required
@require_POST
def quote_update_status(request, pk):
    company = get_company(request.user)
    quote = get_object_or_404(Quote, pk=pk, company=company)
    new_status = request.POST.get('status')
    if new_status in dict(Quote.STATUS_CHOICES):
        quote.status = new_status
        quote.save(update_fields=['status', 'updated_at'])
    return render(request, 'partials/quote_status_badge.html', {'quote': quote})


@login_required
def quote_to_invoice(request, pk):
    """Convert accepted quote to invoice."""
    company = get_company(request.user)
    quote = get_object_or_404(Quote, pk=pk, company=company)

    if quote.status != 'accepted':
        messages.error(request, 'Le devis doit être accepté avant conversion.')
        return redirect('quote_detail', pk=pk)

    due_date = timezone.now().date() + datetime.timedelta(days=company.payment_terms)
    invoice = Invoice.objects.create(
        company=company,
        client=quote.client,
        number=_next_number(Invoice.objects.filter(company=company), company.invoice_prefix),
        status='draft',
        issue_date=timezone.now().date(),
        due_date=due_date,
        notes=quote.notes,
        payment_terms=company.payment_terms,
    )

    for item in quote.items.all():
        InvoiceItem.objects.create(
            invoice=invoice,
            description=item.description,
            quantity=item.quantity,
            unit_price=item.unit_price,
            tax_rate=item.tax_rate,
            unit=item.unit,
            order=item.order,
        )

    invoice.recalculate_totals()
    invoice.save()

    quote.status = 'invoiced'
    quote.invoice = invoice
    quote.save(update_fields=['status', 'invoice', 'updated_at'])

    messages.success(request, f'Facture <strong>{invoice.number}</strong> créée depuis le devis {quote.number}.')
    return redirect('invoice_detail', pk=invoice.pk)


# ─── Settings ─────────────────────────────────────────────────────────────────

@login_required
def company_settings(request):
    company = get_company(request.user)

    if request.method == 'POST':
        form = CompanyForm(request.POST, request.FILES, instance=company)
        if form.is_valid():
            form.save()
            messages.success(request, 'Paramètres enregistrés.')
            return redirect('company_settings')
    else:
        form = CompanyForm(instance=company)

    return render(request, 'settings/company.html', {'form': form, 'company': company})
