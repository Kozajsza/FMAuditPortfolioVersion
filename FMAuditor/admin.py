from django.contrib import admin
from .models import Audit, Container, AuditOutput



admin.site.register(Audit)
admin.site.register(Container)
admin.site.register(AuditOutput)

