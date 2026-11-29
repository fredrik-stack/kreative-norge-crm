"""One-way legacy boundary. Empty authority registry preserves ordinary runtime.

A record is a verified maintenance transition, never a user permission grant.
No HTTP endpoint, signal or startup path creates it.
"""
from django.http import JsonResponse
from django.urls import resolve,Resolver404
from .models import SharingDomainAuthority,Tenant


class ManagedAuthorityMiddleware:
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        path=request.path_info
        if not path.startswith(('/api/tenants/','/admin/','/api/public/','/public/','/api/categories/','/api/subcategories/')):
            return self.get_response(request)
        try:match=resolve(path)
        except Resolver404:return self.get_response(request)
        code=None;status=403
        if 'admin' in match.app_names:
            if SharingDomainAuthority.objects.exists():code='managed_admin_unavailable'
        elif path.startswith(('/api/categories/','/api/subcategories/')):
            if request.method not in ('GET','HEAD','OPTIONS') and SharingDomainAuthority.objects.exists():
                code='managed_taxonomy_writer_unavailable'
        elif path.startswith(('/api/public/','/public/')):
            from .services.canonical_public import serve_public
            return serve_public(request,self.get_response)
        else:
            cls=getattr(match.func,'cls',None);tenant=match.kwargs.get('tenant_id')
            if cls is not None and cls.__module__=='crm.views' and tenant is not None:
                if Tenant.objects.filter(pk=tenant,sharing_domain__sharingdomainauthority__isnull=False).exists():
                    code='managed_legacy_route_closed'
        if code:
            response=JsonResponse({'code':code,'detail':'Denne inngangen er ikke tilgjengelig etter autoritetsovergangen.'},status=status)
            response['Cache-Control']='private, no-store, max-age=0';return response
        return self.get_response(request)
