"""
Test cases cho Discord Birthday Bot
Chạy: python -m pytest test_bot.py -v
Hoặc: python test_bot.py
"""

import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
import sys
import os

# Mock discord module trước khi import bot
sys.modules['discord'] = MagicMock()
sys.modules['discord.ext'] = MagicMock()
sys.modules['discord.ext.commands'] = MagicMock()
sys.modules['discord.ext.tasks'] = MagicMock()

# Import các hàm từ bot.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Mock config trước khi import bot
import config

# Import các hàm cần test
from bot import (
    calculate_age,
    _sort_birthday_key,
    _get_target_date,
    _get_date_label,
    _detect_shift,
    detect_leave_shift_explicit,
    _parse_duration_minutes,
    _parse_start_time_for_goout,
    _is_goout_intent,
    _split_multiple_requests,
    _hm_to_min,
    _format_hm,
    _get_shift_start_time,
    TZ,
)


class TestHelperFunctions(unittest.TestCase):
    """Test các hàm helper cơ bản"""

    def test_hm_to_min(self):
        """Test chuyển đổi giờ:phút sang phút"""
        self.assertEqual(_hm_to_min(0, 0), 0)
        self.assertEqual(_hm_to_min(1, 0), 60)
        self.assertEqual(_hm_to_min(8, 30), 510)
        self.assertEqual(_hm_to_min(12, 0), 720)
        self.assertEqual(_hm_to_min(18, 0), 1080)
        self.assertEqual(_hm_to_min(23, 59), 1439)

    def test_format_hm(self):
        """Test format giờ:phút"""
        self.assertEqual(_format_hm(0, 0), "00:00")
        self.assertEqual(_format_hm(8, 30), "08:30")
        self.assertEqual(_format_hm(12, 0), "12:00")
        self.assertEqual(_format_hm(9, 5), "09:05")
        self.assertEqual(_format_hm(18, 0), "18:00")


class TestCalculateAge(unittest.TestCase):
    """Test tính tuổi từ ngày sinh"""

    def test_calculate_age_valid(self):
        """Test tính tuổi với ngày sinh hợp lệ"""
        # Test với ngày sinh cố định - không mock datetime
        # Chỉ kiểm tra logic parse và tính toán cơ bản
        age = calculate_age("15/06/2000")
        self.assertIsNotNone(age)
        self.assertIsInstance(age, int)
        self.assertGreater(age, 20)  # Phải > 20 tuổi vào năm 2026

    def test_calculate_age_invalid_format(self):
        """Test với format không hợp lệ"""
        self.assertIsNone(calculate_age("invalid"))
        self.assertIsNone(calculate_age("15-06-2000"))  # Chỉ hỗ trợ /
        self.assertIsNone(calculate_age("15/06"))  # Thiếu năm
        self.assertIsNone(calculate_age(""))

    def test_calculate_age_none(self):
        """Test với None"""
        # Sẽ raise AttributeError được catch
        result = calculate_age(None)
        self.assertIsNone(result)


class TestSortBirthdayKey(unittest.TestCase):
    """Test sort birthday theo tháng/ngày"""

    def test_sort_birthday_key_valid(self):
        """Test sort key với ngày sinh hợp lệ"""
        member1 = {"name": "A", "birthday": "01/01/2000"}
        member2 = {"name": "B", "birthday": "15/06/2000"}
        member3 = {"name": "C", "birthday": "31/12/2000"}
        member4 = {"name": "D", "birthday": "02/01/2000"}

        self.assertEqual(_sort_birthday_key(member1), (1, 1))
        self.assertEqual(_sort_birthday_key(member2), (6, 15))
        self.assertEqual(_sort_birthday_key(member3), (12, 31))
        self.assertEqual(_sort_birthday_key(member4), (1, 2))

        # Test sorting order
        members = [member3, member2, member1, member4]
        sorted_members = sorted(members, key=_sort_birthday_key)
        self.assertEqual(sorted_members[0]["name"], "A")  # 01/01
        self.assertEqual(sorted_members[1]["name"], "D")  # 02/01
        self.assertEqual(sorted_members[2]["name"], "B")  # 15/06
        self.assertEqual(sorted_members[3]["name"], "C")  # 31/12

    def test_sort_birthday_key_invalid(self):
        """Test sort key với ngày sinh không hợp lệ"""
        self.assertEqual(_sort_birthday_key({"birthday": "invalid"}), (0, 0))
        self.assertEqual(_sort_birthday_key({"birthday": ""}), (0, 0))
        # Khi không có key "birthday", default là "01/01" -> (1, 1)
        self.assertEqual(_sort_birthday_key({}), (1, 1))


