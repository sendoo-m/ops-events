def can_hijack(*, hijacker, hijacked):
    """Who may use *Login as*.

    * Superusers may log in as any active user.
    * Holders of ``accounts.hijack_user`` may log in as active, non-superuser users.
    * Nobody logs in as themselves.
    """
    if not hijacked or not hijacked.is_active or hijacker.pk == hijacked.pk:
        return False
    if hijacker.is_superuser:
        return True
    return hijacker.has_perm("accounts.hijack_user") and not hijacked.is_superuser
