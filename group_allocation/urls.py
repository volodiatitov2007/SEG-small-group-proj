from django.contrib import admin
from django.urls import path

from allocations import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('log_in/', views.log_in, name='log_in'),
    path('log_out/', views.log_out, name='log_out'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('projects/', views.project_list, name='project_list'),
    path('projects/new/', views.project_create, name='project_create'),
    path('projects/<int:project_id>/', views.project_detail, name='project_detail'),
    path('projects/<int:project_id>/edit/', views.project_update, name='project_update'),
    path('projects/<int:project_id>/delete/', views.project_delete, name='project_delete'),
    path('projects/<int:project_id>/upload/', views.cohort_upload, name='cohort_upload'),
    path('cohorts/<int:cohort_id>/', views.cohort_detail, name='cohort_detail'),
    path('cohorts/<int:cohort_id>/delete/', views.cohort_delete, name='cohort_delete'),
    path('runs/<int:run_id>/', views.run_detail, name='run_detail'),
    path('runs/<int:run_id>/export.csv', views.export_run_csv, name='export_run_csv'),
    path('projects/<int:project_id>/run/', views.start_run, name='run_allocation'),
    path('profile/', views.profile, name='profile'),
    path('password/', views.password, name='password'),
    path('users/', views.user_list, name='user_list'),
    path('users/create/', views.user_create, name='user_create'),
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path('users/<int:user_id>/update/', views.user_update, name='user_update'),
    path('users/<int:user_id>/delete/', views.user_delete, name='user_delete'),
    path('projects/<int:project_id>/policies/', views.policy_list, name='policy_list'),
    path('projects/<int:project_id>/policies/new/', views.policy_create, name='policy_create'),
    path('policies/<int:policy_id>/edit/', views.policy_update, name='policy_update'),
    path('policies/<int:policy_id>/delete/', views.policy_delete, name='policy_delete'),
]
