from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from .models import MonitoredPath, BaselineFile, FileEvent, Alert

class MonitoredPathSerializer(serializers.ModelSerializer):
    baseline_count = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.username", read_only=True, default=None)
    class Meta:
        model = MonitoredPath
        fields = ["id", "path", "recursive", "active", "baseline_requested", "baseline_count", "created_by_name", "created_at"]
        read_only_fields = ["baseline_requested", "created_at"]
    def get_baseline_count(self, obj): return obj.baseline_files.count()

class BaselineFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = BaselineFile
        fields = ["id", "monitored_path", "file_path", "name", "size", "sha256", "file_modified_at", "created_at"]

class AlertMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Alert
        fields = ["id", "severity", "message", "acknowledged"]

class FileEventSerializer(serializers.ModelSerializer):
    alert = AlertMiniSerializer(read_only=True)
    class Meta:
        model = FileEvent
        fields = ["id", "event_type", "file_path", "old_path", "baseline_hash", "new_hash", "size",
                  "hash_changed", "is_violation", "occurred_at", "monitored_path", "alert"]

class AlertSerializer(serializers.ModelSerializer):
    event = FileEventSerializer(read_only=True)
    class Meta:
        model = Alert
        fields = ["id", "severity", "message", "acknowledged", "created_at", "event"]

class IngestSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(choices=[c[0] for c in FileEvent.TYPES])
    file_path = serializers.CharField(max_length=2048)
    old_path = serializers.CharField(max_length=2048, required=False, allow_blank=True)
    sha256 = serializers.CharField(max_length=64, required=False, allow_blank=True)
    size = serializers.IntegerField(required=False, allow_null=True)
    occurred_at = serializers.DateTimeField(required=False)

class BaselineEntrySerializer(serializers.Serializer):
    file_path = serializers.CharField(max_length=2048)
    name = serializers.CharField(max_length=512)
    size = serializers.IntegerField()
    sha256 = serializers.CharField(min_length=64, max_length=64)
    file_modified_at = serializers.DateTimeField(required=False, allow_null=True)

class BaselineUploadSerializer(serializers.Serializer):
    path_id = serializers.IntegerField()
    files = BaselineEntrySerializer(many=True)


class RegisterSerializer(serializers.Serializer):
    """Self-service sign-up. Always creates a basic (Monitoring User) account, never an administrator."""
    username = serializers.RegexField(r"^[\w.@+-]+$", min_length=3, max_length=150,
                                      error_messages={"invalid": "Use letters, numbers and . @ + - _ only."})
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate_username(self, v):
        if User.objects.filter(username__iexact=v).exists(): raise serializers.ValidationError("This username is already taken.")
        return v
    def validate_email(self, v):
        if User.objects.filter(email__iexact=v).exists(): raise serializers.ValidationError("An account with this e-mail already exists.")
        return v
    def validate(self, a):
        if a["password"] != a["password_confirm"]: raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        try: validate_password(a["password"], User(username=a["username"], email=a["email"]))
        except DjangoValidationError as e: raise serializers.ValidationError({"password": list(e.messages)})
        return a

class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    def validate(self, a):
        if a["password"] != a["password_confirm"]: raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        return a
