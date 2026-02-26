from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.index, name="home"),
    path("about/", views.about, name="about"),
    path("app-dashboard/", views.dashboard, name="dashboard"),
    path("contact/", views.contact, name="contact"),
]
