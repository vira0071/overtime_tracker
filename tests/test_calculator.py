import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import calculate_overtime, duration_for
from datetime import time

def test_workday_three_hours():
    assert calculate_overtime(5_190_000, 180, "workday", 5) == 165_000

def test_workday_one_and_half_hours():
    assert calculate_overtime(5_190_000, 90, "workday", 5) == 75_000

def test_holiday_six_day_eight_hours():
    assert calculate_overtime(5_190_000, 480, "holiday", 6) == 510_000

def test_holiday_five_day_nine_hours():
    assert calculate_overtime(5_190_000, 540, "holiday", 5) == 570_000

def test_midnight_duration():
    assert duration_for(time(22, 0), time(1, 0)) == 180

def test_non_round_salary_rounding():
    assert calculate_overtime(5_000_000, 60, "workday", 5) == 43_353
