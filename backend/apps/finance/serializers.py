import uuid
from decimal import Decimal
from rest_framework import serializers
from django.db import transaction
from django.utils import timezone
from .models import (
    FeeCategory, FeeItem, FeeStructure, FeeStructureItem, PaymentPlan, PaymentPlanInstallment, StudentFeeAssignment,
    Invoice,InvoiceLine, Payment
)
from apps.school.models import School
from apps.school.serializers import SchoolSerializer
from apps.academics.models import GradeLevel
from apps.academics.serializers import GradeLevelSerializer
from apps.students.models import Student, StudentGuardian
from apps.students.serializers import StudentSerializer, StudentGuardianSerializer
from apps.school.support import selected_school


def _selected_school_for_serializer(serializer):
    return selected_school(serializer.context["request"])

class FeeCategoryLiteSerializer(serializers.ModelSerializer):
    """id/name only — for fee structure form dropdowns."""
    class Meta:
        model = FeeCategory
        fields = ["id", "name", "is_mandatory", "display_order"]


class FeeCategorySerializer(serializers.ModelSerializer):

    school = SchoolSerializer(read_only=True)

    class Meta:
        model = FeeCategory
        fields = ['id', 'school', 'name', 'description', 'is_mandatory', 'display_order']
        read_only_fields = ['school']


class FeeCategoryCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeCategory
        fields = ['id', 'name', 'description', 'is_mandatory', 'display_order', 'school']

    def validate_school(self, value):
        if value != _selected_school_for_serializer(self):
            raise serializers.ValidationError("School must match the selected school.")
        return value

    def create(self, validated_data):
        from apps.finance.fee_catalog import _norm, canonical_category_name
        school = validated_data.get("school") or _selected_school_for_serializer(self)
        validated_data["school"] = school
        name = canonical_category_name(validated_data.get("name") or "")
        validated_data["name"] = name
        for existing in FeeCategory.objects.filter(school=school):
            if _norm(existing.name) == _norm(name):
                return existing
        return super().create(validated_data)

# --- Fee Item & Structure Serializers ---

