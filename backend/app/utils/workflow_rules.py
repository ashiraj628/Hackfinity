from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceConfig:
    label: str
    is_loan: bool
    required_documents: tuple[str, ...]


SERVICE_CONFIGS: dict[str, ServiceConfig] = {
    "savings_account": ServiceConfig(
        label="Personal Savings Account",
        is_loan=False,
        required_documents=("identity_proof", "address_proof"),
    ),
    "checking_account": ServiceConfig(
        label="Everyday Checking Account",
        is_loan=False,
        required_documents=("identity_proof", "address_proof"),
    ),
    "personal_loan": ServiceConfig(
        label="Personal Loan",
        is_loan=True,
        required_documents=("identity_proof", "address_proof", "income_proof"),
    ),
    "home_loan": ServiceConfig(
        label="Home Loan",
        is_loan=True,
        required_documents=("identity_proof", "address_proof", "income_proof"),
    ),
}

DOCUMENT_LABELS: dict[str, str] = {
    "identity_proof": "Government Photo ID (Synthetic Passport / National ID)",
    "address_proof": "Proof of Residential Address (Utility Bill / Bank Statement)",
    "income_proof": "Proof of Income (Pay Stub / Tax Return)",
}

STEP_ORDER: tuple[str, ...] = (
    "service_selection",
    "personal_details",
    "documents",
    "review_submit",
)

PERSONAL_DETAILS_REQUIRED_FIELDS: tuple[str, ...] = (
    "phone",
    "date_of_birth",
    "address_line1",
    "city",
    "postal_code",
    "country",
    "employment_status",
)

FORBIDDEN_SENSITIVE_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "pin",
        "card_pin",
        "atm_pin",
        "otp",
        "banking_password",
        "password",
        "cvv",
    }
)
