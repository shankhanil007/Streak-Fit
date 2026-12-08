from django.contrib import admin
from django.urls import path, include
from home import views


urlpatterns = [
    path('', views.home, name="home"),
    path('landmarks', views.landmarks, name="landmarks")
]