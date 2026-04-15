from django.urls import path
from . import views
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path('', views.base, name='base'),
    path('home', views.home, name='home'),
    path('editaudits', views.editaudits, name='editaudits'),
    path('containerslist', views.containerslist, name='containerslist'),
    path('containerslist/<int:id>/', views.containeranalisys, name='containeranalisys'),
    path('containerslist/<int:id>/done', views.containeranalisysdone, name='containeranalisysdone'),
    path('newaudit', views.newaudit, name='newaudit'),
    path('newaudit/<str:unique_ref>/', views.auditinput, name='auditinput'),
    path('newaudit/<str:unique_ref>/output-<int:container_id>/', views.auditoutput, name='auditoutput'),
    path('newaudit/<str:unique_ref>/check/', views.auditcheck, name='auditcheck'),
    path('newaudit/<path:unique_ref>/excel/', views.export_audit_excel, name='export_audit_excel'),
    path('newaudit/<path:unique_ref>/summary/', views.auditsummary, name='auditsummary'),

    # New URLs for editing and deleting containers
    path('container/<int:container_id>/edit/', views.edit_outputs, name='edit_outputs'),
    path('container/<int:container_id>/delete/', views.delete_container, name='delete_container'),
    path('audit/<int:audit_id>/edit/', views.edit_audit, name='edit_audit'),
    path('audit/<int:audit_id>/delete/', views.delete_audit, name='delete_audit'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


