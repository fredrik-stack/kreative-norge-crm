"""Historical image scope, never a private access grant or a second resolver."""
from django.db import connection
from django.db.models import BooleanField,F,Func


def annotate_history(queryset,*,release=False):
    prefix='selection__' if release else ''
    return queryset.annotate(_image_home_history=Func(
        F(prefix+'organization_id'),F(prefix+'tenant_id'),F(prefix+'created_at'),
        function='crm_image_historical_scope',output_field=BooleanField()))


def selection_scope_valid(selection,organization=None,*,historical_proof=None):
    organization=organization or selection.organization
    if selection.organization_id!=organization.pk:return False
    if selection.tenant_id==organization.tenant_id:return True
    if organization.sharing_domain_id is None:return False
    proof=getattr(selection,'_image_home_history',None) if historical_proof is None else historical_proof
    if proof is not None:return proof is True
    if getattr(selection,'created_at',None) is None:return False
    with connection.cursor() as cursor:
        cursor.execute('SELECT crm_image_historical_scope(%s,%s,%s)',[organization.pk,selection.tenant_id,selection.created_at])
        return cursor.fetchone()[0] is True