class TestGetTargetDate(unittest.TestCase):
    """Test xác định ngày target từ nội dung tin nhắn"""

    def setUp(self):
        """Setup datetime mock"""
        self.now = datetime(2026, 2, 3, 10, 0, 0, tzinfo=TZ.localize(datetime.now()).tzinfo)

    def test_today(self):
        """Test ngày hôm nay (không có từ khóa ngày)"""
        result = _get_target_date("xin nghỉ sáng", self.now)
        self.assertEqual(result.date(), self.now.date())

    def test_tomorrow_ngay_mai(self):
        """Test 'ngày mai'"""
        result = _get_target_date("xin nghỉ ngày mai", self.now)
        self.assertEqual(result.date(), (self.now + timedelta(days=1)).date())

    def test_tomorrow_mai_only(self):
        """Test 'mai' (word boundary)"""
        result = _get_target_date("nghỉ mai sáng", self.now)
        self.assertEqual(result.date(), (self.now + timedelta(days=1)).date())

    def test_mai_in_word_should_not_match(self):
        """Test 'mai' trong từ khác (email) - không nên match"""
        # "email" chứa "mai" nhưng không phải từ riêng biệt
        result = _get_target_date("gửi email xin nghỉ", self.now)
        self.assertEqual(result.date(), self.now.date())  # Vẫn là hôm nay

    def test_day_after_tomorrow(self):
        """Test 'mốt'"""
        result = _get_target_date("nghỉ mốt", self.now)
        self.assertEqual(result.date(), (self.now + timedelta(days=2)).date())

    def test_specific_date_dd_mm(self):
        """Test ngày cụ thể dd/mm"""
        result = _get_target_date("nghỉ 15/02", self.now)
        self.assertEqual(result.day, 15)
        self.assertEqual(result.month, 2)

    def test_specific_date_dd_mm_yyyy(self):
        """Test ngày cụ thể dd/mm/yyyy"""
        result = _get_target_date("nghỉ 15/02/2026", self.now)
        self.assertEqual(result.day, 15)
        self.assertEqual(result.month, 2)
        self.assertEqual(result.year, 2026)


class TestGetDateLabel(unittest.TestCase):
    """Test tạo label cho ngày"""

    def setUp(self):
        self.now = datetime(2026, 2, 3, 10, 0, 0)

    def test_today_label(self):
        """Test label cho hôm nay"""
        target = self.now
        self.assertEqual(_get_date_label(target, self.now), "nay")

    def test_tomorrow_label(self):
        """Test label cho ngày mai"""
        target = self.now + timedelta(days=1)
        self.assertEqual(_get_date_label(target, self.now), "ngày mai")

    def test_day_after_tomorrow_label(self):
        """Test label cho ngày mốt"""
        target = self.now + timedelta(days=2)
        self.assertEqual(_get_date_label(target, self.now), "ngày mốt")

    def test_future_date_label(self):
        """Test label cho ngày xa hơn"""
        target = self.now + timedelta(days=5)
        result = _get_date_label(target, self.now)
        self.assertIn("ngày", result)
        self.assertIn("/", result)


class TestDetectShift(unittest.TestCase):
    """Test phát hiện ca làm việc"""

    def test_explicit_morning(self):
        """Test ca sáng rõ ràng"""
        now = datetime(2026, 2, 3, 10, 0, 0)
        self.assertEqual(_detect_shift("nghỉ sáng", now, False), "morning")
        self.assertEqual(_detect_shift("muộn sang nay", now, False), "morning")

    def test_explicit_afternoon(self):
        """Test ca chiều rõ ràng"""
        now = datetime(2026, 2, 3, 10, 0, 0)
        self.assertEqual(_detect_shift("nghỉ chiều", now, False), "afternoon")
        self.assertEqual(_detect_shift("muộn chieu", now, False), "afternoon")

    def test_explicit_both(self):
        """Test cả ngày rõ ràng"""
        now = datetime(2026, 2, 3, 10, 0, 0)
        self.assertEqual(_detect_shift("nghỉ cả ngày", now, False), "both")
        self.assertEqual(_detect_shift("nghỉ ca ngay", now, False), "both")
        self.assertEqual(_detect_shift("nghỉ full day", now, False), "both")

    def test_morning_and_afternoon(self):
        """Test có cả sáng và chiều -> both"""
        now = datetime(2026, 2, 3, 10, 0, 0)
        self.assertEqual(_detect_shift("nghỉ sáng và chiều", now, False), "both")

    def test_auto_detect_morning(self):
        """Test tự động phát hiện ca sáng (trước 12h)"""
        now = datetime(2026, 2, 3, 9, 0, 0)  # 9h sáng
        self.assertEqual(_detect_shift("muộn 30p", now, False), "morning")

    def test_auto_detect_afternoon(self):
        """Test tự động phát hiện ca chiều (sau 12h)"""
        now = datetime(2026, 2, 3, 14, 0, 0)  # 2h chiều
        self.assertEqual(_detect_shift("muộn 30p", now, False), "afternoon")

    def test_future_default_morning(self):
        """Test tương lai mặc định là sáng"""
        now = datetime(2026, 2, 3, 14, 0, 0)
        self.assertEqual(_detect_shift("muộn 30p", now, True), "morning")


