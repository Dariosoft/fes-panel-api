from django.http import JsonResponse


def live(_request):
    return JsonResponse({"status": "live"})


def ready(_request):
    return JsonResponse({"status": "ready"})
