"""Typed Media metadata and content-addressed binary records."""

from dataclasses import dataclass

from ahatadb.model.core import TableSpec


@dataclass(frozen=True, slots=True)
class Asset:
    asset_id: int
    asset_code: str
    title: str
    description_text: str
    asset_kind: str
    owner_organisation_id: int
    created_on: str
    is_synthetic: int
    contains_identifiable_people: int


@dataclass(frozen=True, slots=True)
class Content:
    content_sha256: str
    byte_length: int
    mime_type: str


@dataclass(frozen=True, slots=True)
class Provenance:
    asset_id: int
    source_kind: str
    creator_name: str
    rights_holder: str
    license_id: str
    original_content_sha256: str
    generation_seed: str
    generated_on: str
    recipe_json: str


@dataclass(frozen=True, slots=True)
class Representation:
    representation_id: int
    asset_id: int
    representation_role: str
    parent_representation_id: int | None
    content_sha256: str
    file_extension: str
    width_px: int | None
    height_px: int | None
    duration_ms: int | None
    page_count: int | None
    recipe_json: str


@dataclass(frozen=True, slots=True)
class Blob:
    content_sha256: str
    content: bytes


@dataclass(frozen=True, slots=True)
class Collection:
    collection_id: int
    collection_code: str
    title: str
    description_text: str
    owner_organisation_id: int


@dataclass(frozen=True, slots=True)
class CollectionItem:
    collection_id: int
    asset_id: int
    position_index: int


@dataclass(frozen=True, slots=True)
class Tag:
    tag_id: int
    tag_code: str
    tag_label: str


@dataclass(frozen=True, slots=True)
class AssetTag:
    asset_id: int
    tag_id: int


@dataclass(frozen=True, slots=True)
class PartyAvatar:
    party_id: int
    asset_id: int
    linked_on: str


AVATAR_OPERATIONS = {
    "person": ("person_avatar", "ai_portrait"),
    "organisation": ("organisation_emblem",),
}
DRAWN_AVATAR_OPERATIONS = ("person_avatar", "organisation_emblem")

TABLES = (
    TableSpec("media_asset", Asset, ("asset_id",)),
    TableSpec("media_content", Content, ("content_sha256",)),
    TableSpec("media_provenance", Provenance, ("asset_id",)),
    TableSpec("media_representation", Representation, ("representation_id",)),
    TableSpec("media_blob", Blob, ("content_sha256",)),
    TableSpec("media_collection", Collection, ("collection_id",)),
    TableSpec("media_collection_item", CollectionItem, ("collection_id", "asset_id")),
    TableSpec("media_tag", Tag, ("tag_id",)),
    TableSpec("media_asset_tag", AssetTag, ("asset_id", "tag_id")),
    TableSpec("media_party_avatar", PartyAvatar, ("party_id",)),
)

UNIQUE_KEYS = {
    "media_asset": (("asset_code",),),
    "media_representation": (
        ("asset_id", "representation_role"),
        ("representation_id", "asset_id"),
    ),
    "media_collection": (("collection_code",),),
    "media_collection_item": (("collection_id", "position_index"),),
    "media_tag": (("tag_code",),),
}

FOREIGN_KEYS = (
    ("media_asset", ("owner_organisation_id",), "core_organisation", ("party_id",)),
    ("media_provenance", ("asset_id",), "media_asset", ("asset_id",)),
    ("media_provenance", ("original_content_sha256",), "media_content", ("content_sha256",)),
    ("media_representation", ("asset_id",), "media_asset", ("asset_id",)),
    ("media_representation", ("content_sha256",), "media_content", ("content_sha256",)),
    (
        "media_representation",
        ("parent_representation_id", "asset_id"),
        "media_representation",
        ("representation_id", "asset_id"),
    ),
    ("media_blob", ("content_sha256",), "media_content", ("content_sha256",)),
    ("media_collection", ("owner_organisation_id",), "core_organisation", ("party_id",)),
    ("media_collection_item", ("collection_id",), "media_collection", ("collection_id",)),
    ("media_collection_item", ("asset_id",), "media_asset", ("asset_id",)),
    ("media_asset_tag", ("asset_id",), "media_asset", ("asset_id",)),
    ("media_asset_tag", ("tag_id",), "media_tag", ("tag_id",)),
    ("media_party_avatar", ("party_id",), "core_party", ("party_id",)),
    ("media_party_avatar", ("asset_id",), "media_asset", ("asset_id",)),
)
