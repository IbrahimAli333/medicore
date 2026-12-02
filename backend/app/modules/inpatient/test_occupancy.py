from app.modules.inpatient.occupancy import occupancy_rate, occupancy_summary


def test_occupancy_rate_excludes_out_of_service_capacity() -> None:
    assert occupancy_rate(occupied_beds=8, total_beds=12, out_of_service_beds=2) == 80.0


def test_occupancy_rate_handles_zero_available_capacity() -> None:
    assert occupancy_rate(occupied_beds=0, total_beds=2, out_of_service_beds=2) == 0.0


def test_occupancy_summary_counts_turnover_and_reserved_beds() -> None:
    summary = occupancy_summary(
        {
            "available": 3,
            "occupied": 7,
            "cleaning": 2,
            "reserved": 1,
            "maintenance": 1,
            "out_of_service": 1,
        }
    )

    assert summary == {
        "total_beds": 15,
        "occupied_beds": 7,
        "available_beds": 3,
        "cleaning_beds": 2,
        "out_of_service_beds": 2,
        "reserved_beds": 1,
        "occupancy_rate": 53.8,
    }
