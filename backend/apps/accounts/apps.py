from django.apps import AppConfig
from django.core.exceptions import ImproperlyConfigured


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    verbose_name = "Accounts"

    def ready(self) -> None:
        import apps.accounts.signals
        import apps.accounts.auth_strategies.google
        import apps.accounts.auth_strategies.facebook

        from apps.accounts.choices.social_provider import SocialProvider
        from apps.accounts.auth_strategies.registry import auth_strategy_registry

        declared = set(SocialProvider.values)
        registered = set(auth_strategy_registry.supported_providers)
        if declared != registered:
            raise ImproperlyConfigured(
                f"Social provider mismatch: declared={sorted(declared)} "
                f"registered={sorted(registered)}"
            )