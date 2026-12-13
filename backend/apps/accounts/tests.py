from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.school.models import School

# Create your tests here.


class PublicSignupTests(APITestCase):
    def test_signup_is_school_admin_and_becomes_school_owner(self):
        response = self.client.post(
            "/api/accounts/users/",
            {
                "email": "new-owner@example.test",
                "password": "safe-test-password",
                "first_name": "New",
                "last_name": "Owner",
                "role": "SUPER_ADMIN",
                "role_codes": ["SUPER_ADMIN"],
                "is_staff": True,
                "is_superuser": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        user = User.objects.get(email="new-owner@example.test")
        self.assertEqual(user.role, User.Role.SCHOOL_ADMIN)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)

        unrelated_school = School.objects.create(name="Unrelated School")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}",
            HTTP_X_SCHOOL_ID=str(unrelated_school.pk),
        )
        school_response = self.client.post(
            "/api/schools/",
            {"name": "New Owner School"},
            format="json",
        )

        self.assertEqual(school_response.status_code, 201, school_response.data)
        school = School.objects.get(pk=school_response.data["id"])
        self.assertEqual(school.owner_id, user.pk)
        self.assertTrue(school.users.filter(pk=user.pk).exists())
        self.assertEqual(school.assign_admission_number_on, "ENROLL")
        self.assertEqual(school.receipt_prefix, "")
        self.assertEqual(user.role, User.Role.SCHOOL_ADMIN)

    def test_user_manager_defaults_to_school_admin_not_superuser(self):
        user = User.objects.create_user(
            email="default-role@example.test",
            password="safe-test-password",
        )

        self.assertEqual(user.role, User.Role.SCHOOL_ADMIN)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
