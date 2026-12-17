"""Optional bridge records; sibling modules remain independent."""

from dataclasses import dataclass

from ahatadb.model.core import TableSpec


@dataclass(frozen=True, slots=True)
class ProductAsset:
    product_id: int
    asset_id: int
    link_role: str
    is_primary: int
    caption_text: str
    linked_on: str


@dataclass(frozen=True, slots=True)
class PatientAsset:
    patient_id: int
    asset_id: int
    link_role: str
    is_primary: int
    caption_text: str
    linked_on: str


@dataclass(frozen=True, slots=True)
class ReportAsset:
    report_id: int
    asset_id: int
    link_role: str
    caption_text: str
    linked_on: str


RETAIL_TABLES = (TableSpec("integration_product_asset", ProductAsset, ("product_id", "asset_id")),)
HEALTH_TABLES = (
    TableSpec("integration_patient_asset", PatientAsset, ("patient_id", "asset_id")),
    TableSpec("integration_report_asset", ReportAsset, ("report_id", "asset_id")),
)
TABLES = RETAIL_TABLES + HEALTH_TABLES
POLICIES = {
    "integration_product_asset": (
        "retail_product",
        "product_id",
        "illustration",
        "catalogue_illustration",
        "Original synthetic catalogue illustration.",
    ),
    "integration_patient_asset": (
        "health_patient",
        "patient_id",
        "illustration",
        "non_identifying_placeholder",
        "Non-identifying synthetic placeholder.",
    ),
    "integration_report_asset": (
        "health_report",
        "report_id",
        "document",
        "educational_attachment",
        "General synthetic educational document.",
    ),
}
MODULE_TABLES = {
    "integration_retail_media": RETAIL_TABLES,
    "integration_health_media": HEALTH_TABLES,
}
