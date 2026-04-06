from .models import Company


def company_context(request):
    if request.user.is_authenticated:
        try:
            company = request.user.company
        except Company.DoesNotExist:
            company = None
        return {'current_company': company}
    return {}