class FeeItemSerializer(serializers.ModelSerializer):
    category = FeeCategorySerializer(read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    grade_levels = GradeLevelSerializer(many=True, read_only=True)

    class Meta:
        model = FeeItem
        fields = [
            'id', 'category', 'name','category_name', 'description',
            'frequency', 'is_active', 'is_statutory', 'is_optional', 'grade_levels'
        ]


class FeeItemLiteSerializer(serializers.ModelSerializer):
    """Compact fee-item payload for forms that do not need grade details."""
    category = FeeCategoryLiteSerializer(read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)

    class Meta:
        model = FeeItem
        fields = [
            "id", "category", "name", "category_name", "frequency",
            "is_active", "is_statutory", "is_optional",
        ]


class FeeItemCreateUpdateSerializer(serializers.ModelSerializer):
    grade_level_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=GradeLevel.objects.all(), required=False, write_only=True
    )

    class Meta:
        model = FeeItem
        fields = [
            'id', 'category', 'name', 'description',
            'frequency', 'is_active', 'is_statutory', 'is_optional', 'grade_level_ids'
        ]

    def validate_category(self, value):
        school = _selected_school_for_serializer(self)
        if value.school_id != school.id:
            raise serializers.ValidationError("Category does not belong to the selected school.")
        return value

    def validate_grade_level_ids(self, value):
        school = _selected_school_for_serializer(self)
        if any(grade_level.school_id != school.id for grade_level in value):
            raise serializers.ValidationError(
                "Grade levels must belong to the selected school."
            )
        return value

    def create(self, validated_data):
        grade_level_ids = validated_data.pop('grade_level_ids', [])
        school = _selected_school_for_serializer(self)
        name = validated_data.get("name") or ""
        from apps.finance.lunch import looks_like_meals_text, ensure_meals_fee_defaults
        from apps.finance.fee_catalog import (
            _norm,
            canonical_item_name,
            canonical_category_name,
            ensure_fee_catalog,
        )
        from apps.finance.models import FeeItem, FeeCategory

        if looks_like_meals_text(name):
            defaults = ensure_meals_fee_defaults(school)
            existing = defaults["item"]
            desc = validated_data.get("description")
            if desc and not (existing.description or "").strip():
                existing.description = desc
                existing.save(update_fields=["description"])
            if grade_level_ids:
                existing.grade_levels.add(*grade_level_ids)
            return existing

        # Canonicalise name (Fee → Tuition / school fee, Exams Fee → Exams, …)
        canon_name = canonical_item_name(name)
        validated_data["name"] = canon_name

        # Map category aliases → core category when possible
        cat = validated_data.get("category")
        if cat is not None:
            target_cat_name = canonical_category_name(cat.name)
            if _norm(target_cat_name) != _norm(cat.name):
                target_cat, _ = FeeCategory.objects.get_or_create(
                    school=school,
                    name=target_cat_name,
                    defaults={
                        "display_order": getattr(cat, "display_order", 100),
                        "is_mandatory": getattr(cat, "is_mandatory", False),
                    },
                )
                validated_data["category"] = target_cat
                cat = target_cat

        # School-wide case-insensitive reuse (avoids Exams vs exams fee clutter)
        for existing in FeeItem.objects.filter(category__school=school).select_related("category"):
            if _norm(existing.name) == _norm(canon_name):
                if not existing.is_active:
                    existing.is_active = True
                    existing.save(update_fields=["is_active"])
                if grade_level_ids:
                    existing.grade_levels.add(*grade_level_ids)
                return existing

        fee_item = FeeItem.objects.create(**validated_data)
        if grade_level_ids:
            fee_item.grade_levels.set(grade_level_ids)
        return fee_item

    def update(self, instance, validated_data):
        grade_level_ids = validated_data.pop('grade_level_ids', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if grade_level_ids is not None:
            instance.grade_levels.set(grade_level_ids)
        return instance

class FeeStructureItemLiteSerializer(serializers.ModelSerializer):
    """Enough for edit form / offer letter — no nested grade_levels trees."""
    item_name = serializers.SerializerMethodField()
    category_id = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    is_optional = serializers.SerializerMethodField()

    class Meta:
        model = FeeStructureItem
        fields = [
            "id",
            "item",
            "item_name",
            "category_id",
            "category_name",
            "amount",
            "is_optional",
        ]

    def get_item_name(self, obj):
        try:
            return obj.item.name
        except Exception:
            return "Fee item"

    def get_category_id(self, obj):
        try:
            return str(obj.item.category_id)
        except Exception:
            return None

    def get_category_name(self, obj):
        try:
            return obj.item.category.name
        except Exception:
            return "Fees"

    def get_is_optional(self, obj):
        try:
            # 1) Per-structure line flag (source of truth for structure form)
            if bool(getattr(obj, "is_optional", False)):
                return True
            # 2) Global catalogue optional
            if bool(getattr(obj.item, "is_optional", False)):
                return True
            # 3) Legacy M2M on structure
            structure = self.context.get("fee_structure") or getattr(
                obj, "structure", None
            )
            if structure is not None:
                cached = getattr(structure, "_prefetched_objects_cache", {}).get(
                    "available_optional_items"
                )
                if cached is not None:
                    return any(item.pk == obj.item_id for item in cached)
                return structure.available_optional_items.filter(pk=obj.item_id).exists()
            return False
        except Exception:
            return False


class FeeStructureItemSerializer(serializers.ModelSerializer):

    item = serializers.PrimaryKeyRelatedField(queryset=FeeItem.objects.all())
    item_details = FeeItemSerializer(source='item', read_only=True)
    category_name = serializers.CharField(source='item.category.name', read_only=True)

    class Meta:
        model = FeeStructureItem
        fields = ['id', 'item', 'item_details', 'category_name', 'amount']

    def validate_item(self, value):
        # Ensure item belongs to the same school as the parent structure
        structure = self.context.get("structure")
        if structure and value.category.school != structure.school:
            raise serializers.ValidationError(
                "Fee item does not belong to the same school as this fee structure."
            )
        return value

class FeeStructureListSerializer(serializers.ModelSerializer):
    """
    Fast list payload for Fee structures page.
    No nested FeeItem trees; total from annotation when present.
    """
    grade_level = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()
    mandatory_total = serializers.SerializerMethodField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if not request or request.query_params.get("include_mandatory_total") != "1":
            self.fields.pop("mandatory_total")

    class Meta:
        model = FeeStructure
        fields = [
            "id",
            "name",
            "grade_level",
            "academic_year",
            "billing_period_type",
            "period_name",
            "is_active",
            "total_amount",
            "mandatory_total",
            "updated_at",
        ]

    def get_grade_level(self, obj):
        g = getattr(obj, "grade_level", None)
        if not g:
            return None
        return {"id": str(g.id), "name": g.name, "short_name": getattr(g, "short_name", "") or ""}

    def get_total_amount(self, obj):
        # Prefer annotated value from queryset (one SQL GROUP BY)
        annotated = getattr(obj, "items_total", None)
        if annotated is not None:
            return annotated
        return obj.total_amount

    def get_mandatory_total(self, obj):
        return obj.mandatory_total


class FeeStructureSerializer(serializers.ModelSerializer):


    school = serializers.UUIDField(source="school_id", read_only=True)
    grade_level = serializers.SerializerMethodField()

    structure_items = FeeStructureItemLiteSerializer(many=True, read_only=True)
    available_optional_items = serializers.SerializerMethodField()

    total_amount = serializers.SerializerMethodField()

    def to_representation(self, instance):
        self.context["fee_structure"] = instance
        return super().to_representation(instance)

    def get_grade_level(self, obj):
        g = obj.grade_level
        if not g:
            return None
        return {"id": str(g.id), "name": g.name, "short_name": getattr(g, "short_name", "") or ""}

    def get_available_optional_items(self, obj):
        return [str(i.id) for i in obj.available_optional_items.all()]

    def get_total_amount(self, obj):
        annotated = getattr(obj, "items_total", None)
        if annotated is not None:
            return annotated
        return obj.total_amount

    class Meta:
        model = FeeStructure
        fields = [
            "id",
            "school",
            "name",
            "description",
            "grade_level",
            "academic_year",
            "billing_period_type",
            "period_name",
            "is_active",
            "total_amount",
            "structure_items",
            "available_optional_items",
            "created_at",
            "updated_at",
        ]

class FeeStructureItemWriteSerializer(serializers.Serializer):
    """Minimal write shape for structure lines — avoids nested read-only fields."""
    item = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    is_optional = serializers.BooleanField(required=False, default=False)

    def to_representation(self, instance):
        return {
            "item": instance.item_id,
            "amount": self.fields["amount"].to_representation(instance.amount),
            "is_optional": False,
        }


class FeeStructureCreateUpdateSerializer(serializers.ModelSerializer):
    structure_items = FeeStructureItemWriteSerializer(many=True, required=False)
    available_optional_items = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=FeeItem.objects.all(),
        required=False,
    )
    class Meta:
        model = FeeStructure
        fields = [
            "id",
            "name",
            "description",
            "grade_level",
            "academic_year",
            "billing_period_type",
            "period_name",
            "is_active",
            "school",
            "structure_items",
            "available_optional_items",
        ]

    def validate_school(self, value):
        if value != _selected_school_for_serializer(self):
            raise serializers.ValidationError("School must match the selected school.")
        return value

    def validate_grade_level(self, value):
        school = _selected_school_for_serializer(self)
        if value.school_id != school.id:
            raise serializers.ValidationError(
                "Selected grade level does not belong to the selected school."
            )
        return value

    def validate_available_optional_items(self, value):
        school = _selected_school_for_serializer(self)
        if any(item.category.school_id != school.id for item in value):
            raise serializers.ValidationError(
                "Optional fee items must belong to the selected school."
            )
        return value

    def validate(self, attrs):
        school = _selected_school_for_serializer(self)
        structure_school = attrs.get("school", getattr(self.instance, "school", school))
        if structure_school is not None and school is not None:
            sid = getattr(structure_school, "id", structure_school)
            if str(sid) != str(getattr(school, "id", school)):
                raise serializers.ValidationError(
                    {"school": "School must match the selected school."}
                )
        items_data = attrs.get("structure_items", [])

        def _pk(value):
            return getattr(value, "pk", value)

        item_ids = [_pk(item_data["item"]) for item_data in items_data]
        if len(item_ids) != len(set(item_ids)):
            raise serializers.ValidationError(
                {"structure_items": "Each fee item may only be added once."}
            )
        if item_ids:
            items_by_id = {
                item.pk: item
                for item in FeeItem.objects.filter(pk__in=item_ids).select_related("category")
            }
            for item_data in items_data:
                item = items_by_id.get(_pk(item_data["item"]))
                if item is None:
                    raise serializers.ValidationError(
                        {"structure_items": "A selected fee item no longer exists."}
                    )
                if item.category.school_id != school.id:
                    raise serializers.ValidationError(
                        {"structure_items": "Fee items must belong to the selected school."}
                    )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        from django.db import IntegrityError

        items_data = validated_data.pop("structure_items", [])
        optional_items = validated_data.pop("available_optional_items", [])

        if not items_data:
            raise serializers.ValidationError(
                {"structure_items": "Add at least one fee line with an amount."}
            )

        try:
            structure = FeeStructure.objects.create(**validated_data)
        except IntegrityError:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "A fee structure already exists for this grade, period, and academic year. "
                        "Change the period name (e.g. Term 2) or edit the existing structure."
                    )
                }
            )

        self._save_items(structure, items_data)
        optional_ids = self._optional_ids_from_items(items_data, optional_items)
        structure.available_optional_items.set(optional_ids)
        return structure

    @transaction.atomic
    def update(self, instance, validated_data):
        """
        Partial-friendly update:
        - Only fields present in validated_data are written.
        - structure_items: if provided (including []), replace lines; if omitted, keep existing.
        - available_optional_items: same rule.
        """
        from django.db import IntegrityError

        items_data = validated_data.pop("structure_items", None)
        optional_items = validated_data.pop("available_optional_items", None)

        try:
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
        except IntegrityError:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "A fee structure already exists for this grade, period, and academic year. "
                        "Change the period name or edit that existing structure."
                    )
                }
            )

        if items_data is not None:
            instance.structure_items.all().delete()
            if items_data:
                self._save_items(instance, items_data)
            if hasattr(instance, "_prefetched_objects_cache"):
                instance._prefetched_objects_cache.pop("structure_items", None)
            # Optional flags ride on structure_items[].is_optional
            optional_ids = self._optional_ids_from_items(items_data, optional_items)
            instance.available_optional_items.set(optional_ids)
        elif optional_items is not None:
            instance.available_optional_items.set(optional_items)
        return instance

    def _optional_ids_from_items(self, items_data, optional_items=None):
        """
        Build available_optional_items from structure line flags.
        FeeItem.is_optional remains global; structure M2M is per-structure optional.
        """
        ids = []
        seen = set()
        for row in items_data or []:
            if not row.get("is_optional"):
                continue
            pk = row.get("item")
            pk = getattr(pk, "pk", pk)
            if pk is None or pk in seen:
                continue
            seen.add(pk)
            ids.append(pk)
        if optional_items:
            for item in optional_items:
                pk = getattr(item, "pk", item)
                if pk not in seen:
                    seen.add(pk)
                    ids.append(pk)
        return ids

    def _save_items(self, structure, items_data):
        FeeStructureItem.objects.bulk_create(
            [
                FeeStructureItem(
                    structure=structure,
                    item_id=item_datum["item"],
                    amount=item_datum["amount"],
                    is_optional=bool(item_datum.get("is_optional", False)),
                )
                for item_datum in items_data
            ]
        )

