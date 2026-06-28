from django.urls import path
from . import views
from . import auth_views

urlpatterns = [
    path('', views.index, name='index'),

    # Auth endpoints
    path('api/auth/wallet/nonce/', auth_views.wallet_nonce_view, name='auth_wallet_nonce'),
    path('api/auth/login/', auth_views.login_view, name='auth_login'),
    path('api/auth/wallet-login/', auth_views.wallet_login_view, name='auth_wallet_login'),
    path('api/auth/refresh/', auth_views.refresh_view, name='auth_refresh'),
    path('api/auth/me/', auth_views.me_view, name='auth_me'),
    
    # Medicine CRUD endpoints
    path('api/medicines/', views.medicine_list, name='medicine_list'),
    path('api/medicines/<str:medicine_id>/', views.medicine_detail, name='medicine_detail'),
    
    # Medicine records (supply chain tracking)
    path('api/records/', views.medicine_records, name='medicine_records'),
    path('api/records/<str:medicine_id>/', views.medicine_records, name='medicine_records_by_id'),
    
    # Search endpoint
    path('api/search/', views.medicine_search, name='medicine_search'),

    # Batch lookup endpoints for frontend / QR scanner
    path('api/batches/<str:batch_number>/history/', views.batch_history, name='batch_history'),
    path('api/batches/<str:batch_number>/qr/', views.batch_qr, name='batch_qr'),

    # Blockchain read-only diagnostics
    path('api/blockchain/status/', views.blockchain_status, name='blockchain_status'),
    path('api/blockchain/sync-audit/', views.blockchain_sync_audit, name='blockchain_sync_audit'),
    path('api/blockchain/lots/<int:blockchain_lot_id>/', views.blockchain_lot, name='blockchain_lot'),
    path('api/blockchain/lots/<int:blockchain_lot_id>/history/', views.blockchain_lot_history, name='blockchain_lot_history'),
    path('api/blockchain/events/', views.blockchain_events, name='blockchain_events'),
    path('api/blockchain/roles/', views.blockchain_roles_list, name='blockchain_roles_list'),
    path('api/blockchain/roles/add/', views.blockchain_role_add, name='blockchain_role_add'),
    path('api/blockchain/roles/revoke/', views.blockchain_role_revoke, name='blockchain_role_revoke'),
    path('api/blockchain/roles/activate/', views.blockchain_role_activate, name='blockchain_role_activate'),
]