class TestDetectLeaveShiftExplicit(unittest.TestCase):
    """Test phát hiện ca nghỉ rõ ràng (bắt buộc cho nghỉ)"""

    def test_explicit_shifts(self):
        """Test các ca rõ ràng"""
        self.assertEqual(detect_leave_shift_explicit("nghỉ sáng"), "morning")
        self.assertEqual(detect_leave_shift_explicit("nghỉ sang"), "morning")
        self.assertEqual(detect_leave_shift_explicit("nghỉ chiều"), "afternoon")
        self.assertEqual(detect_leave_shift_explicit("nghỉ chieu"), "afternoon")
        self.assertEqual(detect_leave_shift_explicit("nghỉ cả ngày"), "both")
        self.assertEqual(detect_leave_shift_explicit("nghỉ full day"), "both")

    def test_no_explicit_shift(self):
        """Test không có ca rõ ràng -> None"""
        self.assertIsNone(detect_leave_shift_explicit("xin nghỉ"))
        self.assertIsNone(detect_leave_shift_explicit("nghỉ hôm nay"))


class TestParseDurationMinutes(unittest.TestCase):
    """Test parse thời lượng"""

    def test_minutes_only(self):
        """Test phút"""
        self.assertEqual(_parse_duration_minutes("30p"), 30)
        self.assertEqual(_parse_duration_minutes("30 phút"), 30)
        self.assertEqual(_parse_duration_minutes("45 phut"), 45)

    def test_hours_only(self):
        """Test giờ"""
        self.assertEqual(_parse_duration_minutes("1h"), 60)
        self.assertEqual(_parse_duration_minutes("1 tiếng"), 60)
        self.assertEqual(_parse_duration_minutes("2 giờ"), 120)
        self.assertEqual(_parse_duration_minutes("1g"), 60)

    def test_hours_and_minutes(self):
        """Test giờ và phút"""
        self.assertEqual(_parse_duration_minutes("1h30"), 90)
        self.assertEqual(_parse_duration_minutes("1h 30"), 90)
        self.assertEqual(_parse_duration_minutes("2h15"), 135)

    def test_combined(self):
        """Test kết hợp"""
        self.assertEqual(_parse_duration_minutes("1 tiếng 30 phút"), 90)

    def test_no_duration(self):
        """Test không có thời lượng"""
        self.assertEqual(_parse_duration_minutes("muộn"), 0)
        self.assertEqual(_parse_duration_minutes("xin nghỉ"), 0)


class TestParseStartTimeForGoout(unittest.TestCase):
    """Test parse giờ bắt đầu cho ra ngoài"""

    def setUp(self):
        self.now = datetime(2026, 2, 3, 10, 30, 0)

    def test_luc_hh_mm(self):
        """Test 'lúc HH:MM'"""
        h, m, _ = _parse_start_time_for_goout("ra ngoài lúc 10h15", self.now)
        self.assertEqual(h, 10)
        self.assertEqual(m, 15)

    def test_vao_hh_mm(self):
        """Test 'vào HH:MM'"""
        h, m, _ = _parse_start_time_for_goout("ra ngoài vào 14:30", self.now)
        self.assertEqual(h, 14)
        self.assertEqual(m, 30)

    def test_pm_conversion(self):
        """Test convert chiều"""
        h, m, _ = _parse_start_time_for_goout("ra ngoài lúc 2h chiều", self.now)
        self.assertEqual(h, 14)

    def test_auto_pm_conversion(self):
        """Test tự động convert chiều khi hiện tại >= 12h"""
        now_afternoon = datetime(2026, 2, 3, 14, 0, 0)
        h, m, _ = _parse_start_time_for_goout("ra ngoài lúc 3h", now_afternoon)
        self.assertEqual(h, 15)  # 3h -> 15h vì đang chiều

    def test_no_time_specified(self):
        """Test không có giờ -> dùng giờ hiện tại"""
        h, m, _ = _parse_start_time_for_goout("ra ngoài 1 tiếng", self.now)
        self.assertEqual(h, self.now.hour)
        self.assertEqual(m, self.now.minute)


