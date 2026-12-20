from decimal import Decimal

from django.http import QueryDict
from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from .serializers import StudentCreateUpdateSerializer


class StudentCreateUpdateSerializerInputTests(SimpleTestCase):
    def test_normalizes_multipart_values_to_scalars(self):
        data = QueryDict("first_name=Ana&primary_guardian_phone=0712345678")
        serializer = StudentCreateUpdateSerializer(data=data)

        self.assertEqual(
            serializer._raw_intake_data(),
            {"first_name": "Ana", "primary_guardian_phone": "0712345678"},
        )

    def test_opening_amount_accepts_currency_precision(self):
        serializer = StudentCreateUpdateSerializer()

        self.assertEqual(
            serializer._opening_amount({"amount_paid": "1,200.50"}),
            Decimal("1200.50"),
        )

    def test_opening_amount_rejects_invalid_values_instead_of_defaulting_to_zero(self):
        serializer = StudentCreateUpdateSerializer()

        with self.assertRaises(ValidationError):
            serializer._opening_amount({"amount_paid": "not-a-number"})
