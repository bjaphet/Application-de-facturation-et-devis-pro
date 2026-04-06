"""
Usage: python manage.py seed_data
Creates a demo user and sample data for testing.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from core.models import Company, Client, Invoice, InvoiceItem, Quote, QuoteItem, Payment
from decimal import Decimal
import datetime
import random


CLIENTS = [
    ('Tech Solutions SAS', 'company', 'contact@techsolutions.fr', '01 23 45 67 89', 'Paris'),
    ('Studio Créatif SARL', 'company', 'hello@studiocreative.fr', '04 91 23 45 67', 'Marseille'),
    ('Marie Dupont', 'individual', 'marie.dupont@email.fr', '06 12 34 56 78', 'Lyon'),
    ('Innov Corp', 'company', 'info@innovcorp.fr', '05 56 78 90 12', 'Bordeaux'),
    ('Jean-Pierre Martin', 'individual', 'jp.martin@gmail.fr', '06 98 76 54 32', 'Toulouse'),
    ('Digital Agency', 'company', 'contact@digitalagency.fr', '01 98 76 54 32', 'Nantes'),
]

SERVICES = [
    ('Développement web', 'heure', Decimal('90')),
    ('Design UI/UX', 'heure', Decimal('80')),
    ('Conseil stratégique', 'jour', Decimal('750')),
    ('Formation', 'jour', Decimal('600')),
    ('Maintenance mensuelle', 'forfait', Decimal('350')),
    ('Audit SEO', 'forfait', Decimal('1200')),
    ('Intégration API', 'heure', Decimal('95')),
    ('Rédaction de contenu', 'article', Decimal('150')),
]


class Command(BaseCommand):
    help = 'Crée des données de démonstration'

    def handle(self, *args, **options):
        self.stdout.write('🌱 Création des données de démonstration...')

        # Create demo user
        user, created = User.objects.get_or_create(
            username='demo',
            defaults={
                'email': 'demo@facturo.fr',
                'first_name': 'Alexandre',
                'last_name': 'Bernard',
                'is_staff': False,
            }
        )
        if created:
            user.set_password('demo1234')
            user.save()
            self.stdout.write(f'  ✅ Utilisateur créé: demo / demo1234')
        else:
            self.stdout.write(f'  ℹ️  Utilisateur existant: demo')

        # Create/update company
        company, _ = Company.objects.get_or_create(user=user)
        company.name = 'Bernard & Associés'
        company.address = '12 Rue de la Paix'
        company.city = 'Paris'
        company.postal_code = '75001'
        company.country = 'France'
        company.phone = '01 42 68 90 12'
        company.email = 'contact@bernard-associes.fr'
        company.siret = '88765432100019'
        company.vat_number = 'FR12345678901'
        company.invoice_prefix = 'FAC'
        company.quote_prefix = 'DEV'
        company.payment_terms = 30
        company.bank_name = 'BNP Paribas'
        company.bank_iban = 'FR76 1234 5678 9012 3456 7890 123'
        company.bank_bic = 'BNPAFRPP'
        company.invoice_footer = 'Paiement sous 30 jours. Pénalités de retard : 3× le taux légal.'
        company.save()

        # Create clients
        clients = []
        for name, ctype, email, phone, city in CLIENTS:
            c, _ = Client.objects.get_or_create(company=company, name=name, defaults={
                'client_type': ctype,
                'email': email,
                'phone': phone,
                'city': city,
                'country': 'France',
            })
            clients.append(c)

        self.stdout.write(f'  ✅ {len(clients)} clients créés')

        # Clear existing invoices/quotes for demo user
        Invoice.objects.filter(company=company).delete()
        Quote.objects.filter(company=company).delete()

        today = timezone.now().date()
        statuses = ['paid', 'paid', 'paid', 'sent', 'sent', 'overdue', 'draft', 'cancelled']
        inv_count = 0

        for i in range(1, 25):
            client = random.choice(clients)
            issue_date = today - datetime.timedelta(days=random.randint(5, 180))
            due_date = issue_date + datetime.timedelta(days=30)
            status = random.choice(statuses)

            inv = Invoice.objects.create(
                company=company,
                client=client,
                number=f"FAC-{today.year}-{i:04d}",
                status=status,
                issue_date=issue_date,
                due_date=due_date,
                payment_terms=30,
                paid_date=due_date if status == 'paid' else None,
                notes='Merci pour votre confiance. Paiement sous 30 jours.',
            )

            # Add 1-4 items
            for j in range(random.randint(1, 4)):
                service, unit, price = random.choice(SERVICES)
                qty = Decimal(str(random.randint(1, 20))) if unit == 'heure' else Decimal(str(random.randint(1, 5)))
                InvoiceItem.objects.create(
                    invoice=inv,
                    description=service,
                    quantity=qty,
                    unit_price=price,
                    tax_rate=Decimal('20'),
                    unit=unit,
                    order=j,
                )

            inv.recalculate_totals()
            inv.save()

            if status == 'paid':
                Payment.objects.create(
                    invoice=inv,
                    amount=inv.total_ttc,
                    payment_date=due_date,
                    method='bank_transfer',
                    reference=f"VIR-{i:05d}",
                )

            inv_count += 1

        self.stdout.write(f'  ✅ {inv_count} factures créées')

        # Create quotes
        q_count = 0
        for i in range(1, 9):
            client = random.choice(clients)
            issue_date = today - datetime.timedelta(days=random.randint(1, 60))
            valid_until = issue_date + datetime.timedelta(days=30)
            q_status = random.choice(['draft', 'sent', 'accepted', 'rejected'])

            q = Quote.objects.create(
                company=company,
                client=client,
                number=f"DEV-{today.year}-{i:04d}",
                status=q_status,
                issue_date=issue_date,
                valid_until=valid_until,
                notes='Devis valable 30 jours. Prix nets HT.',
            )

            for j in range(random.randint(1, 3)):
                service, unit, price = random.choice(SERVICES)
                qty = Decimal(str(random.randint(1, 10)))
                QuoteItem.objects.create(
                    quote=q,
                    description=service,
                    quantity=qty,
                    unit_price=price,
                    tax_rate=Decimal('20'),
                    unit=unit,
                    order=j,
                )

            q.recalculate_totals()
            q.save()
            q_count += 1

        self.stdout.write(f'  ✅ {q_count} devis créés')

        self.stdout.write(self.style.SUCCESS(
            '\n🎉 Données de démonstration créées avec succès!\n'
            '   Connexion: demo / demo1234\n'
            '   URL: http://localhost:8000/\n'
        ))
