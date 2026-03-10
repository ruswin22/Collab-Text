from django.shortcuts import render
from .document import get_document

def index(request):
    doc = get_document()
    return render(request, 'core/index.html', {
        'site_id': doc.site_id
    })
