"""
FindNest Multimodal AI Matching Engine.

Computes fine-grained similarity across visual features, semantic descriptions,
geospatial proximity, and temporal intervals with configurable weighting.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.core.config import settings


class AIService:
    """Core AI engine computing multimodal similarity and evidence."""

    @staticmethod
    def compute_text_similarity(
        text_a: str,
        text_b: str,
        brand_a: str | None = None,
        brand_b: str | None = None,
        color_a: str | None = None,
        color_b: str | None = None,
    ) -> tuple[float, list[str]]:
        """Calculate semantic and token overlap similarity between two item descriptions."""
        evidence = []
        scores = []

        # 1. Direct Brand Match
        if brand_a and brand_b:
            if brand_a.lower().strip() == brand_b.lower().strip():
                scores.append(1.0)
                evidence.append(f"Matching brand: {brand_a}")
            else:
                scores.append(0.2)
        elif brand_a or brand_b:
            # Check if one brand appears in the other's description
            target_brand = (brand_a or brand_b).lower().strip()
            if target_brand in text_a.lower() or target_brand in text_b.lower():
                scores.append(0.85)
                evidence.append(f"Brand '{target_brand}' referenced in description")

        # 2. Color Match
        if color_a and color_b:
            if color_a.lower().strip() == color_b.lower().strip():
                scores.append(1.0)
                evidence.append(f"Matching color: {color_a}")
            elif any(c in color_b.lower() for c in color_a.lower().split()):
                scores.append(0.7)
                evidence.append(f"Similar color tones: {color_a} and {color_b}")
            else:
                scores.append(0.3)

        # 3. Jaccard & N-gram Token Similarity
        words_a = set(
            w.lower().strip(".,!?:;\"'()[]{}")
            for w in text_a.split()
            if len(w) > 2
        )
        words_b = set(
            w.lower().strip(".,!?:;\"'()[]{}")
            for w in text_b.split()
            if len(w) > 2
        )

        if words_a and words_b:
            intersection = words_a.intersection(words_b)
            union = words_a.union(words_b)
            jaccard = len(intersection) / len(union) if union else 0.0

            if jaccard > 0.4:
                scores.append(min(1.0, jaccard * 1.5))
                evidence.append(f"High keyword overlap ({len(intersection)} shared attributes)")
            elif jaccard > 0.15:
                scores.append(jaccard * 1.3)
                evidence.append(f"Moderate keyword overlap ({len(intersection)} shared terms)")
            else:
                scores.append(max(0.1, jaccard))
        else:
            scores.append(0.3)

        avg_score = sum(scores) / len(scores) if scores else 0.4
        return round(min(1.0, max(0.0, avg_score)), 4), evidence

    @staticmethod
    def compute_location_similarity(
        state_a: str,
        state_b: str,
        dist_a: str,
        dist_b: str,
        lat_a: Decimal | float | None = None,
        lon_a: Decimal | float | None = None,
        lat_b: Decimal | float | None = None,
        lon_b: Decimal | float | None = None,
        landmark_a: str | None = None,
        landmark_b: str | None = None,
    ) -> tuple[float, list[str]]:
        """Calculate geographical proximity score using GPS coordinates or administrative hierarchy."""
        evidence = []

        # If GPS coordinates are available on both reports, use Haversine distance
        if lat_a is not None and lon_a is not None and lat_b is not None and lon_b is not None:
            r = 6371.0  # Earth radius in kilometers
            phi1 = math.radians(float(lat_a))
            phi2 = math.radians(float(lat_b))
            delta_phi = math.radians(float(lat_b) - float(lat_a))
            delta_lambda = math.radians(float(lon_b) - float(lon_a))

            a = (
                math.sin(delta_phi / 2.0) ** 2
                + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
            )
            c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
            distance_km = r * c

            if distance_km < 1.0:
                score = 1.0
                evidence.append(f"Within walking distance ({round(distance_km * 1000)}m apart)")
            elif distance_km < 5.0:
                score = 0.90
                evidence.append(f"Within same neighborhood ({round(distance_km, 1)}km apart)")
            elif distance_km < 25.0:
                score = 0.70
                evidence.append(f"Within same metropolitan area ({round(distance_km, 1)}km apart)")
            elif distance_km < 100.0:
                score = 0.40
                evidence.append(f"Within regional vicinity ({round(distance_km, 1)}km apart)")
            else:
                score = max(0.10, 1.0 - (distance_km / 500.0))
                evidence.append(f"Cross-district ({round(distance_km, 1)}km apart)")
            return round(score, 4), evidence

        # Hierarchical administrative matching (Telangana & Andhra Pradesh)
        if landmark_a and landmark_b and landmark_a.lower().strip() == landmark_b.lower().strip():
            return 0.95, [f"Identical landmark location: {landmark_a}"]

        if dist_a.lower().strip() == dist_b.lower().strip():
            return 0.80, [f"Same district: {dist_a}"]

        if state_a.lower().strip() == state_b.lower().strip():
            return 0.45, [f"Same state: {state_a} (cross-district)"]

        # Neighboring states (TS & AP share extensive border and transit corridors)
        ts_ap = {"telangana", "andhra pradesh"}
        if state_a.lower().strip() in ts_ap and state_b.lower().strip() in ts_ap:
            return 0.25, ["Interstate corridor: Telangana <-> Andhra Pradesh transit"]

        return 0.10, ["Distinct geographic regions"]

    @staticmethod
    def compute_time_similarity(
        date_a: date,
        date_b: date,
    ) -> tuple[float, list[str]]:
        """Calculate temporal similarity using an exponential decay model."""
        delta_days = abs((date_a - date_b).days)
        evidence = []

        if delta_days == 0:
            score = 1.0
            evidence.append("Occurred on the exact same date")
        elif delta_days <= 2:
            score = 0.90
            evidence.append(f"Occurred within {delta_days} day(s)")
        elif delta_days <= 7:
            score = 0.75
            evidence.append(f"Occurred within same week ({delta_days} days difference)")
        elif delta_days <= 21:
            score = 0.50
            evidence.append(f"Occurred within 3 weeks ({delta_days} days difference)")
        elif delta_days <= 60:
            score = 0.30
            evidence.append(f"Occurred within 2 months ({delta_days} days difference)")
        else:
            score = 0.15
            evidence.append(f"Extended time gap ({delta_days} days difference)")

        return round(score, 4), evidence

    @classmethod
    def compute_combined_match(
        cls,
        lost_report: Any,
        found_report: Any,
        image_similarity: float | None = None,
        image_evidence: list[str] | None = None,
    ) -> dict[str, Any]:
        """Compute comprehensive match confidence combining multimodal signals.

        Default formula weights:
        - Image similarity: 45% (if images exist on both reports)
        - Text similarity: 35%
        - Location similarity: 12%
        - Time similarity: 8%
        """
        evidence_records = []

        # 1. Text Similarity
        text_sim, text_evidence = cls.compute_text_similarity(
            text_a=f"{lost_report.item_name} {lost_report.description}",
            text_b=f"{found_report.item_name} {found_report.description}",
            brand_a=lost_report.brand,
            brand_b=found_report.brand,
            color_a=lost_report.color,
            color_b=found_report.color,
        )
        for ev in text_evidence:
            evidence_records.append({
                "type": "text_similarity",
                "score": Decimal(str(text_sim)),
                "description": ev,
            })

        # 2. Location Similarity
        loc_sim, loc_evidence = cls.compute_location_similarity(
            state_a=lost_report.state,
            state_b=found_report.state,
            dist_a=lost_report.district,
            dist_b=found_report.district,
            lat_a=lost_report.latitude,
            lon_a=lost_report.longitude,
            lat_b=found_report.latitude,
            lon_b=found_report.longitude,
            landmark_a=lost_report.landmark,
            landmark_b=found_report.landmark,
        )
        for ev in loc_evidence:
            evidence_records.append({
                "type": "location_similarity",
                "score": Decimal(str(loc_sim)),
                "description": ev,
            })

        # 3. Time Similarity
        time_sim, time_evidence = cls.compute_time_similarity(
            date_a=lost_report.event_date,
            date_b=found_report.event_date,
        )
        for ev in time_evidence:
            evidence_records.append({
                "type": "time_similarity",
                "score": Decimal(str(time_sim)),
                "description": ev,
            })

        # 4. Image Similarity handling
        has_images = image_similarity is not None
        img_sim_val = image_similarity if has_images else None

        if has_images and img_sim_val is not None:
            w_img = settings.AI_IMAGE_WEIGHT
            w_txt = settings.AI_TEXT_WEIGHT
            w_loc = settings.AI_LOCATION_WEIGHT
            w_time = settings.AI_TIME_WEIGHT
            overall = (
                (img_sim_val * w_img)
                + (text_sim * w_txt)
                + (loc_sim * w_loc)
                + (time_sim * w_time)
            )
            img_desc = (
                image_evidence[0]
                if image_evidence
                else f"Visual embedding similarity: {round(img_sim_val * 100, 1)}%"
            )
            evidence_records.append({
                "type": "image_similarity",
                "score": Decimal(str(round(img_sim_val, 4))),
                "description": img_desc,
            })
        else:
            # Reweight without images (50% text, 25% location, 25% time) for backward compatibility
            overall = (text_sim * 0.50) + (loc_sim * 0.25) + (time_sim * 0.25)

        # 5. Category relevance check: strongly penalize cross-category pairs
        lost_cat = getattr(lost_report, "category_id", None)
        found_cat = getattr(found_report, "category_id", None)
        if lost_cat is not None and found_cat is not None and lost_cat != found_cat:
            overall *= 0.55
            evidence_records.append({
                "type": "category_mismatch",
                "score": Decimal("0.5500"),
                "description": "Category mismatch penalty applied across distinct item categories",
            })

        overall = min(1.0, max(0.0, overall))

        return {
            "overall_confidence": Decimal(str(round(overall, 4))),
            "image_similarity": Decimal(str(round(img_sim_val, 4))) if img_sim_val is not None else None,
            "text_similarity": Decimal(str(text_sim)),
            "location_similarity": Decimal(str(loc_sim)),
            "time_similarity": Decimal(str(time_sim)),
            "evidence": evidence_records,
            "model_version": settings.AI_MODEL_VERSION,
        }
