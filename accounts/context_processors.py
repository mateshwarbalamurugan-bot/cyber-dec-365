def user_profile_context(request):
    if request.user.is_authenticated:
        try:
            profile = request.user.profile
            return {
                'current_profile': profile,
                'is_admin': profile.is_admin,
                'is_auditor': profile.is_auditor,
                'is_client': profile.is_client,
                'user_org': profile.organization,
            }
        except Exception:
            return {
                'current_profile': None,
                'is_admin': request.user.is_superuser,
                'is_auditor': False,
                'is_client': False,
                'user_org': None,
            }
    return {
        'current_profile': None,
        'is_admin': False,
        'is_auditor': False,
        'is_client': False,
        'user_org': None,
    }