# --- Payment Plan Serializers ---
class PaymentPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentPlan
        fields = [
            'id', 'name', 'plan_type', 'number_of_installments', 
            'days_interval', 'is_active', 'is_recommended',
            'first_installment_percentage', "description"
        ]

    def validate(self, data):
        if data['number_of_installments'] < 1:
            raise serializers.ValidationError("Must have at least 1 installment.")
        return data
class PaymentPlanInstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentPlanInstallment
        fields = ['id', 'name', 'percentage', 'order', 'days_after_start']


class StudentFeeAssignmentSerializer(serializers.ModelSerializer):
    student = StudentSerializer(read_only=True)
    fee_structure = FeeStructureSerializer(read_only=True)
    fee_structure_details = FeeStructureSerializer(source='fee_structure', read_only=True)
    optional_items_details = FeeItemSerializer(source='selected_optional_items', many=True, read_only=True)
    effective_total = serializers.ReadOnlyField()
    remaining_total = serializers.ReadOnlyField()
    item_amounts = serializers.JSONField(read_only=True)
    assignment_items = serializers.SerializerMethodField()

    class Meta:
        model = StudentFeeAssignment
        fields = [
            'id', 'student', 'fee_structure', 'fee_structure_details', 'optional_items_details', 'assignment_items',
            'item_amounts', 'payment_plan', 'waiver_amount', 'waiver_reason',
            'is_waived', 'assigned_at', 'assigned_by', 'custom_due_date', 'effective_total', 'remaining_total'
        ]

    def get_assignment_items(self, obj):
        return [
            {
                'item_id': entry['item_id'],
                'name': entry['description'],
                'category': entry['category'],
                'cost': float(entry['cost']),
                'deposit_allocated': float(entry['deposit_allocated']),
                'remaining_amount': float(entry['remaining_amount']),
                'is_optional': entry['is_optional'],
                'is_admission': entry['is_admission'],
            }
            for entry in obj.get_assignment_items()
        ]


