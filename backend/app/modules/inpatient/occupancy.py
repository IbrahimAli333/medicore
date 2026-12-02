from __future__ import annotations


OUT_OF_SERVICE_STATUSES = {"maintenance", "out_of_service"}


def occupancy_rate(*, occupied_beds: int, total_beds: int, out_of_service_beds: int = 0) -> float:
    available_capacity = max(total_beds - out_of_service_beds, 0)
    if available_capacity <= 0:
        return 0.0
    return round((occupied_beds / available_capacity) * 100, 1)


def occupancy_summary(status_counts: dict[str, int]) -> dict[str, int | float]:
    total = sum(status_counts.values())
    occupied = int(status_counts.get("occupied", 0))
    out = sum(int(status_counts.get(status, 0)) for status in OUT_OF_SERVICE_STATUSES)
    return {
        "total_beds": int(total),
        "occupied_beds": occupied,
        "available_beds": int(status_counts.get("available", 0)),
        "cleaning_beds": int(status_counts.get("cleaning", 0)),
        "out_of_service_beds": out,
        "reserved_beds": int(status_counts.get("reserved", 0)),
        "occupancy_rate": occupancy_rate(occupied_beds=occupied, total_beds=int(total), out_of_service_beds=out),
    }
