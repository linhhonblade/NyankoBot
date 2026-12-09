"""Can chi at 07:00 in Vietnam, with solar-term boundaries."""

import datetime as dt
from zoneinfo import ZoneInfo

from lunar_python import Solar

VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")
BEIJING = ZoneInfo("Asia/Shanghai")
GAN = dict(zip("甲乙丙丁戊己庚辛壬癸", (
    "Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý"
)))
ZHI = dict(zip("子丑寅卯辰巳午未申酉戌亥", (
    "Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"
)))


def _vietnamese(ganzhi: str) -> str:
    return f"{GAN[ganzhi[0]]} {ZHI[ganzhi[1]]}"


def _terms_at_seven(day: dt.date):
    local_time = dt.datetime.combine(day, dt.time(7), tzinfo=VIETNAM)
    beijing_time = local_time.astimezone(BEIJING)
    return Solar.fromYmdHms(
        beijing_time.year, beijing_time.month, beijing_time.day,
        beijing_time.hour, beijing_time.minute, beijing_time.second,
    ).getLunar()


def month_period(day: dt.date) -> str:
    boundary = _terms_at_seven(day).getPrevJie().getSolar()
    beijing_time = dt.datetime(
        boundary.getYear(), boundary.getMonth(), boundary.getDay(),
        boundary.getHour(), boundary.getMinute(), boundary.getSecond(),
        tzinfo=BEIJING,
    )
    return beijing_time.astimezone(VIETNAM).date().isoformat()


def build_message(day: dt.date) -> str:
    terms = _terms_at_seven(day)
    local_day = Solar.fromYmd(day.year, day.month, day.day).getLunar()
    return (
        f"Ngày {day:%d/%m/%Y} (07:00, giờ Việt Nam)\n"
        f"Năm: {_vietnamese(terms.getYearInGanZhiExact())}\n"
        f"Tháng: {_vietnamese(terms.getMonthInGanZhiExact())}\n"
        f"Ngày: {_vietnamese(local_day.getDayInGanZhi())}\n"
        "Can chi năm và tháng tính theo thời điểm tiết khí; "
        "có thể đổi sau 07:00."
    )
