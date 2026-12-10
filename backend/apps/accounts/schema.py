from drf_spectacular.extensions import OpenApiAuthenticationExtension


class NexoraJWTScheme(OpenApiAuthenticationExtension):
    """Tell OpenAPI that our JWT authentication class is an HTTP Bearer scheme."""

    target_class = "apps.accounts.authentication.NexoraJWTAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
