from rest_framework_simplejwt.tokens import RefreshToken


def issue_token_pair(user):
    """
    Mint an access/refresh pair. The ``tv`` (token version) claim ties every token to the user's
    current ``token_version``: bumping it on password change, deactivation or "log out everywhere"
    instantly invalidates all previously issued tokens.

    Role and company are deliberately NOT embedded: authorization data is always re-read from
    the database so a role change or suspension takes effect on the very next request.
    """
    refresh = RefreshToken.for_user(user)
    refresh["tv"] = user.token_version
    return {"access": str(refresh.access_token), "refresh": str(refresh)}