class TestIsGooutIntent(unittest.TestCase):
    """Test phát hiện intent ra ngoài"""

    def test_valid_goout_intents(self):
        """Test các intent ra ngoài hợp lệ"""
        self.assertTrue(_is_goout_intent("xin ra ngoài 1 tiếng"))
        self.assertTrue(_is_goout_intent("ra ngoài 30p"))
        self.assertTrue(_is_goout_intent("xin phép ra ngoài"))

    def test_invalid_goout_intents(self):
        """Test các câu không phải ra ngoài"""
        self.assertFalse(_is_goout_intent("ngoài ra tôi còn muốn..."))
        self.assertFalse(_is_goout_intent("xin nghỉ sáng"))
        self.assertFalse(_is_goout_intent("muộn 30p"))


class TestSplitMultipleRequests(unittest.TestCase):
    """Test tách nhiều yêu cầu"""

    def test_single_request(self):
        """Test yêu cầu đơn"""
        result = _split_multiple_requests("xin nghỉ sáng")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], "xin nghỉ sáng")

    def test_split_by_va(self):
        """Test tách bằng 'và'"""
        result = _split_multiple_requests("remote sáng và nghỉ chiều")
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0], "remote sáng")
        self.assertEqual(result[1], "nghỉ chiều")

    def test_split_by_voi(self):
        """Test tách bằng 'với'"""
        result = _split_multiple_requests("muộn 30p sáng với remote chiều")
        self.assertEqual(len(result), 2)


class TestGetShiftStartTime(unittest.TestCase):
    """Test lấy giờ bắt đầu ca làm"""

    def test_morning_shift(self):
        """Test ca sáng (deadline muộn sáng + 10p)"""
        h, m = _get_shift_start_time("morning")
        # MORNING_LATE_DEADLINE = 8:50 -> 9:00
        expected_total = (config.MORNING_LATE_DEADLINE_HOUR * 60 +
                         config.MORNING_LATE_DEADLINE_MINUTE + 10)
        self.assertEqual(h * 60 + m, expected_total)

    def test_afternoon_shift(self):
        """Test ca chiều (deadline muộn chiều + 10p)"""
        h, m = _get_shift_start_time("afternoon")
        # AFTERNOON_LATE_DEADLINE = 13:20 -> 13:30
        expected_total = (config.AFTERNOON_LATE_DEADLINE_HOUR * 60 +
                         config.AFTERNOON_LATE_DEADLINE_MINUTE + 10)
        self.assertEqual(h * 60 + m, expected_total)

    def test_both_shift(self):
        """Test cả ngày -> dùng ca sáng"""
        h, m = _get_shift_start_time("both")
        h_morning, m_morning = _get_shift_start_time("morning")
        self.assertEqual(h, h_morning)
        self.assertEqual(m, m_morning)


class TestIntegrationScenarios(unittest.TestCase):
    """Test các tình huống thực tế"""

    def test_scenario_nghi_sang(self):
        """Scenario: Xin nghỉ sáng"""
        content = "xin nghỉ sáng"
        shift = detect_leave_shift_explicit(content)
        self.assertEqual(shift, "morning")

    def test_scenario_nghi_chieu_ngay_mai(self):
        """Scenario: Xin nghỉ chiều ngày mai"""
        content = "xin nghỉ chiều ngày mai"
        now = datetime(2026, 2, 3, 10, 0, 0)

        target_date = _get_target_date(content, now)
        shift = detect_leave_shift_explicit(content)

        self.assertEqual(target_date.date(), (now + timedelta(days=1)).date())
        self.assertEqual(shift, "afternoon")

    def test_scenario_muon_1h_chieu(self):
        """Scenario: Muộn 1h chiều"""
        content = "muộn 1h chiều"
        duration = _parse_duration_minutes(content)
        shift = detect_leave_shift_explicit(content)

        self.assertEqual(duration, 60)
        self.assertEqual(shift, "afternoon")

    def test_scenario_ra_ngoai_30p(self):
        """Scenario: Ra ngoài 30p lúc 10h"""
        content = "ra ngoài 30p lúc 10h"
        now = datetime(2026, 2, 3, 9, 30, 0)

        is_goout = _is_goout_intent(content)
        start_h, start_m, remaining = _parse_start_time_for_goout(content, now)
        duration = _parse_duration_minutes(remaining)

        self.assertTrue(is_goout)
        self.assertEqual(start_h, 10)
        self.assertEqual(start_m, 0)
        self.assertEqual(duration, 30)

    def test_scenario_remote_sang_va_nghi_chieu(self):
        """Scenario: Remote sáng và nghỉ chiều"""
        content = "remote sáng và nghỉ chiều"
        requests = _split_multiple_requests(content)

        self.assertEqual(len(requests), 2)
        self.assertIn("remote", requests[0])
        self.assertIn("nghỉ", requests[1])

    def test_scenario_email_should_not_trigger_mai(self):
        """Scenario: 'email' không nên trigger 'mai'"""
        content = "gửi email báo nghỉ sáng"
        now = datetime(2026, 2, 3, 10, 0, 0)

        target_date = _get_target_date(content, now)
        # Phải là hôm nay, không phải ngày mai
        self.assertEqual(target_date.date(), now.date())


