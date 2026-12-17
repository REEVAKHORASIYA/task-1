from django.urls import path
from .views import ask, assistant_page

urlpatterns = [
    path("", assistant_page, name="assistant"),
    path("ask/", ask, name="assistant_ask"),
]
