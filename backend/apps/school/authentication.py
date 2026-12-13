from uuid import UUID

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import School
from .support import active_support_session, audit_support_request


class SchoolContextJWTAuthentication(JWTAuthentication):
    """Validate the tenant header against membership or an active support session."""

    def authenticate(self, request):
        authenticated = super().authenticate(request)
        if authenticated is None:
            return None

        user, token = authenticated
        school_id = request.headers.get("X-School-ID")
        path = request.path or ""
        support_action = path.endswith(
            ("/schools/start-support-context/", "/schools/end-support-context/")
        )
        # Account-level routes must work even with a stale/wrong X-School-ID
        account_open = path.endswith(
            (
                "/accounts/change-password/",
                "/accounts/me/",
                "/accounts/token/",
                "/accounts/token/refresh/",
            )
        )
        password_change = path.endswith("/accounts/change-password/")
        if account_open:
            return authenticated
        if (
            user.is_superuser
            and request.method not in ("GET", "HEAD", "OPTIONS")
            and not support_action
            and not password_change
        ):
            raise PermissionDenied("Platform administration is read-only.")
        if support_action:
            return authenticated
        if request.method == "POST" and path.rstrip("/") == "/api/schools":
            return authenticated

        if not school_id:
            return authenticated

        try:
            parsed_school_id = UUID(school_id)
        except (TypeError, ValueError):
            raise ValidationError({"school_id": "A valid school ID is required."})

        school = School.objects.filter(pk=parsed_school_id).first()
        if school is None:
            raise ValidationError({"school_id": "The selected school does not exist."})

        if user.is_superuser:
            session = active_support_session(user)
            support_session_id = request.headers.get("X-School-Support-ID")
            if (
                not session
                or session.school_id != school.id
                or support_session_id != str(session.id)
            ):
                raise PermissionDenied("Start an authorized school-support session first.")
            if (
                request.method not in ("GET", "HEAD", "OPTIONS")
                and not support_action
                and not password_change
            ):
                raise PermissionDenied("School-support access is read-only.")
            audit_support_request(request, session, user)
        else:
            is_member = school.users.filter(pk=user.pk).exists()
            is_owner = school.owner_id is not None and str(school.owner_id) == str(user.pk)
            if not is_member and not is_owner:
                raise PermissionDenied("You do not have access to this school.")
            if is_owner and not is_member:
                try:
                    school.users.add(user)
                except Exception:
                    pass

        return user, token
