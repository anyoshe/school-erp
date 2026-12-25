# students/serializers.py
from rest_framework import serializers
from django.db import IntegrityError
from django.db import transaction
from .models import Student, Guardian, StudentGuardian, MedicalRecord, MedicalDocument
from apps.academics.serializers import GradeLevelSerializer
from apps.school.serializers import SchoolSerializer
from apps.school.support import selected_school


# ── BASE SERIALIZERS FIRST ──────────────────────────────────────────────────

class GuardianSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Guardian
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']
        extra_kwargs = {
            'school': {'required': False},
        }


class StudentListSerializer(serializers.ModelSerializer):
    """Lightweight payload for students table — avoids nested school/grade trees."""
    full_name = serializers.ReadOnlyField()
    current_class = serializers.SerializerMethodField()
    section = serializers.SerializerMethodField()
    pathway = serializers.SerializerMethodField()
    track = serializers.SerializerMethodField()
    stream = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            "id",
            "school_id",
            "admission_number",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "preferred_name",
            "gender",
            "date_of_birth",
            "status",
            "boarding_status",
            "current_class",
            "section",
            "pathway",
            "track",
            "stream",
            "learner_id",
            "nationality",
            "admission_date",
            "created_at",
            "updated_at",
        ]

    def get_current_class(self, obj):
        gl = obj.current_class
        if not gl:
            return None
        return {
            "id": str(gl.id),
            "name": gl.name,
            "short_name": getattr(gl, "short_name", "") or "",
            "order": getattr(gl, "order", 0),
        }

    def _name(self, obj, attr):
        rel = getattr(obj, attr, None)
        if not rel:
            return None
        return getattr(rel, "name", None) or str(rel)

    def get_section(self, obj):
        return self._name(obj, "section")

    def get_pathway(self, obj):
        return self._name(obj, "pathway")

    def get_track(self, obj):
        return self._name(obj, "track")

    def get_stream(self, obj):
        return self._name(obj, "stream")


class StudentEditSerializer(serializers.ModelSerializer):
    """Medium payload for edit dialog — full student fields, no nested school tree."""
    full_name = serializers.ReadOnlyField()
    current_class = serializers.SerializerMethodField()
    guardians = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            "id",
            "school_id",
            "admission_number",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "preferred_name",
            "gender",
            "date_of_birth",
            "nationality",
            "religion",
            "address",
            "region",
            "district",
            "learner_id",
            "birth_certificate_number",
            "passport_number",
            "status",
            "boarding_status",
            "house",
            "dorm_room",
            "current_class",
            "section",
            "stream",
            "blood_group",
            "allergies",
            "chronic_conditions",
            "disability",
            "special_needs",
            "emergency_name",
            "emergency_phone",
            "emergency_relation",
            "notes",
            "guardians",
            "photo_url",
            "admission_date",
            "created_at",
            "updated_at",
        ]

    def get_current_class(self, obj):
        gl = obj.current_class
        if not gl:
            return None
        return {
            "id": str(gl.id),
            "name": gl.name,
            "short_name": getattr(gl, "short_name", "") or "",
        }

    def get_guardians(self, obj):
        links = obj.guardians.select_related("guardian").all()[:8]
        out = []
        for link in links:
            g = link.guardian
            out.append({
                "id": str(link.id),
                "is_primary": link.is_primary,
                "guardian_id": str(g.id) if g else None,
                "full_name": getattr(g, "full_name", "") or "",
                "phone": getattr(g, "phone", "") or "",
                "email": getattr(g, "email", "") or "",
                "relationship": getattr(g, "relationship", "") or "",
                "id_number": getattr(g, "id_number", "") or "",
            })
        return out

    def get_photo_url(self, obj):
        if not obj.photo:
            return None
        try:
            url = obj.photo.url
        except Exception:
            return None
        request = self.context.get("request")
        if request and url and not str(url).startswith("http"):
            return request.build_absolute_uri(url)
        return url


class StudentSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    school = SchoolSerializer(read_only=True)
    current_class = GradeLevelSerializer(read_only=True)
    medical_record = serializers.PrimaryKeyRelatedField(source='student_medical_record', read_only=True)
    guardians = serializers.SerializerMethodField()
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = '__all__'
        read_only_fields = [
            'id', 'created_at', 'updated_at', 'created_by',
            'admission_number'
        ]

    def get_guardians(self, obj):
        links = obj.guardians.select_related("guardian").all()
        out = []
        for link in links:
            g = link.guardian
            out.append({
                "id": str(link.id),
                "is_primary": link.is_primary,
                "guardian_id": str(g.id) if g else None,
                "full_name": getattr(g, "full_name", "") or "",
                "phone": getattr(g, "phone", "") or "",
                "email": getattr(g, "email", "") or "",
                "relationship": getattr(g, "relationship", "") or "",
                "id_number": getattr(g, "id_number", "") or "",
            })
        return out

    def get_photo_url(self, obj):
        if not obj.photo:
            return None
        try:
            url = obj.photo.url
        except Exception:
            return None
        request = self.context.get("request")
        if request and url and not str(url).startswith("http"):
            return request.build_absolute_uri(url)
        return url


# ── NESTED SERIALIZERS (AFTER BASE) ─────────────────────────────────────────

class StudentGuardianSerializer(serializers.ModelSerializer):
    guardian = GuardianSerializer(read_only=True)

    class Meta:
        model = StudentGuardian
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']


class LinkExistingGuardianSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentGuardian
        fields = [
            'student', 'guardian', 'is_primary', 'is_emergency_contact',
            'has_pickup_permission', 'has_legal_custody', 'preferred_contact_method'
        ]

    def validate(self, attrs):
        school = selected_school(self.context["request"])
        student = attrs.get("student", self.instance.student if self.instance else None)
        guardian = attrs.get("guardian", self.instance.guardian if self.instance else None)
        if student and student.school_id != school.id:
            raise serializers.ValidationError(
                {"student": "Student must belong to the selected school."}
            )
        if guardian and guardian.school_id != school.id:
            raise serializers.ValidationError(
                {"guardian": "Guardian must belong to the selected school."}
            )
        return attrs


class MedicalDocumentSerializer(serializers.ModelSerializer):
    file = serializers.SerializerMethodField()

    class Meta:
        model = MedicalDocument
        fields = '__all__'
        read_only_fields = ['id', 'uploaded_at', 'uploaded_by']

    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        return super().create(validated_data)

    def get_file(self, obj):
        request = self.context.get("request")
        if request:
            from django.urls import reverse
            return request.build_absolute_uri(reverse("medical-document-download", kwargs={"document_id": obj.pk}))
        return None


class MedicalRecordSerializer(serializers.ModelSerializer):
    documents = MedicalDocumentSerializer(many=True, read_only=True)
    consent_by = GuardianSerializer(read_only=True)
    recorded_by = serializers.StringRelatedField(read_only=True)
    reviewed_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = MedicalRecord
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']


class MedicalRecordCreateUpdateSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(read_only=True)
    documents = serializers.ListField(
        child=serializers.FileField(), required=False, write_only=True
    )
    consent_by = serializers.PrimaryKeyRelatedField(
        queryset=Guardian.objects.all(),
        allow_null=True
    )

    class Meta:
        model = MedicalRecord
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at', 'recorded_by', 'reviewed_by']

    def validate_consent_by(self, value):
        school = selected_school(self.context["request"])
        if value and value.school_id != school.id:
            raise serializers.ValidationError(
                "Consent guardian must belong to the selected school."
            )
        return value

    def validate_documents(self, files):
        from apps.core.file_validation import validate_upload
        for upload in files:
            validate_upload(upload)
        return files

    @transaction.atomic
    def create(self, validated_data):
        documents = validated_data.pop('documents', [])
        instance = super().create(validated_data)
        for upload in documents:
            from apps.core.upload_context import upload_owner
            with upload_owner(instance):
                MedicalDocument.objects.create(
                    medical_record=instance, file=upload,
                    uploaded_by=self.context['request'].user,
                )
        return instance

    @transaction.atomic
    def update(self, instance, validated_data):
        documents = validated_data.pop('documents', [])
        instance = super().update(instance, validated_data)
        for upload in documents:
            from apps.core.upload_context import upload_owner
            with upload_owner(instance):
                MedicalDocument.objects.create(
                    medical_record=instance, file=upload,
                    uploaded_by=self.context['request'].user,
                )
        return instance