class StudentFeeAssignmentCreateUpdateSerializer(serializers.ModelSerializer):
    item_amounts = serializers.JSONField(required=False)

    class Meta:
        model = StudentFeeAssignment
        fields = [
            'id', 'student', 'fee_structure', 'waiver_amount', 'waiver_reason', 'is_waived', 'payment_plan', 'custom_due_date', 'selected_optional_items', 'item_amounts'
        ]

    def validate_student(self, value):
        school = _selected_school_for_serializer(self)
        if value.school_id != school.id:
            raise serializers.ValidationError(
                "Student must belong to the selected school."
            )
        return value

    def validate_fee_structure(self, value):
        school = _selected_school_for_serializer(self)
        if value and value.school_id != school.id:
            raise serializers.ValidationError(
                "Fee structure must belong to the selected school."
            )
        return value

    def validate_payment_plan(self, value):
        school = _selected_school_for_serializer(self)
        if value and value.school_id != school.id:
            raise serializers.ValidationError(
                "Payment plan must belong to the selected school."
            )
        return value

    def validate_selected_optional_items(self, value):
        school = _selected_school_for_serializer(self)
        if any(item.category.school_id != school.id for item in value):
            raise serializers.ValidationError(
                "Optional fee items must belong to the selected school."
            )
        return value

    def validate(self, attrs):
        structure = attrs.get("fee_structure", getattr(self.instance, "fee_structure", None))
        if structure is None:
            raise serializers.ValidationError(
                {"fee_structure": "A fee structure is required for a fee assignment."}
            )
        if not structure.academic_year or not structure.period_name:
            raise serializers.ValidationError(
                {"fee_structure": "The fee structure must specify an academic year and period."}
            )
        return attrs

    def create(self, validated_data):
        validated_data['assigned_by'] = self.context['request'].user
        validated_data['assigned_at'] = timezone.now().date()
        return super().create(validated_data)

class InvoiceLineSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='item.category.name', read_only=True)

    class Meta:
        model = InvoiceLine
        fields = ['id', 'item', 'description', 'amount', 'category_name']

class InvoicePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            'id', 'amount', 'payment_method', 'reference_number',
            'paid_at', 'paid_by', 'notes'
        ]


class InvoiceLiteSerializer(serializers.ModelSerializer):
    """Fast list for payment forms — no nested payment history / heavy trees."""
    student_name = serializers.SerializerMethodField()
    student_admission = serializers.CharField(source="student.admission_number", read_only=True)
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "student", "student_name", "student_admission",
            "amount_due", "amount_paid", "balance", "is_paid", "due_date",
            "term", "academic_year",
        ]

    def get_student_name(self, obj):
        s = obj.student
        if not s:
            return ""
        return f"{s.first_name} {s.last_name}".strip()

    def get_balance(self, obj):
        try:
            due = float(obj.amount_due or 0) + float(obj.late_fee_applied or 0)
            paid = float(obj.amount_paid or 0)
            return max(0.0, due - paid)
        except Exception:
            return float(getattr(obj, "balance", 0) or 0)



class InvoiceDetailSerializer(serializers.ModelSerializer):
    """Fast invoice detail for view modal — no heavy nested Student/assignment trees."""
    student = serializers.SerializerMethodField()
    student_name = serializers.SerializerMethodField()
    lines = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    unallocated_paid = serializers.SerializerMethodField()
    current_total_due = serializers.ReadOnlyField()
    payment_plan = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id", "student", "student_name", "term", "academic_year",
            "invoice_number", "amount_due", "amount_paid", "balance",
            "due_date", "generated_at", "is_paid", "paid_at",
            "payments", "lines", "unallocated_paid", "current_total_due", "late_fee_applied",
            "installment_number", "payment_plan",
        ]

    def get_student(self, obj):
        s = obj.student
        if not s:
            return None
        return {
            "id": str(s.id),
            "first_name": s.first_name or "",
            "last_name": s.last_name or "",
            "admission_number": getattr(s, "admission_number", "") or "",
        }

    def get_student_name(self, obj):
        s = obj.student
        if not s:
            return ""
        return f"{s.first_name or ''} {s.last_name or ''}".strip()

    def get_balance(self, obj):
        try:
            due = Decimal(str(obj.amount_due or 0)) + Decimal(str(obj.late_fee_applied or 0))
            paid = Decimal(str(obj.amount_paid or 0))
            return float(max(Decimal("0"), due - paid))
        except Exception:
            return float(getattr(obj, "balance", 0) or 0)

    def _line_allocation_totals(self, obj):
        lines = list(obj.lines.all())
        allocated_by_line = {str(line.id): Decimal("0") for line in lines}
        for payment in obj.payments.all():
            allocations = payment.line_allocations
            if not isinstance(allocations, list):
                continue
            for allocation in allocations:
                if not isinstance(allocation, dict):
                    continue
                line_id = str(allocation.get("line_id") or allocation.get("id") or "")
                if line_id not in allocated_by_line:
                    continue
                allocated_by_line[line_id] += Decimal(str(allocation.get("amount") or 0))
        return lines, allocated_by_line

    def get_lines(self, obj):
        lines, allocated_by_line = self._line_allocation_totals(obj)
        out = []
        for ln in lines:
            amount = Decimal(str(ln.amount or 0))
            paid_amount = allocated_by_line[str(ln.id)]
            out.append({
                "id": str(ln.id),
                "description": ln.description or (
                    getattr(getattr(ln, "item", None), "name", None) or "Fee item"
                ),
                "amount": float(amount),
                "original_amount": float(getattr(ln, "original_amount", None) or ln.amount or 0),
                "is_waived": bool(getattr(ln, "is_waived", False)),
                "discount_amount": float(getattr(ln, "discount_amount", None) or 0),
                "paid_amount": float(paid_amount),
                "remaining_balance": float(max(Decimal("0"), amount - paid_amount)),
            })
        return out

    def get_payments(self, obj):
        out = []
        for p in obj.payments.all():
            out.append({
                "id": str(p.id),
                "amount": float(p.amount or 0),
                "payment_method": p.payment_method or "",
                "reference_number": p.reference_number or getattr(p, "receipt_number", "") or "",
                "paid_at": (p.paid_at.isoformat() if p.paid_at else None),
                "payment_date": str(p.payment_date) if getattr(p, "payment_date", None) else None,
                "line_allocations": p.line_allocations if isinstance(p.line_allocations, list) else [],
                "paid_by": None,
            })
        return out

    def get_unallocated_paid(self, obj):
        _, allocated_by_line = self._line_allocation_totals(obj)
        allocated_total = sum(allocated_by_line.values(), Decimal("0"))
        return float(max(Decimal("0"), Decimal(str(obj.amount_paid or 0)) - allocated_total))

    def get_payment_plan(self, obj):
        plan = getattr(obj, "payment_plan", None)
        if not plan:
            return None
        return {"id": str(plan.id), "name": getattr(plan, "name", "") or ""}


