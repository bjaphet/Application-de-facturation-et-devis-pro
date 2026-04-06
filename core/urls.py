from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    path('htmx/stats/', views.dashboard_stats, name='dashboard_stats'),

    # Factures
    path('factures/', views.invoice_list, name='invoice_list'),
    path('factures/nouveau/', views.invoice_create, name='invoice_create'),
    path('factures/<int:pk>/', views.invoice_detail, name='invoice_detail'),
    path('factures/<int:pk>/modifier/', views.invoice_edit, name='invoice_edit'),
    path('factures/<int:pk>/supprimer/', views.invoice_delete, name='invoice_delete'),
    path('factures/<int:pk>/statut/', views.invoice_update_status, name='invoice_update_status'),
    path('factures/<int:pk>/articles/ajouter/', views.invoice_add_item, name='invoice_add_item'),
    path('factures/<int:pk>/articles/<int:item_pk>/supprimer/', views.invoice_delete_item, name='invoice_delete_item'),
    path('factures/<int:pk>/paiement/', views.add_payment, name='add_payment'),

    # Clients
    path('clients/', views.client_list, name='client_list'),
    path('clients/nouveau/', views.client_create, name='client_create'),
    path('clients/<int:pk>/', views.client_detail, name='client_detail'),
    path('clients/<int:pk>/modifier/', views.client_edit, name='client_edit'),

    # Devis
    path('devis/', views.quote_list, name='quote_list'),
    path('devis/nouveau/', views.quote_create, name='quote_create'),
    path('devis/<int:pk>/', views.quote_detail, name='quote_detail'),
    path('devis/<int:pk>/statut/', views.quote_update_status, name='quote_update_status'),
    path('devis/<int:pk>/articles/ajouter/', views.quote_add_item, name='quote_add_item'),
    path('devis/<int:pk>/articles/<int:item_pk>/supprimer/', views.quote_delete_item, name='quote_delete_item'),
    path('devis/<int:pk>/facturer/', views.quote_to_invoice, name='quote_to_invoice'),

    # Paramètres
    path('parametres/', views.company_settings, name='company_settings'),
]
