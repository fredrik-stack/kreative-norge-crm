"""ADR-005/010 comparison only: no identity merge or publication side effect."""
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from crm.services.phone_writes import prepare_phone_write


def contact_identity(contact_type, value, *, region=None):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 255:
        raise ValidationError("INVALID_CONTACT_VALUE")
    value = value.strip()
    if contact_type == "EMAIL":
        validate_email(value)
        return {"value": value, "comparison_key": value.casefold(),
                "normalized_value": None, "normalization_region": None}
    if contact_type == "PHONE":
        identity = prepare_phone_write(value, region=region)
        return {"value": identity.raw_value, "comparison_key": identity.normalized_value,
                "normalized_value": identity.normalized_value,
                "normalization_region": identity.normalization_region}
    raise ValidationError("INVALID_CONTACT_TYPE")
