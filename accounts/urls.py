from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('demo-login/', views.quick_demo_login_view, name='quick_demo_login'),
    path('logout/', views.logout_view, name='logout'),
]