class InvoiceSerializer(serializers.ModelSerializer):
    student = StudentSerializer(read_only=True)
    fee_assignment = StudentFeeAssignmentSerializer(read_only=True)
    payments = serializers.SerializerMethodField()
    lines = InvoiceLineSerializer(many=True, read_only=True)
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    current_total_due = serializers.ReadOnlyField()
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            'id', 'student', 'student_name', 'fee_assignment', 'term', 'academic_year',
            'invoice_number', 'amount_due', 'amount_paid', 'balance',
            'due_date', 'generated_at', 'generated_by', 'is_paid', 'paid_at', 'payments', 'lines', 'current_total_due', 'late_fee_applied'
        ]

    def get_balance(self, obj):
        balance = obj.current_total_due - obj.amount_paid
        return float(max(Decimal('0'), balance))

    def get_payments(self, obj):
        return InvoicePaymentSerializer(obj.payments.all(), many=True).data


class InvoiceCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = [
            'id', 'student', 'fee_assignment', 'term', 'academic_year',
            'amount_due', 'due_date', 'generated_by'
        ]

    def validate_student(self, value):
        school = _selected_school_for_serializer(self)
        if value.school_id != school.id:
            raise serializers.ValidationError(
                "Student must belong to the selected school."
            )
        return value

    def validate_fee_assignment(self, value):
        school = _selected_school_for_serializer(self)
        if value.student.school_id != school.id:
            raise serializers.ValidationError(
                "Fee assignment must belong to the selected school."
            )
        student_id = self.initial_data.get(
            "student",
            str(self.instance.student_id) if self.instance else None,
        )
        if student_id and str(value.student_id) != str(student_id):
            raise serializers.ValidationError(
                "Fee assignment must belong to the selected student."
            )
        return value

    def validate(self, attrs):
        school = _selected_school_for_serializer(self)
        student = attrs.get("student", getattr(self.instance, "student", None))
        fee_assignment = attrs.get(
            "fee_assignment", getattr(self.instance, "fee_assignment", None)
        )
        if student and student.school_id != school.id:
            raise serializers.ValidationError(
                {"student": "Student must belong to the selected school."}
            )
        if fee_assignment:
            if fee_assignment.student.school_id != school.id:
                raise serializers.ValidationError(
                    {"fee_assignment": "Fee assignment must belong to the selected school."}
                )
            if student and fee_assignment.student_id != student.id:
                raise serializers.ValidationError(
                    {"fee_assignment": "Fee assignment must belong to the selected student."}
                )
            if (
                fee_assignment.fee_structure
                and fee_assignment.fee_structure.school_id != school.id
            ):
                raise serializers.ValidationError(
                    {"fee_assignment": "Fee structure must belong to the selected school."}
                )
            if (
                fee_assignment.payment_plan
                and fee_assignment.payment_plan.school_id != school.id
            ):
                raise serializers.ValidationError(
                    {"fee_assignment": "Payment plan must belong to the selected school."}
                )
        return attrs


    def create(self, validated_data):
        validated_data["school"] = _selected_school_for_serializer(self)
        validated_data['generated_by'] = self.context['request'].user
        return super().create(validated_data)


