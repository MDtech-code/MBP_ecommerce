import uuid

from apps.core.logging import reset_request_id, set_request_id


class RequestIDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.id = str(uuid.uuid4())
        token = set_request_id(request.id)

        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request.id
            return response
        finally:
            reset_request_id(token)