class TestEdgeCases(unittest.TestCase):
    """Test các trường hợp biên"""

    def test_empty_content(self):
        """Test nội dung rỗng"""
        self.assertEqual(_parse_duration_minutes(""), 0)
        self.assertIsNone(detect_leave_shift_explicit(""))
        self.assertFalse(_is_goout_intent(""))

    def test_special_characters(self):
        """Test ký tự đặc biệt"""
        self.assertEqual(_parse_duration_minutes("30p!!!"), 30)
        self.assertEqual(detect_leave_shift_explicit("nghỉ sáng!!!"), "morning")

    def test_mixed_case(self):
        """Test chữ hoa chữ thường"""
        self.assertEqual(detect_leave_shift_explicit("Nghỉ SÁNG"), "morning")
        self.assertEqual(detect_leave_shift_explicit("NGHỈ Chiều"), "afternoon")

    def test_extra_spaces(self):
        """Test khoảng trắng thừa"""
        self.assertEqual(_parse_duration_minutes("30   p"), 30)
        self.assertEqual(_parse_duration_minutes("1   h   30"), 90)

    def test_duration_limits(self):
        """Test giới hạn duration"""
        # 230 phút = 3h50p là giới hạn cho muộn
        self.assertEqual(_parse_duration_minutes("3h50"), 230)
        self.assertEqual(_parse_duration_minutes("4h"), 240)  # Vượt giới hạn


class TestConfigValues(unittest.TestCase):
    """Test các giá trị config"""

    def test_work_end_time(self):
        """Test giờ kết thúc làm việc"""
        self.assertEqual(config.WORK_END_HOUR, 18)
        self.assertEqual(config.WORK_END_MINUTE, 0)

    def test_max_future_days(self):
        """Test giới hạn ngày tương lai"""
        self.assertEqual(config.MAX_FUTURE_DAYS, 30)

    def test_deadlines(self):
        """Test các deadline"""
        # Sáng
        self.assertEqual(config.MORNING_LATE_DEADLINE_HOUR, 8)
        self.assertEqual(config.MORNING_LATE_DEADLINE_MINUTE, 50)
        # Chiều
        self.assertEqual(config.AFTERNOON_LATE_DEADLINE_HOUR, 13)
        self.assertEqual(config.AFTERNOON_LATE_DEADLINE_MINUTE, 20)


def run_all_tests():
    """Chạy tất cả tests và in kết quả"""
    # Tạo test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Thêm tất cả test classes
    test_classes = [
        TestHelperFunctions,
        TestCalculateAge,
        TestSortBirthdayKey,
        TestGetTargetDate,
        TestGetDateLabel,
        TestDetectShift,
        TestDetectLeaveShiftExplicit,
        TestParseDurationMinutes,
        TestParseStartTimeForGoout,
        TestIsGooutIntent,
        TestSplitMultipleRequests,
        TestGetShiftStartTime,
        TestIntegrationScenarios,
        TestEdgeCases,
        TestConfigValues,
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    # Chạy tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # In summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")

    if result.wasSuccessful():
        print("\n✅ ALL TESTS PASSED!")
    else:
        print("\n❌ SOME TESTS FAILED!")

        if result.failures:
            print("\nFailed tests:")
            for test, traceback in result.failures:
                print(f"  - {test}")

        if result.errors:
            print("\nError tests:")
            for test, traceback in result.errors:
                print(f"  - {test}")

    return result


if __name__ == "__main__":
    run_all_tests()