class PaymentListSerializer(serializers.ModelSerializer):
    """Lightweight list for recent payments (avoid nested full Invoice)."""
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    student_name = serializers.SerializerMethodField()
    admission_number = serializers.CharField(source="invoice.student.admission_number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_number", "student_name", "admission_number",
            "amount", "payment_method", "reference_number", "payment_date",
            "receipt_number", "paid_at", "notes",
        ]

    def get_student_name(self, obj):
        try:
            s = obj.invoice.student
            return getattr(s, "full_name", None) or f"{s.first_name} {s.last_name}".strip()
        except Exception:
            return ""


class PaymentSerializer(serializers.ModelSerializer):

    invoice = InvoiceSerializer(read_only=True)
    paid_by = StudentGuardianSerializer(read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'invoice', 'amount', 'payment_method', 'reference_number',
            'payment_date', 'academic_year', 'term', 'receipt_number',
            'paid_at', 'paid_by', 'notes', 'line_allocations'
        ]
    
class PaymentCreateUpdateSerializer(serializers.ModelSerializer):
    line_allocations = serializers.JSONField(required=False)

    class Meta:
        model = Payment
        fields = [
            'id', 'school', 'invoice', 'amount', 'payment_method', 'reference_number',
            'payment_date', 'academic_year', 'term', 'receipt_number',
            'paid_by', 'notes', 'line_allocations'
        ]
    def validate(self, data):
        school = _selected_school_for_serializer(self)
        amount = data.get("amount", self.instance.amount if self.instance else None)
        if amount is None or amount <= 0:
            raise serializers.ValidationError("Payment amount must be greater than zero.")
        payment_date = data.get("payment_date", getattr(self.instance, "payment_date", None))
        if not payment_date:
            from django.utils import timezone as dj_tz
            data["payment_date"] = dj_tz.now().date()

        invoice = data.get(
            "invoice", self.instance.invoice if self.instance else None
        )
        paid_by = data.get(
            "paid_by", self.instance.paid_by if self.instance else None
        )
        if invoice and (
            invoice.school_id != school.id
            or invoice.student.school_id != school.id
        ):
            raise serializers.ValidationError(
                {"invoice": "Invoice must belong to the selected school."}
            )
        if paid_by and paid_by.student.school_id != school.id:
            raise serializers.ValidationError(
                {"paid_by": "Payer must belong to the selected school."}
            )
        if invoice and paid_by and paid_by.student_id != invoice.student_id:
            raise serializers.ValidationError(
                {"paid_by": "Payer must be linked to the invoice's student."}
            )
        data["school"] = school
        if invoice:
            try:
                due = Decimal(str(getattr(invoice, "current_total_due", None) or invoice.amount_due or 0))
                paid = Decimal(str(invoice.amount_paid or 0))
                outstanding = due - paid
            except Exception:
                outstanding = Decimal(str(getattr(invoice, "balance", 0) or 0))
            # Allow full balance settlement with minor float/decimal noise
            if Decimal(str(amount)) > outstanding + Decimal("0.05"):
                raise serializers.ValidationError(
                    {
                        "amount": (
                            f"Amount exceeds outstanding balance "
                            f"({outstanding}). Reduce the amount or refresh the invoice."
                        )
                    }
                )


        # Optional per-line allocation (must sum to payment amount)
        allocs = data.get("line_allocations")
        if allocs is None and self.initial_data.get("line_allocations") is not None:
            allocs = self.initial_data.get("line_allocations")
        if allocs:
            if not isinstance(allocs, list):
                raise serializers.ValidationError({"line_allocations": "Must be a list of line allocations."})
            total_alloc = Decimal("0")
            cleaned = []
            invoice_lines = {
                str(line.id): line
                for line in (invoice.lines.all() if invoice else [])
            }
            allocated_by_line = {}
            for row in allocs:
                if not isinstance(row, dict):
                    continue
                line_id = str(row.get("line_id") or row.get("id") or "")
                if line_id not in invoice_lines:
                    raise serializers.ValidationError(
                        {"line_allocations": "Each allocation must reference a fee item on this invoice."}
                    )
                try:
                    a = Decimal(str(row.get("amount") or 0))
                except Exception:
                    a = Decimal("0")
                if a < 0:
                    raise serializers.ValidationError({"line_allocations": "Amounts cannot be negative."})
                if a == 0:
                    continue
                allocated_by_line[line_id] = allocated_by_line.get(line_id, Decimal("0")) + a
                cleaned.append({
                    "line_id": line_id,
                    "description": str(row.get("description") or "Fee item")[:200],
                    "category": str(row.get("category") or "")[:100],
                    "amount": float(a),
                })
                total_alloc += a
            previously_allocated = {}
            for payment in invoice.payments.all():
                if self.instance and payment.pk == self.instance.pk:
                    continue
                for row in (payment.line_allocations or []):
                    if isinstance(row, dict):
                        line_id = str(row.get("line_id") or row.get("id") or "")
                        try:
                            previous_amount = Decimal(str(row.get("amount") or 0))
                        except Exception:
                            previous_amount = Decimal("0")
                        previously_allocated[line_id] = (
                            previously_allocated.get(line_id, Decimal("0")) + previous_amount
                        )
            for line_id, line_amount in allocated_by_line.items():
                remaining = max(
                    Decimal("0"),
                    Decimal(str(invoice_lines[line_id].amount or 0))
                    - previously_allocated.get(line_id, Decimal("0")),
                )
                if line_amount > remaining:
                    raise serializers.ValidationError(
                        {"line_allocations": f"Allocation exceeds the remaining balance for {invoice_lines[line_id].description} ({remaining})."}
                    )
            pay_amt = Decimal(str(amount))
            if abs(total_alloc - pay_amt) > Decimal("0.05"):
                raise serializers.ValidationError(
                    {
                        "line_allocations": (
                            f"Allocation total ({total_alloc}) must equal payment amount ({pay_amt})."
                        )
                    }
                )
            data["line_allocations"] = cleaned

        return data
    
    def create(self, validated_data):
        invoice = validated_data.get("invoice")
        if invoice and not validated_data.get("academic_year"):
            validated_data["academic_year"] = getattr(invoice, "academic_year", "") or ""
        if invoice and not validated_data.get("term"):
            validated_data["term"] = getattr(invoice, "term", "") or ""
        return Payment.objects.create(**validated_data)