# ── STUDENT CREATE/UPDATE (LAST, can reference others) ──────────────────────

class StudentCreateUpdateSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(read_only=True)
    full_name = serializers.ReadOnlyField()
    guardians = StudentGuardianSerializer(many=True, required=False)
    medical_record = MedicalRecordSerializer(source='student_medical_record', required=False)
    # Prevent clash: model.academic_year is FK; intake sends structure year as string
    academic_year = serializers.CharField(required=False, allow_blank=True, write_only=True)
    term = serializers.CharField(required=False, allow_blank=True, write_only=True)
    # FeeStructure uses integer PK (not UUID)
    fee_structure_id = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    amount_paid = serializers.CharField(required=False, allow_blank=True, write_only=True)
    primary_guardian_name = serializers.CharField(required=False, allow_blank=True, write_only=True)
    primary_guardian_phone = serializers.CharField(required=False, allow_blank=True, write_only=True)
    primary_guardian_email = serializers.EmailField(required=False, allow_blank=True, write_only=True)
    primary_guardian_relationship = serializers.CharField(required=False, allow_blank=True, write_only=True)
    primary_guardian_id_number = serializers.CharField(required=False, allow_blank=True, write_only=True)

    def validate_photo(self, image):
        if image:
            from apps.core.file_validation import validate_image
            validate_image(image)
        return image

    class Meta:
        model = Student
        fields = '__all__'
        read_only_fields = [
            'id', 'admission_date', 'created_at', 'updated_at',
            'created_by', 'admission_number'
        ]
        extra_kwargs = {
            'photo': {'required': False},
            'alumni': {'read_only': True},
            'first_name': {'required': True},
            'last_name': {'required': True},
            'gender': {'required': True},
            'date_of_birth': {'required': True},
            'boarding_status': {'required': True},
            'current_class': {'required': True},
        }

    FK_NULLABLE = (
        "current_class", "section", "pathway", "track", "stream",
        "academic_year", "fee_structure",
    )

    def to_internal_value(self, data):
        # Ensure guardian keys survive even if not in model __all__ edge cases
        ret = super().to_internal_value(data)
        if hasattr(data, "keys"):
            for key in (
                "primary_guardian_name",
                "primary_guardian_phone",
                "primary_guardian_email",
                "primary_guardian_relationship",
                "primary_guardian_id_number",
            ):
                if key in data and key not in ret:
                    ret[key] = data.get(key)
        return ret

    def _clean_fk_blanks(self, validated_data):
        for field in self.FK_NULLABLE:
            if field in validated_data and validated_data[field] in ("", None):
                validated_data[field] = None
        # Profile edits must not wipe guardians / medical via nested empty writes
        validated_data.pop("guardians", None)
        validated_data.pop("student_medical_record", None)
        return validated_data

    def _raw_intake_data(self):
        raw = self.initial_data or {}
        if hasattr(raw, "lists"):
            return {
                key: values[-1]
                for key, values in raw.lists()
                if values
            }
        return dict(raw)

    def _opening_amount(self, raw):
        from decimal import Decimal, InvalidOperation

        value = raw.get("amount_paid") or raw.get("opening_amount_paid") or "0"
        try:
            amount = Decimal(str(value).replace(",", "").strip() or "0")
        except (InvalidOperation, TypeError, ValueError):
            raise serializers.ValidationError(
                {"amount_paid": "Enter a valid payment amount."}
            )
        if not amount.is_finite() or amount < 0 or amount > Decimal("9999999999.99"):
            raise serializers.ValidationError(
                {"amount_paid": "Enter a non-negative amount within the supported limit."}
            )
        if amount.as_tuple().exponent < -2:
            raise serializers.ValidationError(
                {"amount_paid": "Enter no more than two decimal places."}
            )
        return amount

    def validate(self, attrs):
        """Continuing intake must capture the same essentials as enrollment."""
        request = self.context.get("request")
        is_create = self.instance is None

        school = attrs.get("school")
        if school is None and request is not None:
            try:
                school = selected_school(request)
            except Exception:
                school = None
        if is_create and school is None:
            raise serializers.ValidationError(
                {
                    "school": (
                        "No school selected. Choose the school in the switcher "
                        "and try again."
                    )
                }
            )

        if is_create:
            missing = {}
            if not attrs.get("first_name"):
                missing["first_name"] = "First name is required."
            if not attrs.get("last_name"):
                missing["last_name"] = "Last name is required."
            if not attrs.get("gender"):
                missing["gender"] = "Gender is required."
            if not attrs.get("date_of_birth"):
                missing["date_of_birth"] = "Date of birth is required."
            if not str(attrs.get("nationality") or "").strip():
                missing["nationality"] = "Nationality is required."
            if not attrs.get("boarding_status"):
                missing["boarding_status"] = "Boarding status is required."
            if not attrs.get("current_class"):
                missing["current_class"] = "Class / grade is required."
            if not attrs.get("section"):
                missing["section"] = "Section is required."
            if not str(attrs.get("vaccination_status") or "").strip():
                missing["vaccination_status"] = "Vaccination status is required."
            if attrs.get("boarding_status") == "BOARDING":
                if not str(attrs.get("house") or "").strip():
                    missing["house"] = "House is required for boarding students."
                if not str(attrs.get("dorm_room") or "").strip():
                    missing["dorm_room"] = "Dorm room is required for boarding students."

            raw = self._raw_intake_data()
            g_name = str(raw.get("primary_guardian_name") or attrs.get("primary_guardian_name") or "").strip()
            g_phone = str(raw.get("primary_guardian_phone") or attrs.get("primary_guardian_phone") or "").strip()
            g_id = str(raw.get("primary_guardian_id_number") or attrs.get("primary_guardian_id_number") or "").strip()
            if not g_name:
                missing["primary_guardian_name"] = "Primary guardian name is required."
            if not g_phone:
                missing["primary_guardian_phone"] = "Primary guardian phone is required."
            if not g_id:
                missing["primary_guardian_id_number"] = "Primary guardian ID / passport is required."

            fee_structure = attrs.get("fee_structure")
            fee_structure_id = (
                attrs.get("fee_structure_id")
                or raw.get("fee_structure_id")
                or raw.get("fee_structure")
                or getattr(fee_structure, "pk", None)
            )
            if fee_structure_id:
                from apps.finance.models import FeeStructure

                fee_structure = FeeStructure.objects.filter(
                    pk=fee_structure_id,
                    school=school,
                    is_active=True,
                ).first()
                if (
                    fee_structure is None
                    or not attrs.get("current_class")
                    or fee_structure.grade_level_id != attrs["current_class"].id
                ):
                    fee_structure = None
            if fee_structure is None:
                missing["fee_structure_id"] = (
                    "Select an active fee structure for this school and class."
                )
            else:
                attrs["fee_structure"] = fee_structure

            self._opening_amount(raw)

            if missing:
                raise serializers.ValidationError(missing)

            # Grade must belong to active school
            grade = attrs.get("current_class")
            if grade is not None and school is not None:
                g_school = getattr(grade, "school_id", None)
                if g_school and g_school != school.id:
                    raise serializers.ValidationError(
                        {"current_class": "Selected grade does not belong to this school."}
                    )
            section = attrs.get("section")
            if section is not None and grade is not None and (
                section.grade_level_id != grade.id
                or section.grade_level.school_id != school.id
                or not section.is_active
            ):
                raise serializers.ValidationError(
                    {"section": "Select an active section for the selected class and school."}
                )
            stream = attrs.get("stream")
            if stream is not None and grade is not None and (
                stream.grade_level_id != grade.id
                or stream.grade_level.school_id != school.id
                or not stream.is_active
            ):
                raise serializers.ValidationError(
                    {"stream": "Select an active stream for the selected class."}
                )

        return attrs

    def create(self, validated_data):
        from decimal import Decimal
        from django.db import transaction
        from apps.core.upload_context import upload_owner

        validated_data = self._clean_fk_blanks(validated_data)
        request = self.context["request"]
        school = validated_data.get("school") or selected_school(request)
        if school is None:
            raise serializers.ValidationError(
                {"school": "No school selected. Use the school switcher and retry."}
            )
        validated_data["school"] = school
        validated_data["created_by"] = request.user

        raw = self._raw_intake_data()
        amount_paid = self._opening_amount(raw)

        fee_structure = validated_data.get("fee_structure")
        if fee_structure is None:
            raise serializers.ValidationError(
                {"fee_structure_id": "Select a valid fee structure before registering."}
            )
        academic_year = fee_structure.academic_year
        term = fee_structure.period_name

        # Status will be finalized after billing
        if "status" not in validated_data or not validated_data.get("status"):
            validated_data["status"] = "ACTIVE"

        if not validated_data.get("admission_number") and school:
            from apps.school.models import generate_unique_admission_number
            validated_data["admission_number"] = generate_unique_admission_number(school)

        lid = (validated_data.get("learner_id") or raw.get("learner_id") or "").strip()
        if not lid:
            from apps.school.models import generate_unique_learner_id
            year = None
            fs = validated_data.get("fee_structure")
            if fs is not None and getattr(fs, "academic_year", None):
                try:
                    year = int(str(fs.academic_year)[:4])
                except Exception:
                    year = None
            lid = generate_unique_learner_id(school, year=year)
        validated_data["learner_id"] = lid

        # Stream required for marks/timetable — default Main if omitted
        from apps.academics.streams import resolve_stream_for_student
        grade = validated_data.get("current_class")
        if grade is not None:
            validated_data["stream"] = resolve_stream_for_student(
                grade_level=grade,
                stream=validated_data.get("stream"),
            )

        from apps.students.duplicate_guard import assert_no_duplicate_student
        assert_no_duplicate_student(
            school=school,
            learner_id=validated_data.get("learner_id"),
            birth_certificate_number=validated_data.get("birth_certificate_number")
            or raw.get("birth_certificate_number"),
            first_name=validated_data.get("first_name") or raw.get("first_name"),
            last_name=validated_data.get("last_name") or raw.get("last_name"),
            date_of_birth=validated_data.get("date_of_birth") or raw.get("date_of_birth"),
            as_drf=True,
        )

        # Strip non-model extras while retaining the validated fee structure.
        for k in (
            "amount_paid",
            "opening_amount_paid",
            "fee_structure_id",
            "term",
            "enrollment_academic_year",
            "enrollment_term",
            "primary_guardian_name",
            "primary_guardian_phone",
            "primary_guardian_email",
            "primary_guardian_relationship",
            "primary_guardian_id_number",
        ):
            validated_data.pop(k, None)
        # Never assign string year onto AcademicYear FK
        validated_data.pop("academic_year", None)

        validated_data["fee_structure"] = fee_structure

        with transaction.atomic():
            with upload_owner(school):
                student = super().create(validated_data)

            # Primary guardian (required for robust intake)
            self._apply_primary_guardian(student, raw)

            # Optional medical snapshot from flat form fields
            self._apply_medical_snapshot(student, raw)

            # Billing + opening payment for continuing / mid-term intake
            balance = Decimal("0")
            from apps.finance.clearance import ensure_student_billing
            from apps.finance.models import Invoice, Payment

            billing = ensure_student_billing(
                student,
                user=request.user,
                academic_year=academic_year,
                period_name=term,
            )
            inv_ids = [
                row["id"]
                for row in billing.get("invoices") or []
                if isinstance(row, dict) and row.get("id")
            ]
            invoices = list(
                Invoice.objects.filter(
                    id__in=inv_ids,
                    student=student,
                    school=school,
                ).order_by("-generated_at")
            )

            if billing.get("error"):
                raise serializers.ValidationError(
                    {"fee_structure_id": billing["error"]}
                )
            if not invoices:
                raise serializers.ValidationError(
                    {
                        "fee_structure_id": (
                            "Billing did not create an invoice for the selected fee structure. "
                            "No student was saved; please check the fee structure and try again."
                        )
                    }
                )

            outstanding = sum(
                (Decimal(str(getattr(inv, "balance", 0) or 0)) for inv in invoices),
                Decimal("0"),
            )
            if amount_paid > outstanding:
                raise serializers.ValidationError(
                    {"amount_paid": "Amount already paid cannot exceed the fee balance."}
                )

            if invoices and amount_paid > 0:
                inv = invoices[0]
                Payment.objects.create(
                    school=school,
                    invoice=inv,
                    amount=amount_paid,
                    payment_method="CASH",
                    reference_number="OPENING",
                    notes="Opening balance / amount already paid at student registration",
                    academic_year=getattr(inv, "academic_year", "") or (academic_year or ""),
                    term=getattr(inv, "term", "") or (term or ""),
                )
                inv.refresh_from_db()
                inv.save()

            for inv in Invoice.objects.filter(student=student, school=school):
                try:
                    bal = Decimal(str(getattr(inv, "balance", 0) or 0))
                except Exception:
                    bal = Decimal("0")
                balance += bal

            # Status rules (continuing + finance parity with admissions):
            # - outstanding balance OR billing incomplete → PENDING_CLEARANCE (clearance list)
            # - balance fully settled → ACTIVE (active student list)
            if balance > 0 or billing.get("error"):
                student.status = "PENDING_CLEARANCE"
            else:
                student.status = "ACTIVE"
            student.save(update_fields=["status"])

        return student

    def _apply_primary_guardian(self, student, raw):
        g_name = raw.get("primary_guardian_name")
        g_phone = raw.get("primary_guardian_phone")
        g_email = raw.get("primary_guardian_email")
        g_rel = raw.get("primary_guardian_relationship")
        g_id = raw.get("primary_guardian_id_number")
        if not g_name and not g_phone:
            return
        from .models import Guardian, StudentGuardian

        email_val = None
        if g_email and str(g_email).strip():
            email_val = str(g_email).strip()
        rel = self._normalize_relationship(g_rel) or "GUARDIAN"
        g = Guardian.objects.create(
            school=student.school,
            full_name=(str(g_name).strip() if g_name else "") or "Guardian",
            phone=(str(g_phone).strip() if g_phone else "") or "unknown",
            email=email_val,
            relationship=rel,
            id_number=(str(g_id).strip() if g_id else ""),
        )
        StudentGuardian.objects.create(student=student, guardian=g, is_primary=True)

    def _apply_medical_snapshot(self, student, raw):
        keys = ("blood_group", "allergies", "chronic_conditions", "disability", "special_needs")
        if not any(raw.get(k) for k in keys):
            return
        from .models import MedicalRecord

        mr, _ = MedicalRecord.objects.get_or_create(student=student)
        for k in keys:
            if raw.get(k) is not None and str(raw.get(k)).strip():
                if hasattr(mr, k):
                    setattr(mr, k, str(raw.get(k)).strip())
        mr.save()

    def _normalize_relationship(self, value):
        if value is None:
            return None
        raw = str(value).strip()
        if not raw:
            return ""
        key = raw.upper().replace(" ", "_")
        allowed = {"FATHER", "MOTHER", "GUARDIAN", "OTHER"}
        if key in allowed:
            return key
        # free text from admission forms
        low = raw.lower()
        if "father" in low or "dad" in low:
            return "FATHER"
        if "mother" in low or "mum" in low or "mom" in low:
            return "MOTHER"
        if "guardian" in low:
            return "GUARDIAN"
        return "OTHER"

    def update(self, instance, validated_data):
        validated_data = self._clean_fk_blanks(validated_data)

        from apps.students.duplicate_guard import assert_no_duplicate_student
        assert_no_duplicate_student(
            school=validated_data.get("school") or instance.school,
            learner_id=validated_data.get("learner_id", instance.learner_id),
            birth_certificate_number=validated_data.get(
                "birth_certificate_number", instance.birth_certificate_number
            ),
            first_name=validated_data.get("first_name", instance.first_name),
            last_name=validated_data.get("last_name", instance.last_name),
            date_of_birth=validated_data.get("date_of_birth", instance.date_of_birth),
            exclude_student_id=instance.pk,
            as_drf=True,
        )

        # Prefer validated_data; also accept raw request for guardian fields
        # (ensures write_only extras always reach the update path)
        raw = getattr(self, "initial_data", {}) or {}
        if not isinstance(raw, dict):
            try:
                raw = dict(raw)
            except Exception:
                raw = {}

        def pick(key):
            if key in validated_data:
                return validated_data.pop(key)
            if key in raw:
                return raw.get(key)
            return None

        g_name = pick("primary_guardian_name")
        g_phone = pick("primary_guardian_phone")
        g_email = pick("primary_guardian_email")
        g_rel = pick("primary_guardian_relationship")
        g_id = pick("primary_guardian_id_number")

        for k in list(validated_data.keys()):
            if str(k).startswith("primary_guardian_"):
                validated_data.pop(k, None)

        # Empty email must be null for EmailField
        if "email" not in validated_data and False:
            pass

        from apps.core.upload_context import upload_owner
        with upload_owner(instance):
            instance = super().update(instance, validated_data)

        touched = any(v is not None for v in (g_name, g_phone, g_email, g_rel, g_id))
        if touched:
            from .models import Guardian, StudentGuardian

            rel = self._normalize_relationship(g_rel)
            email_val = g_email
            if email_val is not None and str(email_val).strip() == "":
                email_val = None

            link = (
                StudentGuardian.objects.filter(student=instance, is_primary=True)
                .select_related("guardian")
                .first()
            )
            if not link:
                link = (
                    StudentGuardian.objects.filter(student=instance)
                    .select_related("guardian")
                    .first()
                )
                if link:
                    link.is_primary = True
                    link.save(update_fields=["is_primary"])

            if link and link.guardian:
                g = link.guardian
                if g_name is not None:
                    g.full_name = str(g_name).strip() or g.full_name
                if g_phone is not None and str(g_phone).strip():
                    g.phone = str(g_phone).strip()
                if g_email is not None:
                    g.email = email_val
                if rel is not None and rel != "":
                    g.relationship = rel
                if g_id is not None:
                    g.id_number = str(g_id).strip()
                g.save()
            else:
                g = Guardian.objects.create(
                    school=instance.school,
                    full_name=(str(g_name).strip() if g_name else "") or "Guardian",
                    phone=(str(g_phone).strip() if g_phone else "") or "unknown",
                    email=email_val,
                    relationship=rel or "GUARDIAN",
                    id_number=(str(g_id).strip() if g_id else ""),
                )
                StudentGuardian.objects.create(
                    student=instance, guardian=g, is_primary=True
                )
        return instance
