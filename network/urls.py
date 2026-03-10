from django.urls import path
from . import views

urlpatterns = [
    path('add_peer/', views.add_peer, name='add_peer'),
    path('receive_sync/', views.receive_sync, name='receive_sync'),
    path('get_peers/', views.get_peers, name='get_peers'),
]
